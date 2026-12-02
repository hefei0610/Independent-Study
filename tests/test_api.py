"""Read-only API checks against the audited local DuckDB snapshot."""

from pathlib import Path

import duckdb
from fastapi.testclient import TestClient

from app.main import app


ROOT = Path(__file__).resolve().parents[1]
AUDIT_ID = "59b08d82774e6b72556c4a82131ce22d333d4683f818ae69b28dc2a0d0be2f1f"


def client(monkeypatch):
    monkeypatch.setenv("BCAR_DUCKDB_PATH", str(ROOT / "data" / "bcar.duckdb"))
    return TestClient(app)


def test_current_baseline_and_lineage(monkeypatch):
    with client(monkeypatch) as api:
        health = api.get("/api/health")
        assert health.status_code == 200
        assert health.json()["snapshot"]["snapshot_id"] == AUDIT_ID
        result = api.get("/api/observations?limit=500").json()
        assert result["total"] == result["returned"] == 309
        assert len({(r["institution_id"], r["fiscal_year"], r["fiscal_quarter"], r["dpa"])
                    for r in result["observations"]}) == 309
        first = result["observations"][0]
        assert first["institution_id"] == "27997"
        assert first["fiscal_period"] == "2023-Q1"
        assert first["dpa"] == "1000"
        assert first["measure_label"] == "Common Equity Tier 1 (CET1) capital ratio (%)"
        assert first["raw_value"] == "12.71"
        assert first["value"] == "12.710000"
        assert first["unit"] == "%"
        assert first["api_record_id"] == "694874"
        assert first["snapshot_id"] == AUDIT_ID
        assert first["source_url"].startswith("https://open.canada.ca/data/api/3/action/datastore_search")
        assert first["source_url"].endswith("resource_id=fe7617f7-a676-4966-aae3-c4cfbab4b935")
        assert first["retrieved_utc"] == "20261123T050240Z"


def test_multi_bank_filters_and_result_limit(monkeypatch):
    with client(monkeypatch) as api:
        params = [("institution_id", "27997"), ("institution_id", "27999"),
                  ("dpa", "1008"), ("start_period", "2023-Q1"), ("end_period", "2023-Q4")]
        response = api.get("/api/observations", params=params)
        assert response.status_code == 200
        data = response.json()
        assert data["total"] == 8
        assert {r["institution_id"] for r in data["observations"]} == {"27997", "27999"}
        assert {r["dpa"] for r in data["observations"]} == {"1008"}
        assert all("before floor" in r["measure_label"] for r in data["observations"])
        assert [r["fiscal_period"] for r in data["observations"]] == [
            "2023-Q1", "2023-Q1", "2023-Q2", "2023-Q2",
            "2023-Q3", "2023-Q3", "2023-Q4", "2023-Q4",
        ]
        page = api.get("/api/observations", params=[*params, ("limit", "2"), ("offset", "2")]).json()
        assert page["total"] == 8 and page["returned"] == 2
        assert page["observations"] == data["observations"][2:4]
        assert api.get("/api/observations?limit=501").status_code == 422


def test_invalid_and_empty_filters(monkeypatch):
    with client(monkeypatch) as api:
        for query in ["institution_id=99999", "dpa=9999", "start_period=2023-01",
                      "start_period=2024-Q1&end_period=2023-Q4"]:
            response = api.get("/api/observations?" + query)
            assert response.status_code == 422
            assert response.json()["detail"]
        empty = api.get("/api/observations?dpa=1000&start_period=2030-Q1&end_period=2030-Q4")
        assert empty.status_code == 200
        assert empty.json()["total"] == 0
        assert empty.json()["observations"] == []
        assert empty.json()["snapshot"]["snapshot_id"] == AUDIT_ID


