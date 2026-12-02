"""Read-only API and local dashboard for modeled OSFI BCAR observations."""

import json
import os
import re
from collections import Counter
from decimal import Decimal
from pathlib import Path
from typing import Annotated

import duckdb
from fastapi import Depends, FastAPI, HTTPException, Query
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles


ROOT = Path(__file__).resolve().parents[1]
STATIC = Path(__file__).resolve().parent / "static"
REQUIRED_MODELS = {
    "dim_institutions", "dim_measures", "dim_fiscal_periods",
    "fct_bank_capital_observations", "fct_bank_capital_all_versions", "fct_bank_measure_coverage",
    "fct_source_version_changes", "fct_source_observation_revisions",
    "int_current_snapshot", "stg_source_snapshots", "stg_scope_loads",
}
REQUIRED_RAW_TABLES = {"source_snapshots", "raw_observations", "snapshot_diffs", "scope_loads"}
PERIOD_RE = re.compile(r"^(\d{4})-Q([1-4])$")

app = FastAPI(
    title="Canadian Bank Capital Analysis API",
    description="Read-only access to the current modeled OSFI BCAR snapshot. Fiscal quarters are not calendar dates.",
    version="1.0.0",
)
app.mount("/static", StaticFiles(directory=STATIC), name="static")


@app.exception_handler(duckdb.Error)
def database_query_error(_request, _error):
    return JSONResponse(
        status_code=503,
        content={"detail": "The modeled DuckDB schema cannot be queried. Run dbt build after ingestion; see README.md."},
    )


def database_path() -> Path:
    configured = os.getenv("BCAR_DUCKDB_PATH")
    return Path(configured).expanduser().resolve() if configured else ROOT / "data" / "bcar.duckdb"


def get_db():
    path = database_path()
    if not path.is_file():
        raise HTTPException(
            status_code=503,
            detail="DuckDB database is missing. Replay a raw snapshot and run dbt build; see README.md.",
        )
    try:
        connection = duckdb.connect(str(path), read_only=True)
    except duckdb.Error as exc:
        raise HTTPException(status_code=503, detail=f"DuckDB is unavailable: {exc}. Retry after ingestion/dbt completes.") from exc
    try:
        found = {row[0] for row in connection.execute(
            "SELECT table_name FROM information_schema.tables WHERE table_schema = ?", ["analytics"]
        ).fetchall()}
        missing = sorted(REQUIRED_MODELS - found)
        if missing:
            raise HTTPException(
                status_code=503,
                detail=f"Analytical models are missing ({', '.join(missing)}). Run dbt build; see README.md.",
            )
        raw_found = {row[0] for row in connection.execute(
            "SELECT table_name FROM information_schema.tables WHERE table_schema = ?", ["main"]
        ).fetchall()}
        raw_missing = sorted(REQUIRED_RAW_TABLES - raw_found)
        if raw_missing:
            raise HTTPException(
                status_code=503,
                detail=f"Raw ingestion tables are missing ({', '.join(raw_missing)}). Replay a snapshot; see README.md.",
            )
        yield connection
    finally:
        connection.close()


DB = Annotated[duckdb.DuckDBPyConnection, Depends(get_db)]


def snapshot(db: duckdb.DuckDBPyConnection) -> dict:
    row = db.execute("""
        SELECT s.snapshot_id, s.retrieved_utc, s.acquisition_method, s.source_url,
               s.source_row_count, s.selected_observation_count, s.manifest_json
        FROM analytics.int_current_snapshot AS current_snapshot
        JOIN analytics.stg_source_snapshots AS s USING (snapshot_id)
    """).fetchone()
    if row is None:
        raise HTTPException(status_code=503, detail="No selected source snapshot. Replay a raw snapshot and run dbt build.")
    result = dict(zip(
        ("snapshot_id", "retrieved_utc", "acquisition_method", "source_url",
         "source_row_count", "selected_observation_count", "manifest_json"), row
    ))
    result["initial_selected_observation_count"] = result["selected_observation_count"]
    result["selected_observation_count"] = db.execute(
        "SELECT COUNT(*) FROM analytics.fct_bank_capital_observations"
    ).fetchone()[0]
    scope = db.execute("""SELECT scope_id FROM analytics.stg_scope_loads
                          WHERE snapshot_id = ? ORDER BY applied_utc DESC, scope_id DESC LIMIT 1""",
                       [result["snapshot_id"]]).fetchone()
    result["scope_id"] = scope[0] if scope else "two_ratio_audit_v1"
    manifest = json.loads(result.pop("manifest_json"))
    resource_id = manifest.get("source_manifest", {}).get("resource_id")
    if result["acquisition_method"] == "api" and resource_id:
        result["source_url"] = f"{result['source_url']}?resource_id={resource_id}"
    return result


