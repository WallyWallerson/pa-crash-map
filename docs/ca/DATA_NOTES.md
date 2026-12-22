# California: notes about the data

Checked and downloaded on December 22, 2026.

## Source and terms

- **California Highway Patrol (CHP), "California Crash Reporting System (CCRS)"**: https://data.ca.gov/dataset/ccrs. One "Crashes" file per year, 2016 to 2026,
  refreshed every evening. No account needed.
- The page's exact words about reuse: license **"Other (Public Domain)"**, rights **"No restrictions on public use"**. So California may be published.
  `download_ca.py` stops if those words ever change.
- What the columns mean: the "Raw Data Template" (DOCX, dated 9/27/2024) on the same page.
- The page also has *Parties* and *InjuredWitnessPassengers* files. They describe people, so they were never downloaded. From the Crashes files,
  `download_ca.py` saves only the columns in its list: report numbers, notes and patrol areas are thrown away while the file comes in.

## Counts

Every year's rows are the same as data.ca.gov's own count, 4,756,084 in all. No crash number is repeated, and no crash is dated outside its file's year.

Left out: crashes marked "Private Property" (about 5,500 to 14,800 a year) and about 750 exact second copies of a report in all. With private property left out, 2016
matches the CHP's own booklet "2016 Quick Collision Facts" within 0.5%: 3,552 fatal and 195,347 injury collisions and 3,854 people killed, against 3,570, 195,568 and 3,870 here.

| Year | Crashes | People killed | Fatal crashes | Same, federal FARS file | With a map point | No number of people hurt yet |
|---|---|---|---|---|---|---|
| 2016 | 493,200 | 3,870 | 3,570 | 3,540 | 52.8% | 0 |
| 2017 | 487,695 | 3,913 | 3,591 | 3,569 | 58.2% | 0 |
| 2018 | 483,985 | 3,820 | 3,496 | 3,485 | 61.3% | 0 |
| 2019 | 472,162 | 3,733 | 3,441 | 3,427 | 62.5% | 0 |
| 2020 | 368,141 | 4,020 | 3,706 | 3,673 | 65.3% | 6 |
| 2021 | 412,394 | 4,514 | 4,193 | 4,196 | 71.6% | 65 |
| 2022 | 393,158 | 4,592 | 4,265 | 4,218 | 73.5% | 209 |
| 2023 | 397,384 | 4,219 | 3,871 | 3,826 | 77.0% | 242 |
| 2024 | 404,190 | 4,006 | 3,702 | 3,583 | 78.1% | 340 |
| 2025 | 390,227 | 3,420 | 3,163 | | 77.5% | 18,680 |
| 2026 (to December 21) | 347,429 | 1,936 | 1,814 | | 77.2% | 68,483 |

**2025 and 2026 aren't finished.** The number of people killed and hurt is still blank for thousands of the Highway Patrol's own crashes, so deaths and injuries are clearly
too low. Both years are marked with a *, and stories use 2020 to 2024. `summaries_ca.py` marks a year when over 1% of its crashes have that blank.

## Crashes without injuries are patchy

California's file has them, but not every police department sends them in. This is said next to the totals, on report cards and next to comparisons.

- San Diego's police: about 1% of the crashes they report have no injuries. San Jose's: 1 to 4%. In 2022-2024, 12 of the 233 departments with at least 300 crashes
  were under 20%.
- Los Angeles' police: 30,045 crashes in 2020, 13,908 in 2021. From January 2021, their crashes without injuries halved. We found no official
  explanation, so the site only gives the numbers.
- Nearly empty years: Fresno's police 2016-2019 (320, 49, 21 and 606 crashes, then over 2,800 a year), Santa Ana's 2019-2020 (29 and 52) and part of 2018. Low: Ontario 2017 and 2020,
  Santa Maria from 2022.

## Map points

Under 80% in every year, so the site colors whole cities (and the rest of each county) instead of hexagons, like New York (decisions 92 and 134). Only crashes with a real point have a dot.
Nothing was guessed from street names. The Highway Patrol's crashes nearly all have a point; many cities' crashes don't. With a point in 2022-2026: Los Angeles 55%, San Diego 57%, Oakland 41%,
Sacramento 35%, San Francisco 34%. A point more than 3 km outside the crash's own county counts as wrong (2,200 to 12,600 a year).

Percent of crashes with a usable point, by county:

