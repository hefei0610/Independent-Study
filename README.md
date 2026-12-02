# Canadian bank capital data platform

An independently developed, reproducible OSFI BCAR pipeline: versioned raw
ingestion, DuckDB/dbt quality-controlled models, read-only FastAPI, and a
small local dashboard. The current scope is **three banks and eight distinct
measures** (DPAs `1000`, `1008`, `1009`, `1189`, `1551`, `1606`, `1639`, `1202`).
The [original source audit](docs/scope.md) and [expanded measure audit](docs/metrics-expansion.md)
document exact labels, units, start periods and exclusions. `1008` is
**before-floor Tier 1 ratio** and `1009` is **before-floor Total ratio**, not
an unqualified or after-floor series. Source periods remain fiscal, not
invented calendar dates. The separate OSFI LR return is not included.

## Setup

Use Python 3.11. From the repository root in PowerShell:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
```

`requirements.txt`, `requirements-dev.txt` and optional
`requirements-browser.txt` pin compatible dependencies. The default database
is `data/bcar.duckdb`. Set `BCAR_DUCKDB_PATH` and pass the same path to
ingestion with `--db PATH` if another location is needed.

## Offline Replay and Build

The existing frozen source file has **34,791 BCAR records** for the selected
banks. Start here; no network access is needed:

```powershell
.\.venv\Scripts\python.exe scripts/profile_metrics_expansion.py --audit-dpas 1000,1008,1009,1189,1551,1606,1639,1202
.\.venv\Scripts\python.exe scripts/ingest_bcar.py --scope expanded replay data/raw/bcar_api_selected_20261123T050240Z.jsonl
.\.venv\Scripts\dbt.exe build --profiles-dir . --project-dir . --vars "expanded_snapshot_id: 59b08d82774e6b72556c4a82131ce22d333d4683f818ae69b28dc2a0d0be2f1f"
.\.venv\Scripts\python.exe -m pytest -q
```

The expanded selection yields **one source snapshot, 309 selected raw and
modeled observations, 309 present/0 missing coverage cells** through fiscal
Q3 2026 for this frozen input. It does not alter the original audit manifest,
whose initial selected count is 90. `main.scope_loads` records the current
309-row selection. Selection starts are measure-specific; 309 is not a
permanent target for future data. Replaying the same raw input is idempotent.
The 0 missing applies **within each measure's selected analysis range**, not to
all eight measures over the same 15 quarters: 51 cells in that hypothetical
common grid are outside the selected scope. Some excluded Q1 2023 source
rows do exist; DPA 1551 has no frozen-source rows before Q1 2026. The
[final report's 24-row
table](docs/final-report.md#expanded-measure-by-bank-coverage) lists every
measure x bank start, end, record count and gap count.
The raw and generated database files are git-ignored.
The intentionally small raw/source manifests under `data/raw/` and
`data/manifests/`, measure configuration, and audit documents are **not**
ignored; they preserve provenance. `.gitignore` excludes generated
`data/verification/`, `data/evaluation/`, dbt `target/`/`logs/`, and downloaded
raw data files. This workspace has no `.git` directory, so actual Git tracking
status cannot be checked here.

Run a quick analysis query:

```powershell
.\.venv\Scripts\python.exe -c "import duckdb; c=duckdb.connect('data/bcar.duckdb', read_only=True); print(c.execute('SELECT o.institution_id, o.fiscal_year, o.fiscal_quarter, o.dpa, o.numeric_value, m.unit_symbol FROM analytics.fct_bank_capital_observations o JOIN analytics.dim_measures m USING (dpa) ORDER BY o.fiscal_year, o.fiscal_quarter, o.institution_id, o.dpa LIMIT 12').fetchall()); c.close()"
```

## Online Acquisition

The normal acquisition command prefers the verified BCAR API, checks page
counts, identity and coverage, and automatically falls back to the official
CSV if API retrieval fails or is inconsistent. **No online update was claimed
for this expansion.** These commands are for a later live update:

```powershell
.\.venv\Scripts\python.exe scripts/ingest_bcar.py --scope expanded fetch
.\.venv\Scripts\python.exe scripts/ingest_bcar.py --scope expanded fetch --api-only
.\.venv\Scripts\python.exe scripts/ingest_bcar.py --scope expanded fetch --csv-only
```

Offline CSV replay is also supported:

```powershell
.\.venv\Scripts\python.exe scripts/ingest_bcar.py --scope expanded replay data/raw/banks_quarterly_ba_2026-11-23.csv
```

Each acquisition saves a UTC-stamped, checksummed raw file and manifest.
Source versions are content-hash based, independent of API row order; identical
content does not make a second snapshot. The natural key is snapshot x source
bank `Id` x fiscal year x fiscal quarter x DPA. A changed source retains old
facts and writes added/removed/changed comparisons. `--manifest-dir PATH`
can isolate manifests during reproduction. Missing/invalid source values stay
NULL, never zero. See [data model](docs/data-model.md).

To inspect a manually downloaded official CSV without fetching, place it
under `data/inbox/` and use `scripts/profile_bcar.py --input
data/inbox/banks_quarterly_ba.csv`. A matching source manifest is needed for
versioned ingestion replay.

## Evaluation and Prior Scope

Reconcile **every** selected source/model/API value, then reproduce the
pinned input twice in separate DuckDB builds. Pick a fresh output directory
for each rebuild because the evaluator refuses to overwrite evidence:

```powershell
.\.venv\Scripts\python.exe scripts/evaluate_platform.py reconcile --scope expanded --output-dir data/evaluation/expanded-primary
$run = Get-Date -Format 'yyyyMMdd-HHmmss'
.\.venv\Scripts\python.exe scripts/evaluate_platform.py rebuild --scope expanded --input data/raw/bcar_api_selected_20261123T050240Z.jsonl --output-dir "data/evaluation/expanded-$run"
```

For the **previous two-ratio evaluation**, isolate both ingestion and dbt
selection. This checks the old 90-row result and its old hash without
mislabeling it as today's expanded count:

```powershell
$run = Get-Date -Format 'yyyyMMdd-HHmmss'
.\.venv\Scripts\python.exe scripts/evaluate_platform.py rebuild --scope original --input data/raw/bcar_api_selected_20261123T050240Z.jsonl --output-dir "data/evaluation/original-$run"
```

The [evaluation](docs/evaluation.md) records the actual 309-row/93-test
expanded rebuild and the preserved 90-row prior result. Generated evaluation
artifacts are ignored. `dbt test --profiles-dir . --project-dir .` reruns
quality gates; the optional `expanded_snapshot_id` variable adds the
frozen-input-specific 309-row assertion. A normal future build omits it.

## API and Dashboard

The service opens modeled DuckDB tables read-only; viewing the dashboard
does **not** fetch OSFI data:

```powershell
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Dashboard: `http://127.0.0.1:8000/`. OpenAPI: `http://127.0.0.1:8000/docs`.
Example:

```powershell
Invoke-RestMethod 'http://127.0.0.1:8000/api/observations?institution_id=27997&dpa=1009&start_period=2023-Q2&end_period=2023-Q4'
```

The dashboard separates ratios (`%`) from amounts, whose source values are
CAD thousands but chart axis is CAD billions. It offers bank and fiscal-range
filters, exact source labels/notes, coverage gaps, and CSV export with source
lineage. The quality summary uses a readable analysis name and shows the
snapshot retrieval time, not an internal scope code. Browser Print/Save as PDF
uses landscape A4: the chart scales to the page and the complete displayed
observation table flows across pages. A separate 24-row coverage table on the
page and in the PDF shows the selected analysis and observed range for every measure
and bank, independent of the active filters. The interactive screen keeps its scrolling
layout. The [API guide](docs/api.md) documents filters and JSON conventions.
For optional browser verification, install `requirements-browser.txt`, keep
the server running, and run
`.\.venv\Scripts\python.exe scripts/check_dashboard_browser.py`. That check
also writes full-range ratio and CAD print PDFs to ignored
`data/verification/` and verifies that screen CSV export still works.
See the [demo guide](docs/demo-guide.md) and [final report](docs/final-report.md).
