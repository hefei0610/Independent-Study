# BCAR analytical data model

Ingestion writes `main` tables and dbt builds `analytics` models in the same
persistent DuckDB file (`data/bcar.duckdb` by default, overridable with
`BCAR_DUCKDB_PATH`). [scope.md](scope.md) records the original source audit;
[metrics-expansion.md](metrics-expansion.md) records the current eight-measure
decision and exact DPAs. The original 90-cell, two-ratio result is a preserved
prior scope, not the current expanded count.

## Tables and grain

| Table/model | Grain | Role |
|---|---|---|
| `main.source_snapshots` / `stg_source_snapshots` | Source content hash | Official URL, acquisition method, retrieval time, raw checksum/path and original manifest. |
| `main.scope_loads` / `stg_scope_loads` | Snapshot x scope ID | Records each selection configuration and its row count. A selection expansion does not invent a source version. |
| `main.raw_observations` / `stg_bank_capital_observations` | Snapshot x institution ID x fiscal year x fiscal quarter x DPA | Exact label and raw string, `DECIMAL(20,6)` numeric parse, status, API record ID, original JSON, source URL/method and snapshot ID. All loaded source versions remain available. |
| `main.snapshot_diffs` / `stg_snapshot_diffs` | Old x new source snapshot | Ingestion-produced added/removed/changed comparison. |
| `int_current_snapshot` | One snapshot | Most recently retrieved source version. |
| `dim_institutions` | Institution ID | Three audited bank IDs and names, independent of observations. |
| `dim_measures` | DPA | Eight definitions from `config/metrics.json`: exact label, display name, unit, unit family, start period and comparability note. |
| `dim_fiscal_periods` | Fiscal year x fiscal quarter | Ordered fiscal spine from Q1 2023 through the latest **observed** quarter; no calendar dates. |
| `fct_bank_capital_observations` | Institution ID x fiscal year x fiscal quarter x DPA, within one current snapshot | Main analysis table with source lineage and `numeric_value` for ratios or amounts. `ratio_percent` is non-null only for ratio measures; join `dim_measures` for the unit. |
| `fct_bank_capital_all_versions` | Snapshot x institution ID x fiscal year x fiscal quarter x DPA | Older selected source versions remain queryable, never mixed into the current fact. |
| `fct_bank_measure_coverage` | Current snapshot x institution ID x DPA x fiscal year x fiscal quarter | Expected grid with `present_numeric`, `missing_observation`, or `missing_or_invalid_value`. |
| `fct_source_version_changes` | Old x new snapshot | Comparison counts and retrieval times. |
| `fct_source_observation_revisions` | Version pair x change type x natural observation key | Added/removed/changed row details. Empty with only one real source version. |

Join observations to institutions on `institution_id`, to measures on `dpa`,
to fiscal periods on `(fiscal_year, fiscal_quarter)`, and to source metadata on
`snapshot_id`. Source `Id` is the **bank** identifier; API `_id` is the
datastore record key. `source_record_json` carries the entire original row.
`value_status` distinguishes `numeric`, `missing`, and `invalid`; the latter
two yield NULL `numeric_value`, never zero. A source percent `12.71` remains
`12.710000` in DuckDB, not a fraction. Amount values remain in **CAD
thousands**, per the 2026 BCAR instructions; the dashboard converts only its
amount chart axis to CAD billions. Earlier-year unit instructions need a
separate historical document check (see expansion audit).

## Source selection and quality

`int_current_snapshot` orders by parsed `retrieved_at_utc` descending, then
`loaded_utc`, then `snapshot_id`. Replaying an old retrieval later does not
make it current. Every current fact comes from that **one** source snapshot;
older facts and ingestion diffs remain in audit tables. Replaying the frozen
34,791-row input with `--scope expanded` adds newly selected observations to
the same source snapshot ID without changing its original manifest or its
initial `selected_observation_count=90`. `scope_loads` records the expanded
selection as 309. A truly changed source content hash would create a separate
version and comparison.

Coverage begins at each measure's verified selected start: Q1 2023 for DPAs
1000/1008, Q2 2023 for 1009/1189/1606/1639/1202, and Q1 2026 for 1551.
The end is the latest observed source quarter, so a later quarter missing for
**every** bank cannot be detected without a separate release marker. There is
no permanent 90- or 309-row expectation. Opt-in frozen-input dbt assertions
use `audit_snapshot_id` for the original 90 cells and `expanded_snapshot_id`
for the expanded 309 cells. Other tests enforce keys, permitted bank/DPA
mappings, relationships, numeric parsing, source-value equality, and full
measure-specific current coverage.

For the frozen snapshot ID
`59b08d82774e6b72556c4a82131ce22d333d4683f818ae69b28dc2a0d0be2f1f`,
the expanded current table has **309 unique numeric rows** and the coverage
grid has **309 present, 0 missing within measure-specific selected windows**.
The 51 pre-start cells in a hypothetical 360-cell common-window grid are
out of selected scope, not missing; some earlier source rows exist but were
excluded for comparability. The read-only `/api/coverage/matrix` groups the
coverage grid by DPA and bank to expose each selected and observed fiscal
range, source record count and gap count. Source/model/API reconciliation matched
all 309. An isolated original-scope rebuild still yields 90 rows and the
prior result hash. No calendar quarter-end is inferred. DPA `1008` remains
"Before-floor Tier 1 ratio"; DPA `1009` is only "Before-floor Total ratio",
never spliced to historical unqualified Total ratio DPA `1002`.