def test_dimensions_coverage_quality_and_dashboard(monkeypatch):
    with client(monkeypatch) as api:
        banks = api.get("/api/institutions").json()["institutions"]
        assert [r["institution_id"] for r in banks] == ["27997", "27999", "28002"]
        measures = api.get("/api/measures").json()["measures"]
        assert [r["dpa"] for r in measures] == ["1000", "1008", "1009", "1189", "1202", "1551", "1606", "1639"]
        assert measures[1]["display_name"] == "Before-floor Tier 1 ratio"
        assert measures[2]["display_name"] == "Before-floor Total ratio"
        assert measures[5]["start_period"] == "2026-Q1"
        assert measures[5]["unit"] == "CAD thousands"
        periods = api.get("/api/periods").json()["periods"]
        assert len(periods) == 15
        assert periods[0]["key"] == "2023-Q1" and periods[-1]["key"] == "2026-Q3"
        coverage = api.get("/api/coverage").json()
        assert coverage["expected_cells"] == coverage["present"] == 309
        assert coverage["missing_observations"] == coverage["missing_or_invalid_values"] == 0
        assert coverage["gaps"] == []
        quality = api.get("/api/quality").json()
        assert quality["source_versions"] == 1
        assert quality["snapshot"]["initial_selected_observation_count"] == 90
        assert quality["snapshot"]["selected_observation_count"] == 309
        assert quality["snapshot"]["scope_id"] == "major_capital_v2"
        assert quality["recorded_changed_observations"] == 0
        versions = api.get("/api/versions").json()
        assert versions["current_snapshot_id"] == AUDIT_ID
        assert len(versions["versions"]) == 1 and versions["comparisons"] == []
        assert api.get("/").status_code == 200
        assert "Canadian Bank Capital" in api.get("/").text
        assert api.get("/static/app.js").status_code == 200
        assert api.get("/openapi.json").status_code == 200


def test_expanded_amount_and_ratio_windows(monkeypatch):
    with client(monkeypatch) as api:
        cet1_amount = api.get("/api/observations?dpa=1551").json()
        assert cet1_amount["total"] == 9
        assert cet1_amount["observations"][0]["fiscal_period"] == "2026-Q1"
        assert cet1_amount["observations"][0]["unit"] == "CAD thousands"
        assert cet1_amount["observations"][0]["unit_family"] == "amount"
        assert cet1_amount["observations"][0]["value"] is not None
        assert api.get("/api/coverage?dpa=1551").json()["expected_cells"] == 9
        total_before_floor = api.get("/api/observations?dpa=1009").json()
        assert total_before_floor["total"] == 42
        assert total_before_floor["observations"][0]["unit_family"] == "ratio"
        assert "before floor" in total_before_floor["observations"][0]["measure_label"]
        for dpa in ["1189", "1202", "1606", "1639"]:
            assert api.get(f"/api/observations?dpa={dpa}").json()["total"] == 42


def test_measure_specific_coverage_matrix(monkeypatch):
    with client(monkeypatch) as api:
        response = api.get("/api/coverage/matrix")
        assert response.status_code == 200
        matrix = response.json()
        assert matrix["snapshot"]["snapshot_id"] == AUDIT_ID
        assert len(matrix["rows"]) == 8 * 3
        assert (matrix["expected_cells"], matrix["numeric_present"], matrix["missing_cells"]) == (309, 309, 0)
        by_key = {(row["dpa"], row["institution_id"]): row for row in matrix["rows"]}
        expected = {
            "1000": ("2023-Q1", 15), "1008": ("2023-Q1", 15),
            "1009": ("2023-Q2", 14), "1189": ("2023-Q2", 14),
            "1202": ("2023-Q2", 14), "1606": ("2023-Q2", 14),
            "1639": ("2023-Q2", 14), "1551": ("2026-Q1", 3),
        }
        for dpa, (first, count) in expected.items():
            for bank_id in ("27997", "27999", "28002"):
                row = by_key[dpa, bank_id]
                assert row["selected_start_period"] == row["observed_start_period"] == first
                assert row["selected_end_period"] == row["observed_end_period"] == "2026-Q3"
                assert row["expected_cells"] == row["record_count"] == row["numeric_count"] == count
                assert row["missing_cells"] == 0


def test_missing_database_and_models_have_actionable_errors(monkeypatch, tmp_path):
    missing = tmp_path / "missing.duckdb"
    monkeypatch.setenv("BCAR_DUCKDB_PATH", str(missing))
    with TestClient(app) as api:
        response = api.get("/api/health")
        assert response.status_code == 503
        assert "Replay a raw snapshot" in response.json()["detail"]
    unbuilt = tmp_path / "unbuilt.duckdb"
    con = duckdb.connect(str(unbuilt))
    con.close()
    monkeypatch.setenv("BCAR_DUCKDB_PATH", str(unbuilt))
    with TestClient(app) as api:
        response = api.get("/api/observations")
        assert response.status_code == 503
        assert "Run dbt build" in response.json()["detail"]