def period_index(value: str, field: str) -> int:
    match = PERIOD_RE.fullmatch(value)
    if not match:
        raise HTTPException(status_code=422, detail=f"{field} must use YYYY-Q1 through YYYY-Q4, for example 2023-Q1.")
    return int(match.group(1)) * 4 + int(match.group(2)) - 1


def fiscal_key(index: int | None) -> str | None:
    return f"{index // 4}-Q{index % 4 + 1}" if index is not None else None


def filter_sql(
    db: duckdb.DuckDBPyConnection,
    institution_ids: list[str] | None,
    dpa: str | None,
    start_period: str | None,
    end_period: str | None,
    *,
    alias: str,
) -> tuple[str, list, dict]:
    allowed_banks = {row[0] for row in db.execute("SELECT institution_id FROM analytics.dim_institutions").fetchall()}
    allowed_dpas = {row[0] for row in db.execute("SELECT dpa FROM analytics.dim_measures").fetchall()}
    banks = sorted(set(institution_ids or []))
    invalid_banks = sorted(set(banks) - allowed_banks)
    if invalid_banks:
        raise HTTPException(status_code=422, detail=f"Unknown institution_id: {', '.join(invalid_banks)}. Use /api/institutions.")
    if dpa is not None and dpa not in allowed_dpas:
        raise HTTPException(status_code=422, detail=f"Unknown dpa: {dpa}. Use /api/measures.")
    start = period_index(start_period, "start_period") if start_period else None
    end = period_index(end_period, "end_period") if end_period else None
    if start is not None and end is not None and start > end:
        raise HTTPException(status_code=422, detail="start_period must not be after end_period.")
    clauses, params = [], []
    if banks:
        clauses.append(f"{alias}.institution_id IN ({', '.join('?' for _ in banks)})")
        params.extend(banks)
    if dpa is not None:
        clauses.append(f"{alias}.dpa = ?")
        params.append(dpa)
    fiscal_index = f"(CAST({alias}.fiscal_year AS INTEGER) * 4 + CAST(SUBSTR({alias}.fiscal_quarter, 2, 1) AS INTEGER) - 1)"
    if start is not None:
        clauses.append(f"{fiscal_index} >= ?")
        params.append(start)
    if end is not None:
        clauses.append(f"{fiscal_index} <= ?")
        params.append(end)
    where = " WHERE " + " AND ".join(clauses) if clauses else ""
    filters = {"institution_ids": banks, "dpa": dpa, "start_period": start_period, "end_period": end_period}
    return where, params, filters


@app.get("/", include_in_schema=False)
def dashboard():
    return FileResponse(STATIC / "index.html")


@app.get("/api/health", summary="Check database and modeled snapshot readiness")
def health(db: DB):
    return {"status": "ready", "snapshot": snapshot(db)}


@app.get("/api/institutions", summary="List the three audited bank identities")
def institutions(db: DB):
    rows = db.execute("""SELECT institution_id, institution_name, industry_group
                         FROM analytics.dim_institutions ORDER BY institution_id""").fetchall()
    return {"institutions": [dict(zip(("institution_id", "name", "industry_group"), row)) for row in rows]}


@app.get("/api/measures", summary="List audited ratios and capital/RWA amounts")
def measures(db: DB):
    rows = db.execute("""SELECT dpa, measure_code, measure_label, display_name,
                                unit_symbol, unit_family, start_year, start_quarter,
                                comparability_note
                         FROM analytics.dim_measures ORDER BY unit_family DESC, dpa""").fetchall()
    return {"measures": [
        {"dpa": row[0], "code": row[1], "source_label": row[2],
         "display_name": row[3], "unit": row[4], "unit_family": row[5],
         "start_period": f"{row[6]}-Q{row[7]}", "comparability_note": row[8]}
        for row in rows
    ]}


@app.get("/api/periods", summary="List fiscal periods, with no inferred calendar dates")
def periods(db: DB):
    rows = db.execute("""SELECT fiscal_year, fiscal_quarter, fiscal_quarter_number
                         FROM analytics.dim_fiscal_periods ORDER BY fiscal_period_index""").fetchall()
    return {"periods": [
        {"key": f"{year}-Q{number}", "fiscal_year": year, "fiscal_quarter": quarter}
        for year, quarter, number in rows
    ]}


