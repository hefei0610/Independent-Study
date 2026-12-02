# BCAR major-capital measure expansion

This is an **offline audit of the frozen 2026-11-23 BCAR API response**, not a
new OSFI release. Input: `data/raw/bcar_api_selected_20261123T050240Z.jsonl`,
34,791 records for Royal Bank of Canada (`27997`), The Toronto-Dominion Bank
(`27999`), and National Bank of Canada (`28002`); byte SHA-256
`abe28770eef629e0f404cebd1e3a7a3ddc53196b1047255671000a4d7b565112`.
Its retained source snapshot ID is
`59b08d82774e6b72556c4a82131ce22d333d4683f818ae69b28dc2a0d0be2f1f`.
The original [field audit](scope.md) established that `Id` identifies a bank;
`_id` is the API datastore record key. The [official Banks data
dictionary][dictionary] and [BCAR reporting instructions][instructions]
provide field and return context. `scripts/profile_metrics_expansion.py`
enumerates DPA labels, fiscal coverage, blanks, invalid values, and duplicates
directly from these frozen rows; no invented reporting dates are used.
The dictionary describes `Id` as a stable identifier for an institution **or
aggregate**, `Data Point Address` as a return line-item code, and `Measure
Value` as a nullable numeric string. Its generic `Calendar Month` attribute
is **not present** in these frozen BCAR rows; only fiscal year and quarter
are used here.

## Selection decision

