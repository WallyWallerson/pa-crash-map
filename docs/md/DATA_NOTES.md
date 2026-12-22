# Maryland data notes

**Permission: yes.** The Maryland State Police said the data may be used on this site (told to us by the owner, 22 Dec 2026, decision 128; the answer
itself isn't on file here). They were asked because none of their pages says so. What the pages do say:
- Under both dashboards: "MDSP makes no representations or warranties expressed or implied regarding the reuse of the data provided herewith
  regardless of its format or the means of its transmission. There is no guarantee or representation to the user as to the accuracy, currency,
  suitability, or reliability of this data for any purpose. The user accepts the data 'as is.' Data is updated daily."
- https://mdsp.maryland.gov/terms-use: "All contents of the Maryland State Police Web Site are: Copyright 2011 Maryland State Police and/or its
  suppliers. All rights reserved." and "You may not obtain or attempt to obtain any materials or information through any means not intentionally
  made available or provided for". So the files are only taken with the dashboards' own Download button.

- **Source:** the Maryland State Police (MDSP) crash dashboards. They hold the approved police crash reports sent through ACRS, the state's crash
  report system. Two dashboards: https://mdsp.maryland.gov/safety-prevention/interactive-data-dashboards/crash-data-2019-2023 and `.../crash-data-2024-present`.
- **Downloaded:** 21 Dec 2026, by hand, 851,215 crashes. Every file has as many rows as the dashboard itself showed, and no report number repeats.
- **2026 stops at December 21** and is preliminary. Rates count the share of the year that had passed.
- **Not downloaded:** the tables about drivers, passengers, pedestrians and vehicles, because they describe people. So there is no filter for speeding,
  distraction or hit-and-run, and no number of people killed or hurt.

## Sources looked at
| Source | Years | Used? |
|---|---|---|
| State Police dashboards | 2019-2023 and 2024-now | **Yes, the main source** |
| Open data portal, `65du-s3qu` "Maryland Statewide Vehicle Crashes" | not checked | No. It refuses programs (error 1010, and "You must be logged in"). Not worked around |
| State Police yearly zips | 2015-2018 | No. Each workbook also holds the PERSON table (dates of birth) and the VEHICLE table |

## How to download it again (Mac and Windows, in a normal browser)
1. Open the dashboard and set the dates: 1/1/2019 to 12/31/2023, or one year at a time from 2024. Wait until the number of crashes changes, and write it down.
2. Click once on the map. Click the download icon at the bottom right, then "Data".
3. Choose the tab "Reports" (or "REPORT"). Under "Show Fields" choose "(All)". Click "Download". Take no other tab.
4. Rename the files to `reports_2019_2023.csv`, `reports_2024.csv`, `reports_2025.csv` and `reports_2026.csv`, and put them in `data/raw/md/`. Don't open
   and save them in Excel: that changes dates and numbers.
5. Compare the number of rows with the number you wrote down. Then `python -m pipeline.summaries_md` (runs `build_md` first) and `python -m pipeline.tiles_md`.

## Crashes per year
| Year | Crashes | Fatal | With injuries | On the map | Official total | Difference |
|---|---|---|---|---|---|---|
| 2019 | 116,087 | 518 | 32,962 | 97.7% | 116,017 | +70 |
| 2020 | 95,716 | 567 | 25,378 | 99.7% | 95,634 | +82 |
| 2021 | 108,970 | 541 | 28,164 | 99.6% | 108,909 | +61 |
| 2022 | 108,600 | 556 | 28,112 | 99.3% | 108,469 | +131 |
| 2023 | 110,474 | 594 | 28,980 | 99.4% | 110,401 | +73 |
| 2024 | 107,946 | 569 | 29,373 | 100% | - | - |
| 2025 | 102,933 | 471 | 27,998 | 100% | - | - |
| 2026, to Dec 21 | 100,489 | 392 | 28,198 | 100% | - | - |

Official totals: https://zerodeathsmd.gov/resources/crashdata/. Ours are at most 0.13% higher. The data is updated daily, so late reports may explain
it, but we didn't check that. No year is missing or half empty.

## January 1, 2024: a new crash report
Police switched to a new report, with other columns and other words. `pipeline/md_values.csv` has a word list for each (`from_year` 2019 or 2024), and the
build stops on a word it doesn't know. We compared the months before and after:
- **Runs on without a jump, so it's a filter:** pedestrian, bicycle, animal, rollover, work zone, school bus, wet, icy and snowy road, and dark (all
  kinds of dark together).
- **Not comparable:** the type of crash (another list), intersection (39,183 crashes in 2023, 20,587 in 2024) and road type (ramps got their own type).
  "Dark, not lighted" rose from 7,900 to 10,100, and dawn and dusk halved, so only "dark" as a whole is used.
- **Only since 2024:** motorcycle, large truck, impaired and unrestrained. **Only until 2023:** weather. The site leaves them out.

## What the fields mean
- **How bad:** fatal, injury or property damage. The site counts crashes, not people. In the files, `fatal_count` is 1 or 0 per crash.
- **Pedestrian, bicycle, animal, rollover:** the first or second harmful thing that happened. "Animal" doesn't say which animal.
- **Time:** 00:00 is real midnight (none of those crashes were in daylight). Unknown is 99:99: 106 crashes.
- **Off the road:** about 10% of the crashes each year, for example in parking lots. The official totals include them, so the site does too. The free text
  about the place is never used.
- **Report number:** only used to find repeated crashes, then dropped. The crash number in our files is our own and doesn't show the exact date.
- **Street:** typed by the police. House numbers and lane directions are taken out. A road called "NO NAME" gets its route number (I-95, US 1, MD 2).
  9-10% of crashes until 2023, and 16% since 2024, have no usable name.

## Places
- Baltimore City (24) is in no county. It stands next to the 23 counties as `county`, and together they are the state.
- The data names no town. Towns come from the map point and the Census Bureau's 2020 borders. The rest is "Outside a town" in its county. Baltimore County
  and Howard County have no towns.
- **Wrong map points** (kept in the totals, left off the map): two points that stand for "place unknown", because they were used for crashes in 20 or more
  counties (38.953, -77.338 in Virginia, and 39.219, -76.665), and points more than 0.02 degrees (1 to 1.4 miles) from the crash's own county.
- Washington, D.C. isn't part of Maryland and stays empty on the map.

## Hot spots (`pipeline/hotspots_md.py`)
Maryland has no number for an intersection, and police write one corner in many ways. So a hot spot is every crash marked "Intersection or Related"
within 250 feet of the corner's middle. Only from 2024: before, "intersection" was used for about twice as many crashes.

## Miles driven (`pipeline/miles_md.py`)
https://www.roads.maryland.gov/OPPEN/Vehicle_Miles_of_Travel.pdf, a **year's** total per county in whole millions. Pennsylvania's are per day, so ours are
divided by the days in the year (366 in 2020 and 2024). 2019-2025 are used, and each year adds up to the state's own total.
