"""Versioned OSFI BCAR acquisition and DuckDB raw-scope ingestion."""

import argparse
import hashlib
import json
import re
import sys
import unicodedata
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
from pathlib import Path

import duckdb

from profile_bcar import API, BANKS, CSV_URL, ROOT, digest, fetch_api, fetch_csv, field, records


DPAS = {
    "1000": "Common Equity Tier 1 (CET1) capital ratio (%)",
    "1008": "BA, Ratio Calculations, Tier 1 capital ratio (%) - before floor",
}
START_PERIOD = (2023, 1)
MEASURE_CONFIG = Path(__file__).resolve().parents[1] / "config" / "metrics.json"
MEASURES = {item["dpa"]: item for item in json.loads(MEASURE_CONFIG.read_text(encoding="utf-8"))}
SCOPE_IDS = {"original": "two_ratio_audit_v1", "expanded": "major_capital_v2"}


def scope_measures(scope):
    if scope == "original":
        return {dpa: MEASURES[dpa] for dpa in DPAS}
    if scope == "expanded":
        return MEASURES
    raise ValueError(f"Unknown selection scope: {scope}")


def raw_value(row):
    return next((value for key, value in row.items() if key.startswith("Measure Value/")), None)


def content_hash(rows):
    # Normalize API/CSV header accents and null/blank representation before hashing.
    def canonical(row):
        return {"".join(char for char in unicodedata.normalize("NFKD", key)
                        if not unicodedata.combining(char)): "" if value is None else str(value)
                for key, value in row.items() if key != "_id"}

    lines = [json.dumps(canonical(row), sort_keys=True, ensure_ascii=False,
                        separators=(",", ":")) for row in rows if field(row, "id") in BANKS]
    sha = hashlib.sha256()
    for line in sorted(lines):
        sha.update(line.encode("utf-8"))
        sha.update(b"\n")
    return sha.hexdigest(), len(lines)


def fiscal_period(row):
    year = field(row, "year")
    quarter = field(row, "quarter")
    match = re.fullmatch(r"Q([1-4]) - (\d{4})", quarter)
    if not match or year != match.group(2):
        raise ValueError(f"Invalid fiscal period: {year!r}, {quarter!r}")
    return int(year), int(match.group(1))


