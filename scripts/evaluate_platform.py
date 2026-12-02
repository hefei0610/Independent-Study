"""Reconcile the frozen BCAR snapshot and rebuild it twice in isolated DuckDB files."""

import argparse
import hashlib
import json
import os
import subprocess
import sys
from decimal import Decimal
from pathlib import Path

import duckdb
from fastapi.testclient import TestClient

import ingest_bcar as ingest
import profile_bcar as source


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
FROZEN_ID = "59b08d82774e6b72556c4a82131ce22d333d4683f818ae69b28dc2a0d0be2f1f"
FROZEN_INPUT = ROOT / "data" / "raw" / "bcar_api_selected_20261123T050240Z.jsonl"
KEY_FIELDS = ("institution_id", "fiscal_year", "fiscal_quarter", "dpa")
SAMPLE_PERIODS = {
    "original": {("2023", "Q1 - 2023"), ("2026", "Q3 - 2026")},
    "expanded": {("2026", "Q3 - 2026")},
}


def rows_as_dicts(db, query, params=()):
    cursor = db.execute(query, params)
    columns = [column[0] for column in cursor.description]
    return [dict(zip(columns, row)) for row in cursor.fetchall()]


def row_key(row):
    return tuple(row[column] for column in KEY_FIELDS)


def keyed(rows):
    result = {row_key(row): row for row in rows}
    if len(result) != len(rows):
        raise AssertionError("Duplicate bank/fiscal-year/fiscal-quarter/DPA keys")
    return result


def observation_hash(rows, unit_by_dpa, scope):
    digest = hashlib.sha256()
    for key in sorted(rows):
        row = rows[key]
        canonical = {column: row[column] for column in KEY_FIELDS}
        canonical.update({
            "snapshot_id": row["snapshot_id"],
            "measure_label": row["original_measure_label"],
            "raw_value": row["raw_value"],
            "ratio_percent" if scope == "original" else "numeric_value":
                format(row["ratio_percent"] if scope == "original" else row["numeric_value"], ".6f"),
            "value_status": row["value_status"],
            "unit": unit_by_dpa[row["dpa"]],
        })
        digest.update(json.dumps(canonical, sort_keys=True, ensure_ascii=False,
                                 separators=(",", ":")).encode("utf-8"))
        digest.update(b"\n")
    return digest.hexdigest()