@app.get("/api/observations", summary="Filter current-snapshot observations in fiscal order")
def observations(
    db: DB,
    institution_id: Annotated[list[str] | None, Query(description="Repeat for multiple banks, e.g. institution_id=27997&institution_id=27999")] = None,
    dpa: Annotated[str | None, Query(description="One selected DPA from /api/measures")] = None,
    start_period: Annotated[str | None, Query(description="Inclusive fiscal period YYYY-Qn")] = None,
    end_period: Annotated[str | None, Query(description="Inclusive fiscal period YYYY-Qn")] = None,
    limit: Annotated[int, Query(ge=1, le=500)] = 100,
    offset: Annotated[int, Query(ge=0)] = 0,
):
    where, params, filters = filter_sql(db, institution_id, dpa, start_period, end_period, alias="o")
    source_info = snapshot(db)
    total = db.execute("SELECT COUNT(*) FROM analytics.fct_bank_capital_observations AS o" + where, params).fetchone()[0]
    rows = db.execute("""
        SELECT o.institution_id, o.institution_name, o.fiscal_year, o.fiscal_quarter,
               o.dpa, o.original_measure_label, o.raw_value, o.numeric_value,
               o.value_status, m.unit_symbol, m.unit_family, o.snapshot_id,
               s.retrieved_utc, o.api_record_id, p.fiscal_quarter_number
        FROM analytics.fct_bank_capital_observations AS o
        JOIN analytics.dim_measures AS m ON o.dpa = m.dpa
        JOIN analytics.dim_fiscal_periods AS p
          ON o.fiscal_year = p.fiscal_year AND o.fiscal_quarter = p.fiscal_quarter
        JOIN analytics.stg_source_snapshots AS s ON o.snapshot_id = s.snapshot_id
    """ + where + " ORDER BY p.fiscal_period_index, o.institution_id, o.dpa LIMIT ? OFFSET ?", [*params, limit, offset]).fetchall()
    items = []
    for row in rows:
        (bank_id, bank_name, year, quarter, address, label, raw_value, value,
         status, unit, unit_family, snapshot_id, retrieved, api_id, quarter_number) = row
        items.append({
            "institution_id": bank_id, "institution_name": bank_name,
            "fiscal_year": year, "fiscal_quarter": quarter,
            "fiscal_period": f"{year}-Q{quarter_number}", "dpa": address,
            "measure_label": label, "raw_value": raw_value,
            "value": str(value) if isinstance(value, Decimal) else None,
            "value_status": status, "unit": unit, "unit_family": unit_family,
            "source_url": source_info["source_url"],
            "snapshot_id": snapshot_id, "retrieved_utc": retrieved,
            "api_record_id": api_id,
        })
    return {"snapshot": source_info, "filters": filters, "total": total,
            "returned": len(items), "limit": limit, "offset": offset, "observations": items}


@app.get("/api/coverage", summary="Report current bank x measure x fiscal-period coverage")
def coverage(
    db: DB,
    institution_id: Annotated[list[str] | None, Query()] = None,
    dpa: Annotated[str | None, Query()] = None,
    start_period: Annotated[str | None, Query()] = None,
    end_period: Annotated[str | None, Query()] = None,
):
    where, params, filters = filter_sql(db, institution_id, dpa, start_period, end_period, alias="c")
    rows = db.execute("""
        SELECT c.institution_id, c.dpa, c.fiscal_year, c.fiscal_quarter,
               c.coverage_status, c.observation_count
        FROM analytics.fct_bank_measure_coverage AS c
    """ + where + " ORDER BY CAST(c.fiscal_year AS INTEGER), CAST(SUBSTR(c.fiscal_quarter, 2, 1) AS INTEGER), c.institution_id, c.dpa", params).fetchall()
    counts = Counter(row[4] for row in rows)
    gaps = [dict(zip(("institution_id", "dpa", "fiscal_year", "fiscal_quarter",
                      "status", "observation_count"), row)) for row in rows if row[4] != "present_numeric"]
    last = db.execute("""SELECT fiscal_year, fiscal_quarter FROM analytics.dim_fiscal_periods
                         ORDER BY fiscal_period_index DESC LIMIT 1""").fetchone()
    return {"snapshot": snapshot(db), "filters": filters,
            "coverage_through": {"fiscal_year": last[0], "fiscal_quarter": last[1]} if last else None,
            "expected_cells": len(rows), "present": counts["present_numeric"],
            "missing_observations": counts["missing_observation"],
            "missing_or_invalid_values": counts["missing_or_invalid_value"],
            "gaps": gaps,
            "note": "Expected cells begin at each measure's selected analysis start and end at the latest observed quarter; excluded earlier and unreleased later quarters are not missing within this analysis."}


