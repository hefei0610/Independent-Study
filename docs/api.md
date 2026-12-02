# Read-only API and dashboard

After offline replay and `dbt build`, run `python -m uvicorn app.main:app
--host 127.0.0.1 --port 8000` from the repository root. The dashboard is at
`http://127.0.0.1:8000/`, interactive OpenAPI at `/docs`, and JSON under
`/api`. Opening the dashboard never requests OSFI data. FastAPI connects to
the existing modeled DuckDB file **read-only**; `BCAR_DUCKDB_PATH` can select
another built file.

| Endpoint | Result |
|---|---|
| `GET /api/health` | Readiness, current source snapshot, selected scope and row count. |
| `GET /api/institutions` | Three audited institution IDs and names. |
| `GET /api/measures` | Eight exact DPA/source labels, display names, units, families, start periods and comparability notes. |
| `GET /api/periods` | Ordered fiscal period labels; no inferred dates. |
| `GET /api/observations` | Filtered and paginated current-snapshot facts. |
| `GET /api/coverage` | Expected/present/missing cells for the requested selection. |
| `GET /api/coverage/matrix` | Full current-snapshot measure x bank ranges and counts; not filtered by the dashboard selection. |
| `GET /api/quality` | Global current-snapshot coverage, invalid-value and version summary. |
| `GET /api/versions` | Retained source snapshots and change comparisons. |

`/api/observations` and `/api/coverage` accept repeated `institution_id`
parameters (`27997`, `27999`, `28002`), one `dpa` from `1000`, `1008`, `1009`,
`1189`, `1551`, `1606`, `1639`, `1202`, and inclusive `start_period` and
`end_period` in `YYYY-Qn` format. Observations also accept `limit` 1-500
(default 100) and nonnegative `offset`. Queries use bound parameters and
return records ordered by fiscal period, institution ID, then DPA. `total` is
the filtered count before pagination. Invalid IDs, DPAs or period ranges
return HTTP 422. A valid empty selection returns HTTP 200 with `total: 0` and
`observations: []`. A missing database/model returns HTTP 503 with build
instructions.

`/api/coverage/matrix` derives one row per selected DPA and institution from
`analytics.fct_bank_measure_coverage`, joined to the verified measure, bank,
and fiscal-period dimensions. Each row returns `selected_start_period`,
`selected_end_period`, `observed_start_period`, `observed_end_period`,
`record_count`, `numeric_count`, `expected_cells`, and `missing_cells`, plus
the DPA, names and unit. `record_count` includes an invalid source value if
one exists; `numeric_count` does not. A missing or invalid selected cell
contributes to `missing_cells`. Periods before a measure's selected analysis
start are **not** expected and therefore not missing in this analysis, even
if the frozen source has records there. The endpoint also returns the
selected snapshot and total expected/numeric/missing cells. It makes no live
OSFI request.

Example of one audited source record:

```text
GET /api/observations?institution_id=27997&dpa=1000&start_period=2023-Q1&end_period=2023-Q1
```

It returns RBC (`27997`), fiscal `2023` / `Q1 - 2023`, DPA `1000`, exact
source label `Common Equity Tier 1 (CET1) capital ratio (%)`, `raw_value:
"12.71"`, `value: "12.710000"`, `unit: "%"`, `unit_family: "ratio"`, and
API record ID `694874`. `value` is a **decimal string**, not a JSON float;
missing/invalid values are NULL with their original string and status retained.
Each record also has the official BCAR resource URL, acquisition method,
snapshot ID and retrieval time. The source snapshot ID of this frozen input
is `59b08d82774e6b72556c4a82131ce22d333d4683f818ae69b28dc2a0d0be2f1f`.
The initial snapshot manifest says 90 selected rows because it predates the
expansion; `/api/health` and `/api/versions` show the current 309-row scope
separately rather than rewriting that provenance.

The dashboard has separate **Ratio** and **Amount** views. Ratio values use
source `%` points. Amount source values, table cells, API output and CSV use
**CAD thousands**; only the chart axis displays CAD billions, by dividing
the source number by 1,000,000. Each view shows exact source label, DPA,
unit, comparability note, source URL, snapshot and retrieval time. It compares
one to three banks over selected **fiscal** periods and exports exactly the
displayed observations, including fiscal and source-identification fields.
`1008` is explicitly before-floor Tier 1 and `1009` explicitly before-floor
Total; neither is an unqualified or after-floor ratio. The separate LR
leverage-return dataset is not queried.

For this frozen expanded scope, `/api/quality` shows **309 present, 0 missing**
within the eight measure-specific selected windows through Q3 2026, **not** over a
universal 15-quarter window for every measure. The matrix has 24 rows: each
bank has 15 quarters for DPAs `1000/1008`, 14 for
`1009/1189/1202/1606/1639`, and three for `1551`. That is
`2 x 3 x 15 + 5 x 3 x 14 + 1 x 3 x 3 = 309`; the other 51 cells in a
hypothetical 360-cell common grid are outside the selected scope, not gaps.
For the earlier two-ratio scope, the result was **90 present,
0 missing**. Coverage is measure-specific and stops at the latest observed
quarter, not a prediction about unreleased quarters. To inspect a future
snapshot with invalid selected values, run `dbt run` then `dbt test`: the
materialized NULL/gap remains visible even though the test fails. With one
real snapshot there are no real revision records.