The selected eight DPAs below are **eight separate source series**, not a
constructed continuous Tier 1 or Total ratio across DPA changes. The selected
window for the two previously audited ratios begins Q1 2023. Five new
longer-running measures begin Q2 2023 because [OSFI's BCAR change log][change]
records a comprehensive return revision at Q2 2023; the new CET1 capital
amount starts only when DPA 1551 first appears, Q1 2026. This is a
conservative analysis boundary, not proof that every formula remained
unchanged after the revision. All selected rows have one exact label per DPA,
numeric values, and no duplicate natural keys in the frozen input.

| Family | DPA | Exact source label | Source unit | Frozen source coverage per bank | Selected window per bank | Decision |
|---|---|---|---|---|---|---|
| CET1 ratio | 1000 | Common Equity Tier 1 (CET1) capital ratio (%) | % | 49 quarters, Q3 2014-Q3 2026 | 15, Q1 2023-Q3 2026 | Retain original audited ratio; note Q2 2023 return revision. |
| Tier 1 ratio | 1008 | BA, Ratio Calculations, Tier 1 capital ratio (%) - before floor | % | 49 quarters, Q3 2014-Q3 2026 | 15, Q1 2023-Q3 2026 | Retain **before-floor** ratio, never call it unqualified Tier 1. |
| Total ratio | 1009 | Ratio Calculations - Total Ratio (%) - before floor | % | 49 quarters, Q3 2014-Q3 2026 | 14, Q2 2023-Q3 2026 | Add only as **before-floor Total ratio**; no splice to old DPA 1002. |
| Risk-based TLAC | 1189 | BA, Ratio Calculations - TLAC ratio (%) | % | 31 quarters, Q1 2019-Q3 2026 | 14, Q2 2023-Q3 2026 | Add BCAR risk-based TLAC, not LR leverage TLAC. |
| Net CET1 capital | 1551 | Net common equity tier 1 capital (after all deductions) | CAD thousands | 3 quarters, Q1-Q3 2026 | 3, Q1-Q3 2026 | Add with explicit short history; no inferred earlier amount. |
| Adjusted net Tier 1 capital | 1606 | Adjusted Net Tier 1 Capital | CAD thousands | 75 quarters, Q1 2008-Q3 2026 | 14, Q2 2023-Q3 2026 | Add capital **amount**, not a ratio. |
| Total regulatory capital | 1639 | Total Capital | CAD thousands | 75 quarters, Q1 2008-Q3 2026 | 14, Q2 2023-Q3 2026 | Add capital amount, not an after-floor ratio. |
| Adjusted RWA | 1202 | BA, Ratio Calculations, Adjusted risk-weighted assets | CAD thousands | 31 quarters, Q1 2019-Q3 2026 | 14, Q2 2023-Q3 2026 | Add adjusted RWA; do not relabel as before-floor RWA. |

The `%` unit is explicit in ratio labels. BCAR source rows have no separate
unit field; the [2026 BCAR instructions][instructions] state that dollar
amounts are reported in **thousands of Canadian dollars**. We use that unit
for capital and RWA source values and preserve their raw numbers. Earlier
year-specific instructions have not been independently checked for an
identical unit convention, so cross-year unit semantics remain a documentary
caveat. The dashboard's amount chart divides CAD thousands by 1,000,000 to
show CAD billions; the table, API, CSV and DuckDB retain CAD thousands.

The [BCAR instructions][instructions] place risk-based capital and TLAC
calculations in Schedule 10.010 and distinguish capital-floor calculations;
they place capital elements in Schedule 20.010. The [OSFI TLAC guideline][tlac]
distinguishes risk-based and leverage-based TLAC. The three selected banks are
on [OSFI's D-SIB list][dsib], so the BCAR risk-based TLAC ratio is in scope.
Stable labels alone do **not** prove unchanged definitions or denominator
treatment at every historical regulatory transition. No after-floor Tier 1 or
Total ratio has been selected. In particular, DPA 1009 is **not established
as equivalent** to historical unqualified Total ratio DPA 1002.

## Selected coverage matrix

`Y` means one numeric, unique source observation. `-` means outside that
DPA's **selected** window, not a missing released observation. Fiscal Q4
2026 is beyond the latest observed quarter and is not counted. Abbreviations:
RBC=`27997`, TD=`27999`, NB=`28002`.

| DPA | Bank | 23Q1 | 23Q2 | 23Q3 | 23Q4 | 24Q1 | 24Q2 | 24Q3 | 24Q4 | 25Q1 | 25Q2 | 25Q3 | 25Q4 | 26Q1 | 26Q2 | 26Q3 | Cells |
|---|---|:---:|:---:|:---:|:---:|:---:|:---:|:---:|:---:|:---:|:---:|:---:|:---:|:---:|:---:|---:|
| 1000 | RBC | Y | Y | Y | Y | Y | Y | Y | Y | Y | Y | Y | Y | Y | Y | Y | 15 |
| 1000 | TD | Y | Y | Y | Y | Y | Y | Y | Y | Y | Y | Y | Y | Y | Y | Y | 15 |
| 1000 | NB | Y | Y | Y | Y | Y | Y | Y | Y | Y | Y | Y | Y | Y | Y | Y | 15 |
| 1008 | RBC | Y | Y | Y | Y | Y | Y | Y | Y | Y | Y | Y | Y | Y | Y | Y | 15 |
| 1008 | TD | Y | Y | Y | Y | Y | Y | Y | Y | Y | Y | Y | Y | Y | Y | Y | 15 |
| 1008 | NB | Y | Y | Y | Y | Y | Y | Y | Y | Y | Y | Y | Y | Y | Y | Y | 15 |
| 1009 | RBC | - | Y | Y | Y | Y | Y | Y | Y | Y | Y | Y | Y | Y | Y | Y | 14 |
| 1009 | TD | - | Y | Y | Y | Y | Y | Y | Y | Y | Y | Y | Y | Y | Y | Y | 14 |
| 1009 | NB | - | Y | Y | Y | Y | Y | Y | Y | Y | Y | Y | Y | Y | Y | Y | 14 |
| 1189 | RBC | - | Y | Y | Y | Y | Y | Y | Y | Y | Y | Y | Y | Y | Y | Y | 14 |
| 1189 | TD | - | Y | Y | Y | Y | Y | Y | Y | Y | Y | Y | Y | Y | Y | Y | 14 |
| 1189 | NB | - | Y | Y | Y | Y | Y | Y | Y | Y | Y | Y | Y | Y | Y | Y | 14 |
| 1551 | RBC | - | - | - | - | - | - | - | - | - | - | - | - | Y | Y | Y | 3 |
| 1551 | TD | - | - | - | - | - | - | - | - | - | - | - | - | Y | Y | Y | 3 |
| 1551 | NB | - | - | - | - | - | - | - | - | - | - | - | - | Y | Y | Y | 3 |
| 1606 | RBC | - | Y | Y | Y | Y | Y | Y | Y | Y | Y | Y | Y | Y | Y | Y | 14 |
| 1606 | TD | - | Y | Y | Y | Y | Y | Y | Y | Y | Y | Y | Y | Y | Y | Y | 14 |
| 1606 | NB | - | Y | Y | Y | Y | Y | Y | Y | Y | Y | Y | Y | Y | Y | Y | 14 |
| 1639 | RBC | - | Y | Y | Y | Y | Y | Y | Y | Y | Y | Y | Y | Y | Y | Y | 14 |
| 1639 | TD | - | Y | Y | Y | Y | Y | Y | Y | Y | Y | Y | Y | Y | Y | Y | 14 |
| 1639 | NB | - | Y | Y | Y | Y | Y | Y | Y | Y | Y | Y | Y | Y | Y | Y | 14 |
| 1202 | RBC | - | Y | Y | Y | Y | Y | Y | Y | Y | Y | Y | Y | Y | Y | Y | 14 |
| 1202 | TD | - | Y | Y | Y | Y | Y | Y | Y | Y | Y | Y | Y | Y | Y | Y | 14 |
| 1202 | NB | - | Y | Y | Y | Y | Y | Y | Y | Y | Y | Y | Y | Y | Y | Y | 14 |

Thus 2 x 3 x 15 + 5 x 3 x 14 + 1 x 3 x 3 = **309 present,
0 missing** for this frozen selected scope. This is not a future update quota.
The 0 missing is measured **only within each selected DPA's analysis fiscal
window**. A hypothetical common 15-quarter window for all eight DPAs and
three banks has 360 cells, but 51 pre-start cells are out of selected scope,
not gaps in that scope. The five Q2-start DPAs have Q1 2023 records in the
frozen source that were deliberately excluded across the BCAR revision;
DPA 1551 first appears in the frozen source in Q1 2026. The
[final report](final-report.md#expanded-measure-by-bank-coverage)
lists start, end, records and expected count for every bank-by-measure pair.

## Attributable examples and exclusions

Examples read directly from the frozen API JSONL; all use source snapshot ID
above and the [official BCAR API resource][api-resource]:

| Source `Id` | Source `Fiscal Year/Annee fiscale` | Source `Fiscal Quarter` | DPA | Exact source label | Raw value |
|---|---|---|---|---|---:|
| 27997 | 2023 | Q2 - 2023 | 1009 | Ratio Calculations - Total Ratio (%) - before floor | 16.77 |
| 27999 | 2026 | Q3 - 2026 | 1189 | BA, Ratio Calculations - TLAC ratio (%) | 31.10 |
| 28002 | 2026 | Q3 - 2026 | 1551 | Net common equity tier 1 capital (after all deductions) | 26859371.00 |
| 27997 | 2026 | Q3 - 2026 | 1202 | BA, Ratio Calculations, Adjusted risk-weighted assets | 777987313.00 |

| Excluded DPA | Actual label and coverage per bank | Reason |
|---|---|---|
| 1001 | `BA, Ratio Calculations, Tier 1 capital ratio (%)` Q1 2013-Q4 2017; `Ratio Calculations - Tier 1 Ratio (%)` Q1 2008-Q4 2012 | No 2023+ observations; not joined to before-floor 1008. |
| 1002 | `BA, Ratio Calculations, Total capital ratio (%)` Q1 2013-Q4 2017; `Ratio Calculations - Total Ratio (%)` Q1 2008-Q4 2012 | No 2023+ observations; equivalence to before-floor 1009 unverified. |
| 1003 | `Ratio Calculations - Adjusted net tier 1 capital`, Q1 2008-Q4 2025 | Ends before Q1 2026; avoid a silent DPA splice with 1606. |
| 1004 | `Ratio Calculations - Total capital`, Q1 2008-Q4 2025 | Ends before Q1 2026; avoid a silent DPA splice with 1639. |
| 1472 | `BA, Summary of Risk-weighted Assets, Total Risk-Weighted Assets` Q1 2019-Q4 2025; earlier labels differ | Ends before 2026; historic labels change, so not joined to 1202. |
| 1200 | `BA, Ratio Calculations, Risk-weighted assets (before floor)`, Q1 2019-Q3 2026 | Distinct before-floor denominator, not the chosen adjusted RWA; retain as a separately auditable candidate. |
| 1007 | `Ratio Calculations - Adjusted risk-weighted assets`, Q1 2008-Q2 2014 | No 2023+ observations; not joined to 1202. |

The separate OSFI LR leverage-return dataset could later supply leverage-based
metrics, but it is **not** part of this single-source expansion. Actual
calendar quarter-end dates remain unresolved; all period labels stay fiscal.

[dictionary]: https://open.canada.ca/data/dataset/91ed76b4-a1a2-4f87-9c4c-59cd64f7a9de/resource/52af898b-9901-4239-b130-3aa25e5b3f14/download/data-dictionary-banks.xlsx
[instructions]: https://www.osfi-bsif.gc.ca/en/data-forms/reporting-returns/filing-financial-returns/financial-reporting-instructions/2026-basel-capital-adequacy-reporting-bcar
[change]: https://www.osfi-bsif.gc.ca/en/data-forms/reporting-returns/filing-financial-returns/financial-reporting-instructions/basel-capital-adequacy-reporting-change-control-log
[tlac]: https://www.osfi-bsif.gc.ca/en/guidance/guidance-library/total-loss-absorbing-capacity-tlac-guideline-2018
[dsib]: https://www.osfi-bsif.gc.ca/en/supervision/financial-institutions/banks/systemically-important-banks
[api-resource]: https://open.canada.ca/data/dataset/91ed76b4-a1a2-4f87-9c4c-59cd64f7a9de/resource/fe7617f7-a676-4966-aae3-c4cfbab4b935
