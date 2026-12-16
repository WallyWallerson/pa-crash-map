# Data quality report

Made automatically by `python -m pipeline.build`. Don't edit by hand: rebuild instead.

Input files: CRASH_2006.csv, CRASH_2007.csv, CRASH_2008.csv, CRASH_2009.csv, CRASH_2010.csv, CRASH_2011.csv, CRASH_2012.csv, CRASH_2013.csv, CRASH_2014.csv, CRASH_2015.csv, CRASH_2016.csv, CRASH_2017.csv, CRASH_2018.csv, CRASH_2019.csv, CRASH_2020.csv, CRASH_2021.csv, CRASH_2022.csv, CRASH_2023.csv, CRASH_2024.csv, CRASH_2025.csv

## Crashes per year

| Year | Crashes | On the map | No location | Outside PA | Deaths | Fatal crashes |
|---|---:|---:|---:|---:|---:|---:|
| 2006 | 129,255 | 109,887 | 19,367 (14.98%) | 1 (0.00%) | 1,525 | 1,409 |
| 2007 | 132,154 | 127,569 | 4,584 (3.47%) | 1 (0.00%) | 1,491 | 1,393 |
| 2008 | 126,184 | 122,984 | 3,198 (2.53%) | 2 (0.00%) | 1,468 | 1,358 |
| 2009 | 121,795 | 120,312 | 1,483 (1.22%) | 0 (0.00%) | 1,256 | 1,143 |
| 2010 | 121,613 | 120,328 | 1,285 (1.06%) | 0 (0.00%) | 1,324 | 1,208 |
| 2011 | 125,617 | 124,772 | 844 (0.67%) | 1 (0.00%) | 1,286 | 1,191 |
| 2012 | 124,501 | 123,344 | 1,156 (0.93%) | 1 (0.00%) | 1,310 | 1,211 |
| 2013 | 124,360 | 122,826 | 1,534 (1.23%) | 0 (0.00%) | 1,207 | 1,116 |
| 2014 | 121,547 | 120,709 | 838 (0.69%) | 0 (0.00%) | 1,195 | 1,107 |
| 2015 | 127,469 | 126,415 | 1,054 (0.83%) | 0 (0.00%) | 1,200 | 1,102 |
| 2016 | 129,604 | 128,503 | 1,101 (0.85%) | 0 (0.00%) | 1,188 | 1,088 |
| 2017 | 128,438 | 127,330 | 1,108 (0.86%) | 0 (0.00%) | 1,137 | 1,083 |
| 2018 | 128,542 | 128,085 | 457 (0.36%) | 0 (0.00%) | 1,190 | 1,103 |
| 2019 | 125,446 | 124,840 | 605 (0.48%) | 1 (0.00%) | 1,059 | 990 |
| 2020 | 104,589 | 104,354 | 234 (0.22%) | 1 (0.00%) | 1,129 | 1,060 |
| 2021 | 118,095 | 117,755 | 338 (0.29%) | 2 (0.00%) | 1,230 | 1,153 |
| 2022 | 116,145 | 115,851 | 292 (0.25%) | 2 (0.00%) | 1,179 | 1,092 |
| 2023 | 110,736 | 110,518 | 215 (0.19%) | 3 (0.00%) | 1,208 | 1,131 |
| 2024 | 110,934 | 110,764 | 167 (0.15%) | 3 (0.00%) | 1,127 | 1,060 |
| 2025 | 109,698 | 109,187 | 509 (0.46%) | 2 (0.00%) | 1,047 | 979 |

"Outside PA" means outside a rectangle around Pennsylvania (a rough check for now).
These crashes stay in the data for charts but are left off the map.

## Compared with PennDOT's published numbers

Differences over 1% are marked ⚠️. Small differences are normal: PennDOT's booklet is made at a different
time than the data download, and late reports keep arriving.

