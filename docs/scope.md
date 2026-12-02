# Original BCAR discovery and two-measure audit

**Historical scope (2026-11-23):** This page preserves the original
two-measure audit of DPAs `1000` and `1008`: 90 selected observations for
three banks across fiscal Q1 2023-Q3 2026. References below to the "final"
scope mean the decision **at that audit stage**, not the platform's current
scope. The later [measure expansion](metrics-expansion.md) uses the **same
34,791-row frozen source snapshot** but selects eight distinct measures and
309 observations. In particular, DPA `1009` was excluded here because its
equivalence to older DPA `1002` was unresolved; the expanded scope includes
`1009` only as a separate **before-floor Total ratio** from fiscal Q2 2023,
without asserting that equivalence or changing this original evidence.

Audit performed 2026-11-23 UTC. This is a data-discovery result, not a regulatory
interpretation or a calendar-date conversion. All observations below come from the
official [Banks dataset](https://open.canada.ca/data/en/dataset/91ed76b4-a1a2-4f87-9c4c-59cd64f7a9de),
its [BCAR CSV](https://open.canada.ca/data/dataset/91ed76b4-a1a2-4f87-9c4c-59cd64f7a9de/resource/fe7617f7-a676-4966-aae3-c4cfbab4b935/download/banks_quarterly_ba.csv),
[data dictionary](https://open.canada.ca/data/dataset/91ed76b4-a1a2-4f87-9c4c-59cd64f7a9de/resource/52af898b-9901-4239-b130-3aa25e5b3f14/download/data-dictionary-banks.xlsx),
and [Banks user manual](https://open.canada.ca/data/dataset/91ed76b4-a1a2-4f87-9c4c-59cd64f7a9de/resource/fdb8db54-44e3-4380-990a-a28e49c384d4/download/banks-user-manual.pdf).
The [API guide](https://open.canada.ca/data/dataset/91ed76b4-a1a2-4f87-9c4c-59cd64f7a9de/resource/31fb7173-63e4-477b-8e71-7005ba544a64/download/step-by-step-api-usage-guide_en.pdf)
is retained with those references under `data/reference/`.

## API test and ingestion decision

The official BCAR datastore endpoint is
`https://open.canada.ca/data/api/3/action/datastore_search?resource_id=fe7617f7-a676-4966-aae3-c4cfbab4b935`.
It returned `success: true`, a `records` array of **BCAR observations** (not merely
metadata), `total`, and `_links.next`. A first request with `limit=2` returned
`_id` 608445 and 608446; `total=304221`. `offset=2` returned 608447 and 608448;
`offset=100` returned 608545 and 608546, with the same total. The published CSV
has 304,221 rows.

Exact `filters` requests returned: `{"Total All Banks/Total Industry Groups/FIs":"Royal Bank of Canada"}`
12,214 rows; `{"Data Point Address/Adresse de point de donnee":"1000"}` 2,604 rows;
and `{"Fiscal Quarter":"Q3 - 2026"}` 1,957 rows. A combined filter
`{"Id":"27997","Data Point Address/Adresse de point de donnee":"1000","Fiscal Year/Annee fiscale":"2023"}`
with `limit=2` returned `total=4`: offset 0 had row IDs 684022 and 687266
(Q4, Q3); offset 2 had 690938 and 694874 (Q2, Q1); offset 4 returned zero.
These are actual requests made on audit day. Query parameter names use the API's
unaccented headers; the CSV headers contain accents.

The profiler fetched **all** records for the three exact `Id` filters in
1,000-row pages: 12,214 RBC, 11,512 TD, and 11,065 National Bank, or 34,791
rows. It checked stable reported totals, expected page counts, unique API `_id`
values, and matching institution IDs. A row-level multiset comparison with the
independently downloaded CSV found **zero differences** across the nine core
fields (institution ID/name/group, fiscal year/quarter, return, DPA, label,
value), treating API `null` and CSV blank as the same missing value. The API is
the selected normal ingestion method; the script automatically downloads the
official CSV if an API run fails. Pagination does not promise snapshot isolation
during an OSFI refresh, so retain the versioned raw response and recheck totals.

The API snapshot is `data/raw/bcar_api_selected_20261123T050240Z.jsonl`,
34,620,893 bytes, SHA-256
`abe28770eef629e0f404cebd1e3a7a3ddc53196b1047255671000a4d7b565112`.
Its adjacent manifest records the endpoint, resource, UTC retrieval stamp,
filters, row counts, and checksum. The full CSV is
`data/raw/banks_quarterly_ba_2026-11-23.csv`, 150,354,097 bytes, SHA-256
`a0ebe7b2ef28f5f1254631e62e0c24bab29f13dc09895d8a89e70ba8ee452450`;
its manifest records source URL and retrieval interval. These snapshots freeze
the audit input even if the live portal changes.

## Field meanings and identity

The official dictionary's **Banks** sheet defines `Id` as the persistent
identifier of a federally regulated institution **or an aggregate total**.
The API's `_id` is only its datastore record key. The long English
`Total All Banks/Total Industry Groups/FIs` field holds the full legal institution
name or aggregate label; `Industry Group` identifies the classification.
`Fiscal Year/Année fiscale` and `Fiscal Quarter` are derived from the reporting
date of the institution's return. `Return/Relevé=BA` and `Return Title` identify
the BCAR return. `Data Point Address/Adresse de point de donnée` is a line-item
code; its label names that line item. `Measure Value/Valeur de mesure` is a
nullable numeric value **stored as a string**. There is no separate unit or
source column in this CSV/API record. The selected ratio labels contain `(%)`,
which is the direct evidence for percent units. The source is identified by the
BA return plus the portal resource URL and snapshot manifest. `FI Inactive Date`
describes institution inactivity, not the observation date.

| Institution retained | `Id` | `Industry Group` | All BCAR rows | Fiscal periods |
|---|---:|---|---:|---|
| Royal Bank of Canada | 27997 | Domestic Banks | 12,214 | Q1 2008-Q3 2026 (75) |
| The Toronto-Dominion Bank | 27999 | Domestic Banks | 11,512 | Q1 2008-Q3 2026 (75) |
| National Bank of Canada | 28002 | Domestic Banks | 11,065 | Q1 2008-Q3 2026 (75) |

These are exact name, ID, and group combinations observed in the source. Do not
match on a substring: `The Royal Bank of Scotland (Canada)` is a separate
foreign-bank-subsidiary row (`Id=28062`, 189 BCAR rows). Exclude aggregate IDs
and labels such as `Total All Banks` (13,284 rows in the CSV), `Total Domestic
Banks` (13,216), and `Total Foreign Bank Subsidiaries` (12,498), as well as
other subsidiary/group rows. Their `Id` values are not the three selected IDs.

## Ratio candidates and changes

All three retained banks have the same coverage for each DPA below. Values for
all six candidate DPAs are numeric in the observed rows, and their labels show
`(%)`. The following is observed **DPA/label coverage**, not a claim that
similarly named lines are definitionally interchangeable.

| DPA | Observed English label(s) | Each bank's fiscal coverage | Decision |
|---|---|---|---|
| 1000 | Common Equity Tier 1 (CET1) capital ratio (%) | Q3 2014-Q3 2026, 49 quarters | Retain CET1 ratio |
| 1008 | BA, Ratio Calculations, Tier 1 capital ratio (%) - before floor | Q3 2014-Q3 2026, 49 quarters | Retain as **before-floor** Tier 1 ratio |
| 1009 | Ratio Calculations - Total Ratio (%) - before floor | Q3 2014-Q3 2026, 49 quarters | Excluded from the original two-measure scope; later selected only as a distinct before-floor series |
| 1001 | Ratio Calculations - Tier 1 Ratio (%) (2008-2012); BA, Ratio Calculations, Tier 1 capital ratio (%) (2013-2017) | Q1 2008-Q4 2017, 40 quarters | Exclude from 2023+ scope |
| 1002 | Ratio Calculations - Total Ratio (%) (2008-2012); BA, Ratio Calculations, Total capital ratio (%) (2013-2017) | Q1 2008-Q4 2017, 40 quarters | Exclude from 2023+ scope |
| 1022 | Transitional Ratio Calculations - Transitional common equity tier 1 ratio (%) | Q1 2013-Q4 2017, 20 quarters | Exclude transitional line |

The older 1001/1002 lines overlap 1008/1009 in Q3 2014-Q4 2017. Thus 1008/1009
are not simply a code rename after 2017. The source's “before floor” qualifier
is material. The observed labels of 1000, 1008, and 1009 are stable over their
49-quarter source coverage, but that alone does not prove an unchanged regulatory
formula. The dictionary describes DPAs generically; the Banks manual explains
dataset access and does not reconcile 1002 to 1009. A regulatory return form or
instructions would be needed before calling 1009 the **total capital ratio** or
splicing older and newer series. At this initial audit stage we selected two
measures, not three; the later expansion still does not splice `1009` to `1002`.

## Bank x measure x period coverage

Cells show the actual fiscal quarters with exactly one numeric observation.
`1009` is displayed for audit completeness but excluded from the original
two-measure scope; see the later expansion for its standalone use.
The common analysis window is **fiscal Q1 2023 through Q3 2026** (15 quarters).

| Bank ID | DPA | 2023 | 2024 | 2025 | 2026 | Total |
|---:|---:|---|---|---|---|---:|
| 27997 | 1000 | Q1 Q2 Q3 Q4 | Q1 Q2 Q3 Q4 | Q1 Q2 Q3 Q4 | Q1 Q2 Q3 | 15 |
| 27997 | 1008 | Q1 Q2 Q3 Q4 | Q1 Q2 Q3 Q4 | Q1 Q2 Q3 Q4 | Q1 Q2 Q3 | 15 |
| 27997 | 1009 (candidate) | Q1 Q2 Q3 Q4 | Q1 Q2 Q3 Q4 | Q1 Q2 Q3 Q4 | Q1 Q2 Q3 | 15 |
| 27999 | 1000 | Q1 Q2 Q3 Q4 | Q1 Q2 Q3 Q4 | Q1 Q2 Q3 Q4 | Q1 Q2 Q3 | 15 |
| 27999 | 1008 | Q1 Q2 Q3 Q4 | Q1 Q2 Q3 Q4 | Q1 Q2 Q3 Q4 | Q1 Q2 Q3 | 15 |
| 27999 | 1009 (candidate) | Q1 Q2 Q3 Q4 | Q1 Q2 Q3 Q4 | Q1 Q2 Q3 Q4 | Q1 Q2 Q3 | 15 |
| 28002 | 1000 | Q1 Q2 Q3 Q4 | Q1 Q2 Q3 Q4 | Q1 Q2 Q3 Q4 | Q1 Q2 Q3 | 15 |
| 28002 | 1008 | Q1 Q2 Q3 Q4 | Q1 Q2 Q3 Q4 | Q1 Q2 Q3 Q4 | Q1 Q2 Q3 | 15 |
| 28002 | 1009 (candidate) | Q1 Q2 Q3 Q4 | Q1 Q2 Q3 Q4 | Q1 Q2 Q3 Q4 | Q1 Q2 Q3 | 15 |

For the original two-measure scope there are 90/90 expected cells, no gaps,
duplicates, blanks, nonnumeric values, or unexpected label units. Across **all**
34,791 selected-bank BCAR rows, there are 34,615 numeric values and 176 blanks
(API `null`, CSV empty); no nonnumeric nonblank values and no duplicate
`Id`/fiscal-year/fiscal-quarter/DPA keys. Those blanks are on other DPAs and
do not affect the original audited ratios. The selected ratio unit is only supplied by the
label, not a separately validated unit field.

## Attributable source records

Examples below are exact observations from the API snapshot and matching CSV;
`_id` is the API record identifier, while `Id` identifies the bank. Each is BA,
`Domestic Banks`, fiscal `Q1 - 2023`; values are strings shown as published.

| API `_id` | `Id` / institution | DPA / label | Value |
|---:|---|---|---:|
| 694874 | 27997 Royal Bank of Canada | 1000 Common Equity Tier 1 (CET1) capital ratio (%) | 12.71 |
| 694877 | 27997 Royal Bank of Canada | 1008 BA, Ratio Calculations, Tier 1 capital ratio (%) - before floor | 13.90 |
| 695471 | 27999 The Toronto-Dominion Bank | 1000 Common Equity Tier 1 (CET1) capital ratio (%) | 15.49 |
| 694545 | 28002 National Bank of Canada | 1000 Common Equity Tier 1 (CET1) capital ratio (%) | 12.58 |
| 694878 | 27997 Royal Bank of Canada | 1009 Ratio Calculations - Total Ratio (%) - before floor | 15.70 |

## Dates, open questions, and reproduction

The dictionary defines `Calendar Month` as a month-end derived from a return's
reporting date, but the **BCAR resource has no Calendar Month or reporting-date
column**. Its fiscal quarter is not itself a calendar quarter-end date. The
original fiscal year and quarter must remain in downstream records; a calendar
date is unresolved here and must not be generated from the Q number. This also
precludes calendar-date joins to other returns without further official evidence.

Open questions: the regulatory definition and comparability of 1008 versus 1001,
and 1009 versus 1002; whether any BCAR instructions document a formula change
within the stable 2014-2026 DPAs; and bank-specific fiscal-quarter-to-calendar
reporting dates. None is assumed in the selected two-series analysis.

Reproduce the live API audit with `python scripts/profile_bcar.py` (Python 3,
standard library only). It writes a new UTC-stamped JSONL snapshot and manifest
to `data/raw/`, and `data/profile.json`. To reprofile the frozen input without
network access, run `python scripts/profile_bcar.py --input
data/raw/bcar_api_selected_20261123T050240Z.jsonl`. To use an official CSV you
downloaded yourself, place `banks_quarterly_ba.csv` under `data/inbox/` and run
`python scripts/profile_bcar.py --input data/inbox/banks_quarterly_ba.csv`.
`python scripts/profile_bcar.py --source csv` downloads the official CSV
automatically if the inbox is empty. The JSON profile contains all source
coverage cells and observed labels for further inspection. Future live runs
may differ as OSFI updates the resource; compare manifests before replacing
the frozen audit basis.

The frozen row-level comparison is reproducible with
`python scripts/profile_bcar.py --input data/raw/bcar_api_selected_20261123T050240Z.jsonl --compare data/raw/banks_quarterly_ba_2026-11-23.csv`.
It compares the nine core fields for each selected-bank observation, treating
CSV blank and API null identically, and exits nonzero if any rows differ.