def reconcile(db_path, scope="original"):
    db_path = Path(db_path).resolve()
    dpas = list(ingest.scope_measures(scope))
    expected_count = 90 if scope == "original" else 309
    placeholders = ", ".join("?" for _ in dpas)
    with duckdb.connect(str(db_path), read_only=True) as db:
        versions = rows_as_dicts(db, "SELECT snapshot_id, raw_sha256, source_url, "
                                 "source_row_count, selected_observation_count, manifest_json "
                                 "FROM main.source_snapshots")
        if len(versions) != 1 or versions[0]["snapshot_id"] != FROZEN_ID:
            raise AssertionError("This evaluation requires exactly the frozen audit snapshot")
        version = versions[0]
        manifest = json.loads(version["manifest_json"])
        source_path = Path(manifest["raw_path"])
        if not source_path.is_file() or source.digest(source_path) != version["raw_sha256"]:
            raise AssertionError("Frozen raw source is missing or its checksum changed")
        raw = keyed(rows_as_dicts(db, """
            SELECT snapshot_id, institution_id, fiscal_year, fiscal_quarter, dpa,
                   institution_name, measure_label, raw_value, numeric_value,
                   value_status, api_record_id, source_record_json
            FROM main.raw_observations WHERE snapshot_id = ?
        """ + f" AND dpa IN ({placeholders})", [FROZEN_ID, *dpas]))
        modeled = keyed(rows_as_dicts(db, """
            SELECT snapshot_id, institution_id, fiscal_year, fiscal_quarter, dpa,
                   institution_name, original_measure_label, raw_value,
                   numeric_value, ratio_percent, value_status, api_record_id
            FROM analytics.fct_bank_capital_observations
        """ + f" WHERE dpa IN ({placeholders})", dpas))
        measures = rows_as_dicts(db, "SELECT dpa, measure_label, unit_symbol FROM analytics.dim_measures")
        unit_by_dpa = {row["dpa"]: row["unit_symbol"] for row in measures}
        measure_labels = {row["dpa"]: row["measure_label"] for row in measures}
        coverage = rows_as_dicts(db, "SELECT coverage_status, COUNT(*) AS cells "
                                 "FROM analytics.fct_bank_measure_coverage "
                                 + f"WHERE dpa IN ({placeholders}) GROUP BY coverage_status", dpas)
        revision_count = db.execute("SELECT COUNT(*) FROM analytics.fct_source_observation_revisions").fetchone()[0]

    previous = os.environ.get("BCAR_DUCKDB_PATH")
    os.environ["BCAR_DUCKDB_PATH"] = str(db_path)
    try:
        from app.main import app
        with TestClient(app) as client:
            responses = []
            for dpa in ([None] if scope == "expanded" else dpas):
                params = {"limit": 500}
                if dpa:
                    params["dpa"] = dpa
                response = client.get("/api/observations", params=params)
                response.raise_for_status()
                responses.append(response.json())
            payload = {"snapshot": responses[0]["snapshot"],
                       "total": sum(item["total"] for item in responses),
                       "returned": sum(item["returned"] for item in responses),
                       "observations": [row for item in responses for row in item["observations"]]}
    finally:
        if previous is None:
            os.environ.pop("BCAR_DUCKDB_PATH", None)
        else:
            os.environ["BCAR_DUCKDB_PATH"] = previous

    api = keyed(payload["observations"])
    source_manifest = manifest["source_manifest"]
    expected_source_url = version["source_url"]
    if manifest["acquisition_method"] == "api":
        expected_source_url += f'?resource_id={source_manifest["resource_id"]}'
    if payload["snapshot"]["snapshot_id"] != FROZEN_ID or payload["snapshot"]["source_url"] != expected_source_url:
        raise AssertionError("API snapshot metadata does not identify the frozen BCAR resource")
    if not raw.keys() == modeled.keys() == api.keys():
        raise AssertionError("Source, model and API do not have the same natural keys")
    if len(raw) != expected_count or payload["total"] != expected_count or payload["returned"] != expected_count:
        raise AssertionError(f"Frozen {scope} scope does not have {expected_count} cells")
    samples = []
    for key in sorted(raw):
        original, model, served = raw[key], modeled[key], api[key]
        record = json.loads(original["source_record_json"])
        source_value = ingest.raw_value(record)
        if (source.field(record, "id") != original["institution_id"]
                or source.field(record, "year") != original["fiscal_year"]
                or source.field(record, "quarter") != original["fiscal_quarter"]
                or source.field(record, "dpa") != original["dpa"]
                or source.field(record, "label") != original["measure_label"]
                or source.field(record, "bank") != original["institution_name"]
                or source_value != original["raw_value"]):
            raise AssertionError(f"Stored source record disagrees with raw columns: {key}")
        modeled_number = model["ratio_percent"] if scope == "original" else model["numeric_value"]
        if (original["value_status"] != "numeric" or source_value is None
                or original["numeric_value"] is None or modeled_number is None
                or served["value"] is None):
            raise AssertionError(f"Frozen selected value is not numeric: {key}")
        source_number = Decimal(str(source_value))
        if not (source_number == original["numeric_value"] == modeled_number
                == Decimal(served["value"])):
            raise AssertionError(f"Source/model/API numeric mismatch: {key}")
        if (model["snapshot_id"] != FROZEN_ID or served["snapshot_id"] != FROZEN_ID
                or original["measure_label"] != model["original_measure_label"]
                or model["original_measure_label"] != served["measure_label"]
                or measure_labels[model["dpa"]] != served["measure_label"]
                or model["raw_value"] != served["raw_value"]
                or model["api_record_id"] != served["api_record_id"]
                or model["institution_name"] != served["institution_name"]
                or unit_by_dpa[model["dpa"]] != served["unit"]
                or served["source_url"] != expected_source_url):
            raise AssertionError(f"Source/model/API lineage mismatch: {key}")
        if (original["fiscal_year"], original["fiscal_quarter"]) in SAMPLE_PERIODS[scope]:
            samples.append({
                "institution": f'{original["institution_name"]} ({original["institution_id"]})',
                "fiscal_period": original["fiscal_quarter"],
                "dpa": original["dpa"], "measure_label": original["measure_label"],
                "source_raw_value": source_value,
                "modeled_value": format(modeled_number, ".6f"),
                "api_value": served["value"], "unit": served["unit"],
                "difference": format(modeled_number - source_number, ".6f"),
                "snapshot_id": served["snapshot_id"], "source_url": served["source_url"],
            })
    expected_samples = 12 if scope == "original" else 24
    if len(samples) != expected_samples:
        raise AssertionError(f"Expected {expected_samples} source samples, got {len(samples)}")
    coverage_by_status = {row["coverage_status"]: row["cells"] for row in coverage}
    if coverage_by_status != {"present_numeric": expected_count}:
        raise AssertionError("Frozen coverage differs from the selected scope")
    return {
        "scope": scope,
        "snapshot_id": FROZEN_ID,
        "raw_sha256": version["raw_sha256"],
        "raw_source_row_count": version["source_row_count"],
        "selected_observations": len(raw),
        "source_model_api_matches": len(raw),
        "unique_natural_keys": len(modeled),
        "invalid_or_missing_selected_values": 0,
        "coverage": coverage_by_status,
        "real_revision_rows": revision_count,
        "sorted_final_observations_sha256": observation_hash(modeled, unit_by_dpa, scope),
        "samples": samples,
    }