| County | 2016 | 2017 | 2018 | 2019 | 2020 | 2021 | 2022 | 2023 | 2024 | 2025 | 2026 |
|---|---|---|---|---|---|---|---|---|---|---|---|
| Alameda | 50 | 60 | 61 | 62 | 59 | 65 | 67 | 70 | 71 | 72 | 76 |
| Alpine | 79 | 87 | 94 | 93 | 91 | 100 | 94 | 99 | 100 | 100 | 100 |
| Amador | 91 | 94 | 95 | 94 | 93 | 93 | 90 | 97 | 94 | 98 | 98 |
| Butte | 74 | 81 | 84 | 86 | 86 | 82 | 81 | 93 | 95 | 93 | 97 |
| Calaveras | 83 | 89 | 94 | 95 | 91 | 91 | 92 | 96 | 99 | 99 | 98 |
| Colusa | 76 | 85 | 84 | 92 | 93 | 92 | 86 | 90 | 88 | 89 | 86 |
| Contra Costa | 26 | 41 | 50 | 58 | 67 | 79 | 81 | 84 | 84 | 84 | 84 |
| Del Norte | 90 | 97 | 100 | 98 | 97 | 95 | 95 | 99 | 94 | 94 | 92 |
| El Dorado | 80 | 87 | 88 | 91 | 92 | 92 | 91 | 96 | 98 | 98 | 98 |
| Fresno | 79 | 86 | 86 | 91 | 89 | 90 | 91 | 92 | 92 | 92 | 92 |
| Glenn | 83 | 90 | 86 | 89 | 94 | 87 | 93 | 92 | 92 | 95 | 93 |
| Humboldt | 76 | 78 | 96 | 95 | 91 | 93 | 98 | 99 | 99 | 99 | 99 |
| Imperial | 78 | 82 | 68 | 76 | 81 | 87 | 85 | 86 | 90 | 87 | 72 |
| Inyo | 89 | 90 | 93 | 97 | 89 | 89 | 94 | 97 | 97 | 95 | 94 |
| Kern | 86 | 88 | 94 | 94 | 96 | 96 | 96 | 97 | 98 | 99 | 99 |
| Kings | 84 | 84 | 86 | 89 | 87 | 87 | 86 | 87 | 85 | 76 | 81 |
| Lake | 88 | 90 | 93 | 94 | 96 | 97 | 98 | 99 | 96 | 95 | 96 |
| Lassen | 30 | 71 | 83 | 76 | 88 | 86 | 90 | 96 | 97 | 100 | 100 |
| Los Angeles | 42 | 45 | 47 | 48 | 49 | 62 | 66 | 74 | 74 | 73 | 72 |
| Madera | 60 | 61 | 59 | 63 | 66 | 65 | 67 | 70 | 69 | 71 | 74 |
| Marin | 68 | 80 | 81 | 88 | 92 | 93 | 90 | 91 | 91 | 90 | 89 |
| Mariposa | 71 | 77 | 84 | 95 | 97 | 97 | 97 | 99 | 98 | 99 | 100 |
| Mendocino | 68 | 76 | 82 | 82 | 84 | 83 | 82 | 87 | 84 | 88 | 92 |
| Merced | 61 | 65 | 69 | 64 | 66 | 72 | 75 | 81 | 78 | 80 | 84 |
| Modoc | 80 | 93 | 88 | 85 | 90 | 91 | 94 | 98 | 100 | 100 | 100 |
| Mono | 84 | 90 | 88 | 93 | 91 | 89 | 91 | 99 | 99 | 100 | 100 |
| Monterey | 42 | 53 | 52 | 54 | 54 | 52 | 58 | 67 | 70 | 71 | 71 |
| Napa | 57 | 61 | 59 | 56 | 55 | 58 | 58 | 93 | 91 | 92 | 77 |
| Nevada | 79 | 82 | 78 | 83 | 85 | 85 | 86 | 88 | 98 | 96 | 96 |
| Orange | 49 | 54 | 58 | 59 | 66 | 72 | 69 | 73 | 75 | 75 | 75 |
| Placer | 56 | 66 | 77 | 77 | 84 | 89 | 90 | 87 | 77 | 67 | 70 |
| Plumas | 89 | 96 | 98 | 98 | 98 | 97 | 100 | 99 | 100 | 100 | 99 |
| Riverside | 68 | 74 | 78 | 81 | 88 | 90 | 90 | 89 | 90 | 83 | 83 |
| Sacramento | 48 | 58 | 71 | 71 | 71 | 70 | 72 | 74 | 75 | 77 | 78 |
| San Benito | 66 | 72 | 71 | 74 | 63 | 64 | 64 | 66 | 72 | 72 | 84 |
| San Bernardino | 48 | 56 | 56 | 58 | 63 | 63 | 65 | 66 | 71 | 68 | 68 |
| San Diego | 58 | 61 | 65 | 62 | 58 | 60 | 60 | 61 | 64 | 65 | 67 |
| San Francisco | 25 | 31 | 29 | 28 | 28 | 28 | 33 | 31 | 34 | 34 | 35 |
| San Joaquin | 77 | 84 | 87 | 86 | 88 | 88 | 94 | 96 | 95 | 95 | 95 |
| San Luis Obispo | 59 | 63 | 65 | 73 | 80 | 81 | 82 | 90 | 94 | 94 | 91 |
| San Mateo | 63 | 72 | 75 | 75 | 73 | 75 | 81 | 85 | 85 | 85 | 86 |
| Santa Barbara | 75 | 79 | 81 | 80 | 85 | 87 | 85 | 85 | 87 | 88 | 88 |
| Santa Clara | 62 | 69 | 68 | 70 | 70 | 70 | 74 | 77 | 79 | 79 | 81 |
| Santa Cruz | 70 | 71 | 74 | 76 | 75 | 73 | 74 | 76 | 76 | 74 | 75 |
| Shasta | 30 | 40 | 63 | 81 | 86 | 85 | 85 | 68 | 56 | 59 | 64 |
| Sierra | 96 | 97 | 97 | 98 | 99 | 97 | 100 | 99 | 100 | 99 | 99 |
| Siskiyou | 64 | 85 | 81 | 81 | 92 | 85 | 86 | 94 | 97 | 98 | 99 |
| Solano | 63 | 66 | 76 | 83 | 91 | 93 | 95 | 96 | 96 | 96 | 94 |
| Sonoma | 65 | 69 | 71 | 71 | 76 | 85 | 83 | 84 | 85 | 86 | 85 |
| Stanislaus | 55 | 59 | 59 | 57 | 61 | 88 | 91 | 88 | 87 | 88 | 85 |
| Sutter | 53 | 53 | 47 | 49 | 50 | 52 | 54 | 49 | 51 | 52 | 54 |
| Tehama | 79 | 79 | 78 | 82 | 83 | 90 | 94 | 96 | 95 | 96 | 95 |
| Trinity | 28 | 60 | 91 | 91 | 87 | 87 | 90 | 97 | 99 | 99 | 100 |
| Tulare | 64 | 73 | 74 | 69 | 74 | 73 | 74 | 74 | 80 | 82 | 85 |
| Tuolumne | 71 | 84 | 94 | 98 | 97 | 97 | 98 | 99 | 99 | 99 | 98 |
| Ventura | 63 | 65 | 65 | 66 | 73 | 77 | 79 | 82 | 83 | 86 | 73 |
| Yolo | 54 | 72 | 72 | 83 | 89 | 92 | 94 | 94 | 95 | 94 | 95 |
| Yuba | 85 | 88 | 89 | 90 | 93 | 93 | 91 | 92 | 92 | 93 | 91 |

