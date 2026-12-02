# Local demonstration guide

Use Python 3.11 and PowerShell from the repository root. Install once:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
```

The frozen official API response and its adjacent manifest are already under
`data/raw/`. This demo makes **no OSFI network request**.

1. Replay the existing source into the expanded selection and build the models:

```powershell
.\.venv\Scripts\python.exe scripts/ingest_bcar.py --scope expanded replay data/raw/bcar_api_selected_20261123T050240Z.jsonl
.\.venv\Scripts\dbt.exe build --profiles-dir . --project-dir . --vars "expanded_snapshot_id: 59b08d82774e6b72556c4a82131ce22d333d4683f818ae69b28dc2a0d0be2f1f"
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe scripts/evaluate_platform.py reconcile --scope expanded --output-dir data/evaluation/demo-expanded
```

Choose a new evaluation output directory if `demo-expanded` already exists.
The frozen expanded result is 309 numeric observations, **309 present/0
missing**, not the earlier two-ratio result of 90. The manifest still records
its initial 90-row selection because the source version itself did not
change. The reconciliation checks all 309 source/model/API values. To create
two independent builds from the same pinned input:

```powershell
$run = Get-Date -Format 'yyyyMMdd-HHmmss'
.\.venv\Scripts\python.exe scripts/evaluate_platform.py rebuild --scope expanded --input data/raw/bcar_api_selected_20261123T050240Z.jsonl --output-dir "data/evaluation/demo-expanded-$run"
```

2. Start the read-only service in a second terminal:

```powershell
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Open `http://127.0.0.1:8000/`. In **Ratios**, compare CET1, before-floor
Tier 1, before-floor Total and risk-based TLAC for one to three banks. In
**Capital & RWA**, compare the amount series separately. Select Net CET1
capital to see its honest Q1-Q3 2026 window. The amount chart uses CAD
billions for readability, but the source/table/API/CSV use CAD thousands.
Use fiscal-period filters and Export CSV to inspect the displayed rows and
their source identification. The source panel shows exact OSFI label, DPA,
unit, comparability note, resource URL, snapshot ID and retrieval time. The
horizontal axis is fiscal quarter, **not a calendar reporting date**.

3. Query the API and inspect quality:

```powershell
Invoke-RestMethod 'http://127.0.0.1:8000/api/observations?institution_id=27997&dpa=1009&start_period=2023-Q2&end_period=2023-Q2'
Invoke-RestMethod 'http://127.0.0.1:8000/api/quality'
```

The first is a **before-floor Total ratio** record, not the old unqualified
Total ratio. Interactive OpenAPI is at `http://127.0.0.1:8000/docs`. For an
optional real-browser smoke check using locally installed Microsoft Edge:

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-browser.txt
.\.venv\Scripts\python.exe scripts/check_dashboard_browser.py
```

It checks ratio and amount views, chart, filters, table, source panel and
four-row CSV export, writing ignored screenshots/CSV under
`data/verification/`. The [evaluation](evaluation.md) separates this
expanded result from the prior 90-row evidence; the [measure audit](metrics-expansion.md)
lists exclusions and unresolved definition questions. Neither this local
demo nor synthetic revision tests are evidence of a new live OSFI release.