@app.get("/api/coverage/matrix", summary="Measure-specific fiscal coverage for every bank")
def coverage_matrix(db: DB):
    rows = db.execute("""
        SELECT m.dpa, m.display_name, m.unit_symbol, m.unit_family,
               b.institution_id, b.institution_name,
               MIN(p.fiscal_period_index), MAX(p.fiscal_period_index),
               MIN(CASE WHEN c.observation_count > 0 THEN p.fiscal_period_index END),
               MAX(CASE WHEN c.observation_count > 0 THEN p.fiscal_period_index END),
               SUM(c.observation_count),
               SUM(CASE WHEN c.coverage_status = 'present_numeric' THEN 1 ELSE 0 END),
               COUNT(*)
        FROM analytics.fct_bank_measure_coverage AS c
        JOIN analytics.dim_measures AS m ON c.dpa = m.dpa
        JOIN analytics.dim_institutions AS b ON c.institution_id = b.institution_id
        JOIN analytics.dim_fiscal_periods AS p
          ON c.fiscal_year = p.fiscal_year AND c.fiscal_quarter = p.fiscal_quarter
        GROUP BY m.dpa, m.display_name, m.unit_symbol, m.unit_family,
                 b.institution_id, b.institution_name
        ORDER BY m.unit_family DESC, m.dpa, b.institution_id
    """).fetchall()
    cells = []
    for (dpa, name, unit, family, bank_id, bank_name, first, last,
         observed_first, observed_last, records, present, expected) in rows:
        cells.append({
            "dpa": dpa, "measure_name": name, "unit": unit, "unit_family": family,
            "institution_id": bank_id, "institution_name": bank_name,
            "selected_start_period": fiscal_key(first),
            "selected_end_period": fiscal_key(last),
            "observed_start_period": fiscal_key(observed_first),
            "observed_end_period": fiscal_key(observed_last),
            "record_count": records, "numeric_count": present,
            "expected_cells": expected, "missing_cells": expected - present,
        })
    return {
        "snapshot": snapshot(db), "rows": cells,
        "expected_cells": sum(row["expected_cells"] for row in cells),
        "numeric_present": sum(row["numeric_count"] for row in cells),
        "missing_cells": sum(row["missing_cells"] for row in cells),
        "note": "Expected cells run from each measure's selected analysis start through the latest observed fiscal quarter. Earlier source records may exist but are outside the selected scope; later unreleased quarters are not counted.",
    }


@app.get("/api/quality", summary="Current coverage and source-version quality summary")
def quality(db: DB):
    counts = dict(db.execute("""SELECT coverage_status, COUNT(*)
                               FROM analytics.fct_bank_measure_coverage GROUP BY coverage_status""").fetchall())
    versions = db.execute("SELECT COUNT(*) FROM analytics.stg_source_snapshots").fetchone()[0]
    changed = db.execute("""SELECT COALESCE(SUM(changed_count), 0) FROM
                            analytics.fct_source_version_changes""").fetchone()[0]
    invalid = db.execute("""SELECT COUNT(*) FROM analytics.fct_bank_capital_observations
                            WHERE value_status <> 'numeric' OR numeric_value IS NULL""").fetchone()[0]
    return {"snapshot": snapshot(db), "source_versions": versions,
            "expected_cells": sum(counts.values()), "present": counts.get("present_numeric", 0),
            "missing_observations": counts.get("missing_observation", 0),
            "missing_or_invalid_values": counts.get("missing_or_invalid_value", 0),
            "current_invalid_values": invalid, "recorded_changed_observations": changed,
            "note": "Coverage begins at each measure's selected analysis start and ends at the latest observed quarter; earlier excluded and later unreleased quarters are not missing within this analysis."}


@app.get("/api/versions", summary="List retained source versions and revision counts")
def versions(db: DB):
    current_id = snapshot(db)["snapshot_id"]
    rows = db.execute("""SELECT s.snapshot_id, s.retrieved_utc, s.acquisition_method, s.source_url,
                                s.selected_observation_count as initial_selected_observation_count,
                                (SELECT COUNT(*) FROM analytics.fct_bank_capital_all_versions AS o
                                 WHERE o.snapshot_id = s.snapshot_id) as selected_observation_count
                         FROM analytics.stg_source_snapshots AS s
                         ORDER BY s.retrieved_at_utc DESC NULLS LAST, s.loaded_utc DESC, s.snapshot_id DESC""").fetchall()
    revisions = db.execute("""SELECT from_snapshot_id, to_snapshot_id, added_count,
                                    removed_count, changed_count
                             FROM analytics.fct_source_version_changes
                             ORDER BY to_retrieved_utc DESC""").fetchall()
    return {"current_snapshot_id": current_id,
            "versions": [dict(zip(("snapshot_id", "retrieved_utc", "acquisition_method",
                                   "source_url", "initial_selected_observation_count",
                                   "selected_observation_count"), row)) for row in rows],
            "comparisons": [dict(zip(("from_snapshot_id", "to_snapshot_id", "added",
                                      "removed", "changed"), row)) for row in revisions]}