## Fields

- **Time** is local time. 2500 (and 2501 to 2599) means unknown. 0000 means midnight *or* unknown: 24.8% of those crashes were in daylight, against 1 to 2% of the ones
  just after midnight. So 0000 counts as "no recorded hour".
- **People:** `NumberKilled` and `NumberInjured`. There is no number of seriously hurt people, so the site shows killed and injured.
- **City and county** are the police's own words. "Unincorporated" = "Outside a town". Campuses, parks and airports with their own police go to the city around the map point.
  San Francisco is a city and a county, and has no "outside". Mountain House (a city since July 2024) isn't in the Census' 2020 borders, so it counts as outside a town, people included.
  59 raw rows name no city and no county.
- **Codes** are in `pipeline/ca_values.csv`. The build stops on a new one.
- **Speeding** = main cause Vehicle Code 22349 (over the maximum limit) or 22350 (too fast for the conditions). **Alcohol or drugs** = 23152 or 23153 (driving under the influence; causing
  injury). Only the main cause is in the file, so both are too low. What 23152 and 23153 mean was checked in the
  [Highway Patrol's own manual](https://www.chp.ca.gov/siteassets/policy/hpm/hpm-70.4/hpm-70.4-ch-4.pdf) and the [courts' jury instructions](https://courts.ca.gov/system/files/itc/calcrim_2026-02.pdf).
- **Bicycle** and **animal** = what the motor vehicle hit. **Pedestrian** = it hit one, or police wrote what a pedestrian was doing.
- `crn` in our files is our own row number. California's crash and report numbers aren't kept.

## What the data can't support

- Hexagons, hot spots and before/after a road change: too many missing map points, and different shares per year and city (decision 137).
- Filters for motorcycles, trucks, drivers' ages, seat belts and distraction: only in the files about people and vehicles. School buses: police nearly stopped marking them in 2025.
- Fair comparisons of *all* crashes between cities or with other states.

## Miles driven

Caltrans, [California Public Road Data](https://dot.ca.gov/programs/research-innovation-system-information/highway-performance-monitoring-system), Table 6, 2018-2024: thousands of miles on an
average day, per county, state highways included. `miles_ca.py` checks that the 58 counties add up to the report's own total (within 100 miles; in 2018, 0.06% less). 2016 reads fine too,
but in 2017 the table's text comes out scrambled for 18 counties, so the years start in 2018.
