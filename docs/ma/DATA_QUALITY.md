# Massachusetts data quality report

Made automatically by `python -m pipeline.build_ma`. Don't edit by hand: rebuild instead.

Source: MassDOT crash map service (see docs/ma/DATA_NOTES.md). "Still open" crashes (MassDOT's
CRASH_STATUS "Open" or "Open Fatal") are still being updated by MassDOT and will change.

## Crashes per year

| Year | Crashes | Still open | On the map | No location | Outside MA | Deaths | Fatal crashes |
|---|---:|---:|---:|---:|---:|---:|---:|
| 2000 | 3 | 3 | 2 | 1 (33.33%) | 0 (0.00%) | 0 | 0 |
| 2001 | 55 | 55 | 31 | 24 (43.64%) | 0 (0.00%) | 0 | 0 |
| 2002 | 139,038 | 2 | 98,356 | 40,682 (29.26%) | 0 (0.00%) | 459 | 433 |
| 2003 | 141,681 | 5 | 103,371 | 38,310 (27.04%) | 0 (0.00%) | 462 | 434 |
| 2004 | 138,635 | 3 | 108,076 | 30,559 (22.04%) | 0 (0.00%) | 476 | 447 |
| 2005 | 158,084 | 0 | 121,474 | 36,610 (23.16%) | 0 (0.00%) | 441 | 417 |
| 2006 | 149,860 | 0 | 123,460 | 26,400 (17.62%) | 0 (0.00%) | 429 | 403 |
| 2007 | 144,509 | 0 | 120,707 | 23,802 (16.47%) | 0 (0.00%) | 434 | 408 |
| 2008 | 136,384 | 1 | 120,998 | 15,386 (11.28%) | 0 (0.00%) | 364 | 338 |
| 2009 | 117,776 | 19 | 111,203 | 6,573 (5.58%) | 0 (0.00%) | 340 | 313 |
| 2010 | 115,643 | 3 | 106,576 | 9,067 (7.84%) | 0 (0.00%) | 350 | 333 |
| 2011 | 120,632 | 5 | 114,112 | 6,520 (5.40%) | 0 (0.00%) | 373 | 356 |
| 2012 | 122,646 | 1 | 113,703 | 8,943 (7.29%) | 0 (0.00%) | 383 | 362 |
| 2013 | 125,285 | 0 | 120,891 | 4,394 (3.51%) | 0 (0.00%) | 352 | 334 |
| 2014 | 130,233 | 0 | 125,026 | 5,207 (4.00%) | 0 (0.00%) | 359 | 339 |
| 2015 | 139,050 | 0 | 132,699 | 6,351 (4.57%) | 0 (0.00%) | 343 | 326 |
| 2016 | 143,474 | 0 | 136,643 | 6,831 (4.76%) | 0 (0.00%) | 393 | 360 |
| 2017 | 145,068 | 0 | 138,682 | 6,386 (4.40%) | 0 (0.00%) | 348 | 334 |
| 2018 | 142,272 | 0 | 136,326 | 5,946 (4.18%) | 0 (0.00%) | 354 | 336 |
| 2019 | 140,939 | 0 | 133,053 | 7,886 (5.60%) | 0 (0.00%) | 337 | 324 |
| 2020 | 100,516 | 0 | 96,901 | 3,615 (3.60%) | 0 (0.00%) | 343 | 327 |
| 2021 | 125,212 | 0 | 119,684 | 5,528 (4.41%) | 0 (0.00%) | 414 | 393 |
| 2022 | 134,472 | 0 | 129,788 | 4,684 (3.48%) | 0 (0.00%) | 435 | 413 |
| 2023 | 135,326 | 0 | 130,127 | 5,199 (3.84%) | 0 (0.00%) | 342 | 324 |
| 2024 | 135,407 | 135,407 | 130,208 | 5,199 (3.84%) | 0 (0.00%) | 364 | 350 |
| 2025 | 130,929 | 130,929 | 127,406 | 3,523 (2.69%) | 0 (0.00%) | 353 | 337 |
| 2026 | 118,771 | 118,771 | 111,134 | 7,635 (6.43%) | 2 (0.00%) | 284 | 276 |

"Outside MA" means outside a rectangle around Massachusetts. These crashes stay in the data for charts
but are left off the map, like crashes with no location.

## Checks

- Raw rows: 3,331,900. Crashes: 3,331,900; unique crash numbers: 3,331,900 (all three must be equal).
- Left out of ma_crashes.parquet: 58 stray crashes from before 2002 (decision 81).
- Crashes with no year: 0. No date: 0. No town: 0.
- Different towns: 350.
- Unknown hour (blank or not a real time): 1,086.
- Crashes with no street: 37,329.
- Words not in pipeline/ma_values.csv: none.
- Yes/no flags, crashes marked yes: hit_run 219,134, work_zone 64,902, school_bus 47,675, wet_road 578,379, icy_road 73,487, snow_slush_road 180,271, pedestrian 57,967, bicycle 36,610.
- Yes/no flags left empty because MassDOT says unknown / not reported: hit_run 16,446, work_zone 77,171, school_bus 74,575, wet_road 76,391, icy_road 76,391, snow_slush_road 76,391.
- ma_crashes.parquet size: 77.5 MB.