| Year | Our crashes | Published | Difference | Our deaths | Published | Difference |
|---|---:|---:|---:|---:|---:|---:|
| 2006 | 129,255 | 128,342 | +913 (0.71%) | 1,525 | 1,525 | +0 |
| 2007 | 132,154 | 130,675 | +1,479 (1.13%) ⚠️ | 1,491 | 1,491 | +0 |
| 2008 | 126,184 | 125,327 | +857 (0.68%) | 1,468 | 1,468 | +0 |
| 2009 | 121,795 | 121,242 | +553 (0.46%) | 1,256 | 1,256 | +0 |
| 2010 | 121,613 | 121,312 | +301 (0.25%) | 1,324 | 1,324 | +0 |
| 2011 | 125,617 | 125,395 | +222 (0.18%) | 1,286 | 1,286 | +0 |
| 2012 | 124,501 | 124,092 | +409 (0.33%) | 1,310 | 1,310 | +0 |
| 2013 | 124,360 | 124,149 | +211 (0.17%) | 1,207 | 1,208 | -1 |
| 2014 | 121,547 | 121,317 | +230 (0.19%) | 1,195 | 1,195 | +0 |
| 2015 | 127,469 | 127,127 | +342 (0.27%) | 1,200 | 1,200 | +0 |
| 2016 | 129,604 | 129,395 | +209 (0.16%) | 1,188 | 1,188 | +0 |
| 2017 | 128,438 | 128,188 | +250 (0.20%) | 1,137 | 1,137 | +0 |
| 2018 | 128,542 | 128,420 | +122 (0.10%) | 1,190 | 1,190 | +0 |
| 2019 | 125,446 | 125,267 | +179 (0.14%) | 1,059 | 1,059 | +0 |
| 2020 | 104,589 | 104,475 | +114 (0.11%) | 1,129 | 1,129 | +0 |
| 2021 | 118,095 | 117,899 | +196 (0.17%) | 1,230 | 1,230 | +0 |
| 2022 | 116,145 | 115,938 | +207 (0.18%) | 1,179 | 1,179 | +0 |
| 2023 | 110,736 | 110,382 | +354 (0.32%) | 1,208 | 1,209 | -1 |
| 2024 | 110,934 | 110,765 | +169 (0.15%) | 1,127 | 1,127 | +0 |
| 2025 | 109,698 | 109,541 | +157 (0.14%) | 1,047 | 1,047 | +0 |

Sources: PennDOT 2009 Crash Facts & Statistics, five-year trends table: https://www.pa.gov/content/dam/copapwp-pagov/en/penndot/documents/travelinpa/safety/documents/2009_cfb_linked.pdf; PennDOT 2014 Crash Facts & Statistics, five-year trends table: https://www.pa.gov/content/dam/copapwp-pagov/en/penndot/documents/travelinpa/safety/documents/2014_cfb_linked.pdf; PennDOT 2019 Crash Facts & Statistics, five-year trends table: https://www.pa.gov/content/dam/copapwp-pagov/en/penndot/documents/travelinpa/safety/documents/2019_cfb_linked.pdf; PennDOT 2024 Crash Facts & Statistics, five-year trends table: https://www.pa.gov/content/dam/copapwp-pagov/en/penndot/documents/travelinpa/safety/documents/2024_cfb_linked.pdf; PennDOT 2025 Crash Facts & Statistics, five-year trends table: https://www.pa.gov/content/dam/copapwp-pagov/en/penndot/documents/travelinpa/safety/documents/2025_cfb_linked.pdf

## Checks

- Raw CRASH rows: 2,436,722. Duplicate CRNs removed: **0** (FLAG duplicates: 0).
- Rows in crashes.parquet: 2,436,722; unique CRNs: 2,436,722 (must be equal).
- Crashes with no FLAG row: 0. FLAG rows with no crash: 0.
- Crashes with no year: 0.
- Unknown hour (PennDOT code 99 or blank): 17,009.
- Crashes with no street name: 56,759.
- Flags that aren't 0 or 1: none.
- Blank codes: {'illumination': 4, 'weather1': 1447, 'weather2': 2080261}.
- Codes not in the data dictionary: none.
- crashes.parquet size: 61.5 MB.