def selected_rows(source_rows, *, scope="expanded"):
    measures = scope_measures(scope)
    selected = {}
    observed_periods = set()
    for row in source_rows:
        bank_id, dpa = field(row, "id"), field(row, "dpa")
        if bank_id not in BANKS or dpa not in measures:
            continue
        period = fiscal_period(row)
        definition = measures[dpa]
        if period < (definition["start_year"], definition["start_quarter"]):
            continue
        if (field(row, "bank") != BANKS[bank_id] or field(row, "group") != "Domestic Banks"
                or field(row, "return") != "BA" or field(row, "label") != definition["measure_label"]):
            raise ValueError(f"Unexpected source identity or label: {bank_id}, {period}, {dpa}")
        key = (bank_id, str(period[0]), field(row, "quarter"), dpa)
        if key in selected:
            raise ValueError(f"Duplicate natural key: {key}")
        selected[key] = row
        observed_periods.add(period)
    if not observed_periods:
        raise ValueError("No selected BCAR observations from fiscal Q1 2023 onward")
    last = max(year * 4 + quarter - 1 for year, quarter in observed_periods)
    first = START_PERIOD[0] * 4 + START_PERIOD[1] - 1
    expected = {(year, quarter) for index in range(first, last + 1)
                for year, quarter in [(index // 4, index % 4 + 1)]}
    missing_periods = expected - observed_periods
    if missing_periods:
        raise ValueError(f"Missing fiscal periods: {sorted(missing_periods)}")
    missing = [(bank_id, year, quarter, dpa)
               for year, quarter in sorted(expected) for bank_id in BANKS for dpa, definition in measures.items()
               if (year, quarter) >= (definition["start_year"], definition["start_quarter"])
               if (bank_id, str(year), f"Q{quarter} - {year}", dpa) not in selected]
    if missing:
        raise ValueError(f"Incomplete bank x DPA x fiscal-period grid: {len(missing)} missing; first {missing[0]}")
    return selected


def source_manifest(path, source_rows):
    manifest_path = path.with_suffix(".manifest.json")
    if not manifest_path.exists():
        raise ValueError(f"Missing raw snapshot manifest: {manifest_path}")
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    if manifest.get("sha256") != digest(path):
        raise ValueError(f"Raw checksum mismatch: {path}")
    if manifest.get("bytes") != path.stat().st_size:
        raise ValueError(f"Raw size mismatch: {path}")
    expected_rows = manifest.get("row_count", manifest.get("rows"))
    if expected_rows is None and isinstance(manifest.get("records"), dict):
        expected_rows = sum(manifest["records"].values())
    if expected_rows is None or expected_rows != len(source_rows):
        raise ValueError(f"Raw row count mismatch: {path}")
    source = manifest.get("source")
    if source not in {API, CSV_URL}:
        raise ValueError(f"Unexpected source URL in manifest: {source}")
    method = "api" if source == API else "csv"
    retrieved = (manifest.get("retrieved_utc") or manifest.get("retrieval_started_utc"))
    if not retrieved:
        raise ValueError("Manifest has no UTC retrieval time")
    return manifest, method, retrieved


def numeric_value(value):
    if value is None or not str(value).strip():
        return None, "missing"
    try:
        number = Decimal(str(value))
        if not number.is_finite():
            raise InvalidOperation
        return number, "numeric"
    except InvalidOperation:
        return None, "invalid"


def connect(path):
    path.parent.mkdir(parents=True, exist_ok=True)
    con = duckdb.connect(str(path))
    con.execute("""CREATE TABLE IF NOT EXISTS source_snapshots (
        snapshot_id VARCHAR PRIMARY KEY, content_sha256 VARCHAR NOT NULL,
        raw_sha256 VARCHAR NOT NULL, source_url VARCHAR NOT NULL,
        acquisition_method VARCHAR NOT NULL, retrieved_utc VARCHAR NOT NULL,
        raw_path VARCHAR NOT NULL, source_row_count INTEGER NOT NULL,
        selected_bank_row_count INTEGER NOT NULL, selected_observation_count INTEGER NOT NULL,
        manifest_json VARCHAR NOT NULL, loaded_utc VARCHAR NOT NULL
    )""")
    con.execute("""CREATE TABLE IF NOT EXISTS raw_observations (
        snapshot_id VARCHAR NOT NULL, institution_id VARCHAR NOT NULL,
        fiscal_year VARCHAR NOT NULL, fiscal_quarter VARCHAR NOT NULL,
        dpa VARCHAR NOT NULL, institution_name VARCHAR NOT NULL,
        industry_group VARCHAR NOT NULL, return_code VARCHAR NOT NULL,
        measure_label VARCHAR NOT NULL, raw_value VARCHAR,
        numeric_value DECIMAL(20, 6), value_status VARCHAR NOT NULL,
        api_record_id VARCHAR, source_record_json VARCHAR NOT NULL,
        PRIMARY KEY (snapshot_id, institution_id, fiscal_year, fiscal_quarter, dpa)
    )""")
    con.execute("""CREATE TABLE IF NOT EXISTS snapshot_diffs (
        from_snapshot_id VARCHAR NOT NULL, to_snapshot_id VARCHAR NOT NULL,
        added_count INTEGER NOT NULL, removed_count INTEGER NOT NULL,
        changed_count INTEGER NOT NULL, details_json VARCHAR NOT NULL,
        PRIMARY KEY (from_snapshot_id, to_snapshot_id)
    )""")
    con.execute("""CREATE TABLE IF NOT EXISTS scope_loads (
        snapshot_id VARCHAR NOT NULL, scope_id VARCHAR NOT NULL,
        selected_observation_count INTEGER NOT NULL, scope_json VARCHAR NOT NULL,
        applied_utc VARCHAR NOT NULL, PRIMARY KEY (snapshot_id, scope_id)
    )""")
    return con


def observations(con, snapshot_id):
    rows = con.execute("""SELECT institution_id, fiscal_year, fiscal_quarter, dpa,
                         measure_label, raw_value, value_status FROM raw_observations
                         WHERE snapshot_id = ?""", [snapshot_id]).fetchall()
    return {tuple(row[:4]): tuple(row[4:]) for row in rows}


def compare(con, old_id, new_id):
    old, new = observations(con, old_id), observations(con, new_id)
    added = [{"key": key, "new": new[key]} for key in sorted(new.keys() - old.keys())]
    removed = [{"key": key, "old": old[key]} for key in sorted(old.keys() - new.keys())]
    changed = [{"key": key, "old": old[key], "new": new[key]}
               for key in sorted(old.keys() & new.keys()) if old[key] != new[key]]
    return {"from": old_id, "to": new_id, "added": added, "removed": removed,
            "changed": changed, "counts": {"added": len(added), "removed": len(removed),
                                             "changed": len(changed)}}


def load_snapshot(con, path, *, acquired=False, manifest_dir=None, scope="expanded"):
    path = path.resolve()
    source_rows = list(records(path))
    manifest, method, retrieved = source_manifest(path, source_rows)
    content_sha, selected_bank_count = content_hash(source_rows)
    selected = selected_rows(source_rows, scope=scope)
    snapshot_id = content_sha
    scope_id = SCOPE_IDS[scope]
    scope_json = json.dumps({"scope_id": scope_id, "measures": list(scope_measures(scope).values())},
                            sort_keys=True)
    existing = con.execute("SELECT snapshot_id FROM source_snapshots WHERE snapshot_id = ?",
                           [snapshot_id]).fetchone()
    if existing:
        stored = observations(con, snapshot_id)
        for key, row in selected.items():
            if key in stored:
                value = raw_value(row)
                _, status = numeric_value(value)
                if stored[key] != (field(row, "label"), value, status):
                    raise ValueError(f"Stored observation conflicts with frozen source: {key}")
        new_rows = {key: row for key, row in selected.items() if key not in stored}
        recorded = con.execute("SELECT selected_observation_count FROM scope_loads "
                               "WHERE snapshot_id = ? AND scope_id = ?", [snapshot_id, scope_id]).fetchone()
        if recorded and recorded[0] != len(selected):
            raise ValueError(f"Scope {scope_id} changed without a new scope ID")
        if new_rows or not recorded:
            con.execute("BEGIN TRANSACTION")
            try:
                for key, row in new_rows.items():
                    value = raw_value(row)
                    number, status = numeric_value(value)
                    con.execute("INSERT INTO raw_observations VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                                [snapshot_id, *key, field(row, "bank"), field(row, "group"),
                                 field(row, "return"), field(row, "label"), value, number, status,
                                 str(row["_id"]) if row.get("_id") is not None else None,
                                 json.dumps(row, ensure_ascii=False)])
                if not recorded:
                    con.execute("INSERT INTO scope_loads VALUES (?, ?, ?, ?, ?)",
                                [snapshot_id, scope_id, len(selected), scope_json,
                                 datetime.now(timezone.utc).isoformat()])
                con.execute("COMMIT")
            except Exception:
                con.execute("ROLLBACK")
                raise
        if acquired:
            path.unlink()
            path.with_suffix(".manifest.json").unlink()
        return snapshot_id, False, None
    old = con.execute("SELECT snapshot_id FROM source_snapshots ORDER BY loaded_utc DESC LIMIT 1").fetchone()
    loaded = datetime.now(timezone.utc).isoformat()
    meta = {"snapshot_id": snapshot_id, "content_sha256": content_sha,
            "content_hash_method": "sorted_normalized_selected_bank_records_v1",
            "raw_sha256": manifest["sha256"], "source_url": manifest["source"],
            "acquisition_method": method, "retrieved_utc": retrieved,
            "source_manifest": manifest, "raw_path": str(path),
            "source_row_count": len(source_rows), "selected_bank_row_count": selected_bank_count,
            "selected_observation_count": len(selected), "scope": {"institution_ids": list(BANKS),
            "dpas": list(scope_measures(scope)), "scope_id": scope_id}}
    con.execute("BEGIN TRANSACTION")
    try:
        con.execute("INSERT INTO source_snapshots VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                    [snapshot_id, content_sha, manifest["sha256"], manifest["source"], method,
                     retrieved, str(path), len(source_rows), selected_bank_count, len(selected),
                     json.dumps(meta, ensure_ascii=False), loaded])
        data = []
        for key, row in selected.items():
            value = raw_value(row)
            number, status = numeric_value(value)
            data.append((snapshot_id, *key, field(row, "bank"), field(row, "group"),
                         field(row, "return"), field(row, "label"), value, number, status,
                         str(row["_id"]) if row.get("_id") is not None else None,
                         json.dumps(row, ensure_ascii=False)))
        con.executemany("INSERT INTO raw_observations VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)", data)
        con.execute("INSERT INTO scope_loads VALUES (?, ?, ?, ?, ?)",
                    [snapshot_id, scope_id, len(selected), scope_json, loaded])
        diff = compare(con, old[0], snapshot_id) if old else None
        if diff:
            con.execute("INSERT INTO snapshot_diffs VALUES (?, ?, ?, ?, ?, ?)",
                        [old[0], snapshot_id, *diff["counts"].values(), json.dumps(diff, ensure_ascii=False)])
        con.execute("COMMIT")
    except Exception:
        con.execute("ROLLBACK")
        raise
    manifest_dir = manifest_dir or ROOT / "data" / "manifests"
    manifest_dir.mkdir(parents=True, exist_ok=True)
    (manifest_dir / f"{snapshot_id}.json").write_text(
        json.dumps(meta, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return snapshot_id, True, diff


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db", type=Path, default=ROOT / "data" / "bcar.duckdb")
    parser.add_argument("--scope", choices=SCOPE_IDS, default="expanded",
                        help="Observation selection (default: expanded; original preserves the 90-cell audit)")
    parser.add_argument("--manifest-dir", type=Path, default=None,
                        help="Directory for content manifests (default: data/manifests)")
    commands = parser.add_subparsers(dest="command", required=True)
    fetch = commands.add_parser("fetch", help="API fetch, with automatic official CSV fallback")
    source_options = fetch.add_mutually_exclusive_group()
    source_options.add_argument("--api-only", action="store_true", help="Fail instead of using CSV fallback")
    source_options.add_argument("--csv-only", action="store_true", help="Download the official CSV directly")
    replay = commands.add_parser("replay", help="Offline load of a frozen raw snapshot")
    replay.add_argument("snapshot", type=Path)
    diff_command = commands.add_parser("compare", help="Compare two loaded source versions")
    diff_command.add_argument("from_id")
    diff_command.add_argument("to_id")
    args = parser.parse_args()
    con = connect(args.db)
    try:
        if args.command == "compare":
            print(json.dumps(compare(con, args.from_id, args.to_id), indent=2))
            return
        before_count = con.execute("SELECT COUNT(*) FROM raw_observations").fetchone()[0]
        if args.command == "replay":
            path, acquired = args.snapshot, False
            snapshot_id, inserted, diff = load_snapshot(con, path, acquired=acquired,
                                                       manifest_dir=args.manifest_dir, scope=args.scope)
        else:
            if args.csv_only:
                path = fetch_csv()
                snapshot_id, inserted, diff = load_snapshot(con, path, acquired=True,
                                                           manifest_dir=args.manifest_dir, scope=args.scope)
            else:
                try:
                    path = fetch_api()
                    snapshot_id, inserted, diff = load_snapshot(con, path, acquired=True,
                                                               manifest_dir=args.manifest_dir, scope=args.scope)
                except (OSError, ValueError, RuntimeError, KeyError, TypeError) as exc:
                    if args.api_only:
                        raise
                    print(f"API incomplete/unavailable ({exc}); downloading official CSV", file=sys.stderr)
                    path = fetch_csv()
                    snapshot_id, inserted, diff = load_snapshot(con, path, acquired=True,
                                                               manifest_dir=args.manifest_dir, scope=args.scope)
        count = con.execute("SELECT COUNT(*) FROM raw_observations WHERE snapshot_id = ?",
                            [snapshot_id]).fetchone()[0]
        after_count = con.execute("SELECT COUNT(*) FROM raw_observations").fetchone()[0]
        status = "loaded" if inserted else "scope-expanded" if after_count > before_count else "unchanged"
        print(f"snapshot_id={snapshot_id} status={status} observations={count} scope={SCOPE_IDS[args.scope]}")
        if diff:
            print(json.dumps(diff, indent=2))
    finally:
        con.close()


if __name__ == "__main__":
    main()
