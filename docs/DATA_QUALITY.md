# Data quality report

Made automatically by `python -m pipeline.build`. Don't edit by hand: rebuild instead.

Input files: CRASH_2024.csv

## Crashes per year

| Year | Crashes | On the map | No location | Outside PA | Deaths | Fatal crashes |
|---|---:|---:|---:|---:|---:|---:|
| 2024 | 110,934 | 110,764 | 167 (0.15%) | 3 (0.00%) | 1,127 | 1,060 |

"Outside PA" means outside a rectangle around Pennsylvania (a rough check for now).
These crashes stay in the data for charts but are left off the map.

## Compared with PennDOT's published numbers

Differences over 1% are marked ⚠️. Small differences are normal: PennDOT's booklet is made at a different
time than the data download, and late reports keep arriving.

| Year | Our crashes | Published | Difference | Our deaths | Published | Difference |
|---|---:|---:|---:|---:|---:|---:|
| 2024 | 110,934 | 110,765 | +169 (0.15%) | 1,127 | 1,127 | +0 |

Sources: PennDOT 2024 Crash Facts & Statistics, p.6-8: https://www.pa.gov/content/dam/copapwp-pagov/en/penndot/documents/travelinpa/safety/documents/2024_cfb_linked.pdf; PennDOT 2024 Crash Facts & Statistics, p.8 five-year trends: https://www.pa.gov/content/dam/copapwp-pagov/en/penndot/documents/travelinpa/safety/documents/2024_cfb_linked.pdf

## Checks

- Raw CRASH rows: 110,934. Duplicate CRNs removed: **0** (FLAG duplicates: 0).
- Rows in crashes.parquet: 110,934; unique CRNs: 110,934 (must be equal).
- Crashes with no FLAG row: 0. FLAG rows with no crash: 0.
- Crashes with no year: 0.
- Unknown hour (PennDOT code 99 or blank): 209.
- Crashes with no street name: 92.
- Flags that aren't 0 or 1: none.
- Blank codes: {'weather1': 650, 'weather2': 54439}.
- Codes not in the data dictionary: none.
- crashes.parquet size: 2.8 MB.