def markdown_table(samples):
    lines = [
        "| Institution | Fiscal period | DPA / exact source label | OSFI raw | Model | API | Unit | Difference | Snapshot | Source URL |",
        "|---|---|---|---:|---:|---:|---|---:|---|---|",
    ]
    for sample in samples:
        lines.append("| " + " | ".join([
            sample["institution"], sample["fiscal_period"],
            f'{sample["dpa"]} {sample["measure_label"]}',
            sample["source_raw_value"], sample["modeled_value"], sample["api_value"],
            sample["unit"], sample["difference"], "S1", "[BCAR API][bcar-api]",
        ]) + " |")
    lines.extend(["", f'S1 = `{samples[0]["snapshot_id"]}`.',
                  f'[bcar-api]: {samples[0]["source_url"]}'])
    return "\n".join(lines) + "\n"


def run_logged(command, *, env, log_path):
    completed = subprocess.run(command, cwd=ROOT, env=env, capture_output=True, text=True)
    log_path.write_text(completed.stdout + completed.stderr, encoding="utf-8")
    if completed.returncode:
        raise RuntimeError(f"Command failed ({completed.returncode}): {' '.join(command)}; see {log_path}")
    return {"command": command, "exit_code": completed.returncode, "log": str(log_path)}


def rebuild(input_path, output_dir, scope="original"):
    input_path = Path(input_path).resolve()
    output_dir = Path(output_dir).resolve()
    manifest = json.loads(input_path.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    if source.digest(input_path) != manifest["sha256"]:
        raise AssertionError("Input snapshot checksum does not match its manifest")
    if output_dir.exists():
        raise FileExistsError(f"Choose a new empty output directory: {output_dir}")
    output_dir.mkdir(parents=True)
    dbt = Path(sys.executable).with_name("dbt.exe" if os.name == "nt" else "dbt")
    expected_count = 90 if scope == "original" else 309
    builds = []
    for number in (1, 2):
        folder = output_dir / f"build-{number}"
        folder.mkdir()
        database = folder / "bcar.duckdb"
        env = dict(os.environ, BCAR_DUCKDB_PATH=str(database))
        ingest_command = [sys.executable, str(ROOT / "scripts" / "ingest_bcar.py"),
                          "--db", str(database), "--manifest-dir", str(folder / "manifests"),
                          "--scope", scope,
                          "replay", str(input_path)]
        first = run_logged(ingest_command, env=env, log_path=folder / "ingest-first.log")
        second = run_logged(ingest_command, env=env, log_path=folder / "ingest-second.log")
        if f"status=loaded observations={expected_count}" not in (folder / "ingest-first.log").read_text(encoding="utf-8"):
            raise AssertionError("First isolated replay did not load the selected scope")
        if f"status=unchanged observations={expected_count}" not in (folder / "ingest-second.log").read_text(encoding="utf-8"):
            raise AssertionError("Second isolated replay was not idempotent")
        with duckdb.connect(str(database), read_only=True) as db:
            snapshot_count = db.execute("SELECT COUNT(*) FROM main.source_snapshots").fetchone()[0]
            raw_count = db.execute("SELECT COUNT(*) FROM main.raw_observations").fetchone()[0]
        if (snapshot_count, raw_count) != (1, expected_count):
            raise AssertionError(f"Duplicate rows after replay: {snapshot_count} snapshots, {raw_count} observations")
        target = folder / "target"
        dbt_command = [str(dbt), "build", "--profiles-dir", str(ROOT), "--project-dir", str(ROOT),
                       "--target-path", str(target), "--log-path", str(folder / "logs"),
                       "--vars", (f"{{audit_snapshot_id: {FROZEN_ID}, selection_scope: original}}"
                                  if scope == "original" else
                                  f"{{expanded_snapshot_id: {FROZEN_ID}, selection_scope: expanded}}")]
        built = run_logged(dbt_command, env=env, log_path=folder / "dbt-build.log")
        run_results = json.loads((target / "run_results.json").read_text(encoding="utf-8"))
        tests = [item for item in run_results["results"] if item["unique_id"].startswith("test.")]
        if len(tests) < 84 or any(item["status"] != "pass" for item in tests):
            raise AssertionError(f"dbt tests failed in isolated build {number}")
        result = reconcile(database, scope)
        builds.append({
            "build": number, "database": str(database), "snapshot_count": snapshot_count,
            "raw_observation_count": raw_count, "dbt_tests_passed": len(tests),
            "modeled_observations": result["selected_observations"],
            "coverage": result["coverage"],
            "sorted_final_observations_sha256": result["sorted_final_observations_sha256"],
            "source_model_api_matches": result["source_model_api_matches"],
            "commands": [first, second, built],
        })
    if builds[0]["sorted_final_observations_sha256"] != builds[1]["sorted_final_observations_sha256"]:
        raise AssertionError("The two clean builds produced different final observations")
    if source.digest(input_path) != manifest["sha256"]:
        raise AssertionError("Frozen input changed while the builds were running")
    summary = {"input": str(input_path), "input_sha256": manifest["sha256"], "scope": scope,
               "snapshot_id": FROZEN_ID, "builds": builds, "identical_final_hashes": True}
    (output_dir / "rebuild-results.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    return summary


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    compare = commands.add_parser("reconcile", help="Compare source JSON, modeled rows and FastAPI")
    compare.add_argument("--db", type=Path, default=ROOT / "data" / "bcar.duckdb")
    compare.add_argument("--output-dir", type=Path, required=True)
    compare.add_argument("--scope", choices=ingest.SCOPE_IDS, default="original")
    repeat = commands.add_parser("rebuild", help="Replay and dbt-build the frozen input twice")
    repeat.add_argument("--input", type=Path, default=FROZEN_INPUT)
    repeat.add_argument("--output-dir", type=Path, required=True)
    repeat.add_argument("--scope", choices=ingest.SCOPE_IDS, default="original")
    args = parser.parse_args()
    if args.command == "reconcile":
        result = reconcile(args.db, args.scope)
        args.output_dir.mkdir(parents=True, exist_ok=True)
        (args.output_dir / "reconciliation.json").write_text(
            json.dumps(result, indent=2) + "\n", encoding="utf-8")
        table = markdown_table(result["samples"])
        (args.output_dir / "reconciliation-table.md").write_text(table, encoding="utf-8")
        print(table)
        print(f'Matched {result["source_model_api_matches"]} cells; sorted result SHA-256 '
              f'{result["sorted_final_observations_sha256"]}')
    else:
        result = rebuild(args.input, args.output_dir, args.scope)
        print(json.dumps({"input_sha256": result["input_sha256"],
                          "identical_final_hashes": result["identical_final_hashes"],
                          "builds": [{key: build[key] for key in (
                              "build", "snapshot_count", "raw_observation_count", "dbt_tests_passed",
                              "modeled_observations", "coverage", "source_model_api_matches",
                              "sorted_final_observations_sha256")}
                              for build in result["builds"]]}, indent=2))


if __name__ == "__main__":
    main()
