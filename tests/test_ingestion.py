"""Synthetic logic fixtures; these are not OSFI observations."""

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import ingest_bcar as ingest
import profile_bcar as source


def fake_row(bank_id, dpa, value="12.34", record_id=None, year=2023, quarter=1):
    row = {
        "Fiscal Year/Annee fiscale": str(year),
        "Fiscal Quarter": f"Q{quarter} - {year}",
        "Id": bank_id,
        "Total All Banks/Total Industry Groups/FIs": source.BANKS[bank_id],
        "Industry Group": "Domestic Banks",
        "Return/Releve": "BA",
        "Data Point Address/Adresse de point de donnee": dpa,
        "Data Point Address Label": ingest.MEASURES[dpa]["measure_label"],
        "Measure Value/Valeur de mesure": value,
    }
    if record_id is not None:
        row["_id"] = record_id
    return row


def write_snapshot(folder, values=None, source_url=source.API):
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / "synthetic.jsonl"
    rows = [fake_row(bank_id, dpa, (values or {}).get((bank_id, dpa), "12.34"), index)
            for index, (bank_id, dpa) in enumerate(
                ((bank_id, dpa) for bank_id in source.BANKS for dpa in ingest.DPAS), 1)]
    path.write_text("".join(json.dumps(row) + "\n" for row in rows), encoding="utf-8")
    manifest = {"source": source_url, "retrieved_utc": "2026-01-01T00:00:00Z",
                "row_count": len(rows), "bytes": path.stat().st_size,
                "sha256": source.digest(path)}
    path.with_suffix(".manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
    return path


def test_api_pagination_checks_all_pages_and_rejects_incomplete(monkeypatch, tmp_path):
    monkeypatch.setattr(source, "ROOT", tmp_path)

    def page(filters, limit, offset):
        bank_id = filters["Id"]
        rows = [fake_row(bank_id, "1000", record_id=int(bank_id) * 10 + index)
                for index in range(3)]
        return {"total": 3, "records": rows[offset:offset + limit]}

    monkeypatch.setattr(source, "api_page", page)
    path = source.fetch_api(page_size=2)
    assert sum(1 for _ in source.records(path)) == 9
    assert json.loads(path.with_suffix(".manifest.json").read_text())["row_count"] == 9

    def broken_page(filters, limit, offset):
        result = page(filters, limit, offset)
        if offset == 2:
            result["records"] = []
        return result

    monkeypatch.setattr(source, "api_page", broken_page)
    with pytest.raises(RuntimeError, match="page size inconsistent"):
        source.fetch_api(page_size=2)


def test_idempotent_replay_and_order_independent_hash(monkeypatch, tmp_path):
    monkeypatch.setattr(ingest, "ROOT", tmp_path)
    path = write_snapshot(tmp_path / "first")
    con = ingest.connect(tmp_path / "test.duckdb")
    try:
        first = ingest.load_snapshot(con, path)
        second = ingest.load_snapshot(con, path)
        assert first[1] is True and second[1] is False
        assert con.execute("SELECT COUNT(*) FROM source_snapshots").fetchone()[0] == 1
        assert con.execute("SELECT COUNT(*) FROM raw_observations").fetchone()[0] == 6
        rows = list(source.records(path))
        assert ingest.content_hash(rows) == ingest.content_hash(list(reversed(rows)))
    finally:
        con.close()


def test_expanded_scope_preserves_original_source_manifest(monkeypatch, tmp_path):
    monkeypatch.setattr(ingest, "ROOT", tmp_path)
    path = tmp_path / "synthetic_full.jsonl"
    rows = []
    for year in range(2023, 2027):
        for quarter in range(1, 5):
            if (year, quarter) > (2026, 3):
                continue
            for bank_id in source.BANKS:
                for dpa, definition in ingest.MEASURES.items():
                    if (year, quarter) >= (definition["start_year"], definition["start_quarter"]):
                        rows.append(fake_row(bank_id, dpa, record_id=len(rows) + 1,
                                             year=year, quarter=quarter))
    path.write_text("".join(json.dumps(row) + "\n" for row in rows), encoding="utf-8")
    path.with_suffix(".manifest.json").write_text(json.dumps({
        "source": source.API, "retrieved_utc": "2026-01-01T00:00:00Z",
        "row_count": len(rows), "bytes": path.stat().st_size, "sha256": source.digest(path),
    }), encoding="utf-8")
    con = ingest.connect(tmp_path / "scope_test.duckdb")
    try:
        snapshot_id, inserted, _ = ingest.load_snapshot(con, path, scope="original")
        assert inserted
        original_manifest = (tmp_path / "data" / "manifests" / f"{snapshot_id}.json").read_bytes()
        assert con.execute("SELECT COUNT(*) FROM raw_observations").fetchone()[0] == 90
        second_id, inserted, _ = ingest.load_snapshot(con, path, scope="expanded")
        assert second_id == snapshot_id and not inserted
        assert con.execute("SELECT COUNT(*) FROM source_snapshots").fetchone()[0] == 1
        assert con.execute("SELECT selected_observation_count FROM source_snapshots").fetchone()[0] == 90
        assert con.execute("SELECT COUNT(*) FROM raw_observations").fetchone()[0] == 309
        assert con.execute("SELECT COUNT(*) FROM scope_loads").fetchone()[0] == 2
        ingest.load_snapshot(con, path, scope="expanded")
        assert con.execute("SELECT COUNT(*) FROM raw_observations").fetchone()[0] == 309
        assert (tmp_path / "data" / "manifests" / f"{snapshot_id}.json").read_bytes() == original_manifest
    finally:
        con.close()


def test_changed_value_keeps_both_versions_and_records_diff(monkeypatch, tmp_path):
    monkeypatch.setattr(ingest, "ROOT", tmp_path)
    first = write_snapshot(tmp_path / "first")
    revised = write_snapshot(tmp_path / "revised", {("27997", "1000"): "12.35"})
    con = ingest.connect(tmp_path / "test.duckdb")
    try:
        old_id, _, _ = ingest.load_snapshot(con, first)
        new_id, inserted, diff = ingest.load_snapshot(con, revised)
        assert inserted and old_id != new_id
        assert diff["counts"] == {"added": 0, "removed": 0, "changed": 1}
        assert diff["changed"][0]["key"] == ("27997", "2023", "Q1 - 2023", "1000")
        assert con.execute("SELECT COUNT(*) FROM source_snapshots").fetchone()[0] == 2
        assert con.execute("SELECT COUNT(*) FROM raw_observations").fetchone()[0] == 12
        assert con.execute("SELECT COUNT(*) FROM snapshot_diffs").fetchone()[0] == 1
    finally:
        con.close()


def test_missing_and_invalid_values_are_not_zero(monkeypatch, tmp_path):
    monkeypatch.setattr(ingest, "ROOT", tmp_path)
    path = write_snapshot(tmp_path / "values", {("27997", "1000"): None,
                                                ("27999", "1008"): "N/A"})
    con = ingest.connect(tmp_path / "test.duckdb")
    try:
        ingest.load_snapshot(con, path)
        rows = con.execute("""SELECT institution_id, dpa, raw_value, numeric_value, value_status
                              FROM raw_observations WHERE value_status <> 'numeric'
                              ORDER BY institution_id, dpa""").fetchall()
        assert rows == [("27997", "1000", None, None, "missing"),
                        ("27999", "1008", "N/A", None, "invalid")]
    finally:
        con.close()


def test_missing_coverage_rejected():
    rows = [fake_row(bank_id, dpa) for bank_id in source.BANKS for dpa in ingest.DPAS]
    with pytest.raises(ValueError, match="Incomplete bank x DPA"):
        ingest.selected_rows(rows[:-1])


def test_incomplete_api_scope_falls_back_to_csv(monkeypatch, tmp_path, capsys):
    monkeypatch.setattr(ingest, "ROOT", tmp_path)
    incomplete = write_snapshot(tmp_path / "api")
    lines = incomplete.read_text(encoding="utf-8").splitlines()
    incomplete.write_text("\n".join(lines[:-1]) + "\n", encoding="utf-8")
    manifest_path = incomplete.with_suffix(".manifest.json")
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    manifest.update({"row_count": 5, "bytes": incomplete.stat().st_size,
                     "sha256": source.digest(incomplete)})
    manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
    complete_csv = write_snapshot(tmp_path / "csv", source_url=source.CSV_URL)
    monkeypatch.setattr(ingest, "fetch_api", lambda: incomplete)
    monkeypatch.setattr(ingest, "fetch_csv", lambda: complete_csv)
    monkeypatch.setattr(sys, "argv", ["ingest_bcar.py", "--db", str(tmp_path / "test.duckdb"), "fetch"])
    ingest.main()
    assert "API incomplete/unavailable" in capsys.readouterr().err
    con = ingest.connect(tmp_path / "test.duckdb")
    try:
        assert con.execute("SELECT acquisition_method FROM source_snapshots").fetchone()[0] == "csv"
        assert con.execute("SELECT COUNT(*) FROM raw_observations").fetchone()[0] == 6
    finally:
        con.close()


def test_dbt_models_synthetic_revision(monkeypatch, tmp_path):
    project_root = Path(__file__).resolve().parents[1]
    monkeypatch.setattr(ingest, "ROOT", tmp_path)
    first = write_snapshot(tmp_path / "first")
    revised = write_snapshot(tmp_path / "revised", {("27997", "1000"): "12.35"})
    database = tmp_path / "revision_test.duckdb"
    con = ingest.connect(database)
    try:
        ingest.load_snapshot(con, first)
        newer_id, _, _ = ingest.load_snapshot(con, revised)
    finally:
        con.close()
    dbt = Path(sys.executable).with_name("dbt.exe" if os.name == "nt" else "dbt")
    env = dict(os.environ, BCAR_DUCKDB_PATH=str(database))
    result = subprocess.run([str(dbt), "build", "--profiles-dir", ".", "--project-dir", ".",
                             "--quiet"], cwd=project_root, env=env, capture_output=True, text=True)
    assert result.returncode == 0, result.stdout + result.stderr
    con = ingest.connect(database)
    try:
        revision = con.execute("""SELECT change_type, institution_id, dpa, old_raw_value,
                                new_raw_value FROM analytics.fct_source_observation_revisions""").fetchall()
        assert revision == [("changed", "27997", "1000", "12.34", "12.35")]
        assert con.execute("SELECT snapshot_id FROM analytics.int_current_snapshot").fetchone()[0] == newer_id
        assert con.execute("SELECT COUNT(*) FROM analytics.fct_bank_capital_observations").fetchone()[0] == 6
    finally:
        con.close()


def test_api_exposes_synthetic_missing_value(monkeypatch, tmp_path):
    from fastapi.testclient import TestClient
    from app.main import app

    project_root = Path(__file__).resolve().parents[1]
    monkeypatch.setattr(ingest, "ROOT", tmp_path)
    source_file = write_snapshot(tmp_path / "missing", {("27997", "1000"): None})
    database = tmp_path / "missing_value.duckdb"
    con = ingest.connect(database)
    try:
        ingest.load_snapshot(con, source_file)
    finally:
        con.close()
    dbt = Path(sys.executable).with_name("dbt.exe" if os.name == "nt" else "dbt")
    env = dict(os.environ, BCAR_DUCKDB_PATH=str(database))
    result = subprocess.run([str(dbt), "run", "--profiles-dir", ".", "--project-dir", ".",
                             "--quiet"], cwd=project_root, env=env, capture_output=True, text=True)
    assert result.returncode == 0, result.stdout + result.stderr
    monkeypatch.setenv("BCAR_DUCKDB_PATH", str(database))
    with TestClient(app) as api:
        row = api.get("/api/observations?institution_id=27997&dpa=1000").json()["observations"][0]
        assert row["raw_value"] is None
        assert row["value"] is None
        assert row["value_status"] == "missing"
        coverage = api.get("/api/coverage").json()
        assert coverage["missing_or_invalid_values"] == 1
        assert coverage["gaps"][0]["institution_id"] == "27997"
