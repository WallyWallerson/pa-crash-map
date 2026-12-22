# Colorado data notes

**Permission: yes.** CDOT said the data may be used on this site (told to us by the owner, 22 Dec 2026, decision 140; the answer itself isn't on file here). It was asked because no
page we found says that the data may be used or published again, and none says it may not. CDOT's exact words on
its [Crash Data page](https://www.codot.gov/safety/traffic-safety/data-analysis/crash-data) (read in December 2026):

> CDOT maintains a crash database for the purpose of improving traffic and highway safety as required by 23 U.S.C. Section 148 and 23 U.S.C. Section 405. All crash data
> listings, reports and dashboards are protected under 23 U.S.C. Section 407.

> Listed 2026 crash data is considered preliminary and rough. All crash data from 2021 to 2026 is subject to updates and revisions.

The page also says that CDOT does not release personal identifying information. Section 407 is a federal law about lawsuits: such data can't be used as evidence against a state. It is
not a rule about copying. CDOT's web policy only says it doesn't promise that the site is correct. The terms of data.colorado.gov are about that website only.
Who to ask (named on CDOT's pages): David Swenka, David.Swenka@state.co.us, and Aaron Moss, Crash Data Analyst, Aaron.Moss@state.co.us.

- **Source:** the yearly "crash data listings" on that page, one Excel file per year, 2007 to 2026, and CDOT's two data dictionaries (2007-2020 and 2021-2026). `pipeline/download_co.py`
  gets them. The page opens each file in CDOT's document viewer, without an account.
- **Where CDOT gets it:** from the state's DRIVES system (Department of Revenue), "for all crashes, excluding private property and counter reports".
- **Downloaded:** December 2026, 2,097,474 rows, January 1, 2007 to September 30, 2026. The files are CDOT's complete lists: there is no separate count of rows to check against.
- **Never read by our code:** drivers' ages, sexes, licenses, violations, speeds, insurance and vehicle details, and each driver's own impairment. Only a yes or no for the
  whole crash is kept. Exact dates and the police agency are used while cleaning and then dropped.

## CDOT's news log
What the page says changed (dates as CDOT writes them):

| Date | What |
|---|---|
| 10/9/2026 | 2026 updated (preliminary, rough) |
| 7/23/2026 | 2025 updated, considered complete; small updates to 2021-2024; 2026 added |
| 3/13/2026 | 2025 updated (preliminary); small updates to 2024 |
| 11/26/2025 | first 2025 data; small updates to 2021-2024 |
| 6/16/2025 | 2024 updated; small updates to 2021-2023 |
| 1/6/2025 | early 2024 data (85% complete) |
| 8/23/2024 | complete 2023; 2021-2022 and the dictionary updated |
| 5/17/2024, 5/13/2024, 1/31/2024 | first 2023 data; small updates to 2021-2022 |
| 10/5/2023 | impairment columns added to 2021-2022 |
| 9/20/2023, 6/30/2023, 6/16/2023, 5/15/2023 | 2022 added; 2021 updated; the 2021 dictionary; 2021 added |
| 5/12/2023 | 2007-2020 updated: "Additional GPS Coordinates and Relabeled Injury Levels for Consistency with More Recent Data" |

So 2025 is the newest complete year, and 2026 is preliminary.

## Every year
"Point" is the share of crashes with a usable map point. The rows are after taking out identical ones (see below).

| Year | Crashes | Point | Killed | Seriously injured |
|---|---|---|---|---|
| 2007 | 112,168 | 89.2% | 556 | 3,950 |
| 2008 | 104,940 | 90.4% | 548 | 3,591 |
| 2009 | 101,788 | **63.0%** | 467 | 3,400 |
| 2010 | 99,209 | **73.6%** | 450 | 3,105 |
| 2011 | 101,185 | **68.2%** | 447 | 3,174 |
| 2012 | 100,977 | 87.1% | 475 | 3,241 |
| 2013 | 107,656 | 80.3% | 482 | 3,215 |
| 2014 | 115,515 | 88.9% | 488 | 3,214 |
| 2015 | 120,890 | 89.5% | 548 | 3,196 |
| 2016 | 121,063 | 89.4% | 608 | 3,093 |
| 2017 | 119,251 | 89.6% | 648 | 3,049 |
| 2018 | 122,597 | 89.2% | 632 | 3,410 |
| 2019 | 121,804 | 89.3% | 597 | 3,200 |
| 2020 | 86,286 | 86.1% | 622 | 2,896 |
| 2021 | 97,788 | **75.8%** | 691 | 3,653 |
| 2022 | 95,380 | 84.1% | 764 | 3,639 |
| 2023 | 102,768 | 92.5% | 720 | 4,110 |
| 2024 | 100,680 | 97.8% | 689 | 3,954 |
| 2025 | 95,696 | 99.8% | 718 | 3,855 |
| 2026 (to September 30) | 69,531 | 97.9% | 349 | 2,767 |

No month is missing, and no crash has a date outside its year. October 2022 is a bit low (5,672), and April 2020 very low (3,181, the stay-at-home orders).

**Compared with CDOT's own totals** (its Problem Identification reports): 2015 120,723, 2016 121,149, 2017 119,373, 2018 122,504, 2019 121,648. Ours differ by 0.2% at most. For the
other years we found no published number of crashes. Deaths are the same as CDOT's in 2020 (622), 2021 (691) and 2022 (764).

## Two periods, two layouts
The files for 2007-2020 and for 2021-2026 have other columns and other words. The newer words are those of the newer crash report form, DR 3447. Every word of both is in
`pipeline/co_values.csv` with ours next to it; a new one stops the build. The dictionaries explain the columns, not each word.

- **Runs on without a jump:** crashes, deaths, serious injuries, and the filters the site offers.
- **Can't be compared across 2021:**
  - *Weather.* Before: "None", rain, fog, dust, wind and one word for snow, sleet and hail. After: clear, cloudy, and snow apart from sleet or hail. From January to May 2021,
    "Sleet or Hail" has 3,360 crashes, 909 in January alone, and "Snow" only 575. So it was probably used for ordinary snow then. We keep CDOT's word and say so on the site.
  - *Type of crash.* Many names stayed. "Tree/Shrubbery" became "Tree", "Curb/Raised Median" became "Curb", and there are new ones, like "Ditch".
- **Not offered as filters,** because they aren't filled in the same way on both sides, or not at all in some years: curves (89% empty in January 2021, 11% in December), distraction, speeding, drugs, seat belts,
  hit-and-run, work and school zones, and school buses.
- "Icy w/ Visible Icy Road Treatment" and the like count as plain "Icy", "Wet" and so on.

## Map points
Only city streets and county roads miss them, and not evenly. In 2009-2011 about 58% of Denver's crashes and half of those in Adams, Boulder and Pueblo counties had none. In 2021 it was 42% in
El Paso County (Colorado Springs) and 45% in Boulder and Pueblo. Hexagons would make those places look safe, so the site colors whole towns when under 80% of the chosen years' crashes have a point
(decision 134). Every crash names its county, and inside a town its city.

At intersections it's worse: 70.1% have a point in 2021, 79.1% in 2022 (55% in El Paso County), 90.8% in 2023 (77% in Douglas County), and 97.5% or more since 2024. So the hot spots start in 2024.

The county CDOT names is the one the point lies in for 98% of the crashes, and the city for 97%.

## Time
Colorado's own time, not UTC.

- **0:00 before 2021 means "unknown":** 51% of those crashes were in daylight. From 2021 on it is midnight (12% in daylight). Times that don't exist, like 2400, are unknown too.
- **Six police agencies wrote a 12-hour clock without AM or PM.** In these months they have almost no crash after 12:59 (2%), and 84% of their "1 to 4 AM" crashes were in daylight. We can't
  know which half of the day it was, so the hour is unknown for all their crashes in these months, about 35,000 (`CLOCK_12` in `pipeline/build_co.py`):

  | Agency, as CDOT writes it | Months |
  |---|---|
  | CSPD (Colorado Springs) | May 2021 to March 2024 |
  | GJPD (Grand Junction) | May 2021 to March 2024 |
  | BFPD (Broomfield) | June 2021 to March 2024 |
  | FNTN PD (Fountain) | May 2021 to February 2024 |
  | DSO (a sheriff's office; its full name isn't in the data) | April 2021 to July 2024 |
  | FRSPD (its full name isn't in the data) | February 2022 to May 2024 |

  After this, between 1.7% and 2.7% of the crashes from 1 to 4 AM are in daylight in every year since 2020, about as in the years before.

## Crash numbers and repeats
The files for 2007-2020 have no crash number. 302 rows there are the same as another row in every single column, so they count once. The newer files have a "CUID", CDOT's own database number:
no number repeats (the build stops if one does). 74 of those rows are the same as another except for the number, and we keep them. The site shows no crash number, because most years have none.

## Places
- **Denver and Broomfield** are a city and a county at once. They count once, as a county. About 640 crashes name one of these cities and a county next to it: they count for the city.
- **Outside a town:** no city, or a name that isn't a city or town of its own, like Highlands Ranch, Pueblo West or Security. One place per county.
- Names that differ from the Census': Mt Crested Butte, Saw Pit, Raymer and "Grand Valley (Parach" (Parachute). Bonanza isn't in the newest population list any more, and Keystone only became a town in 2024: both count as
  outside a town.
- Borders and population: U.S. Census Bureau, like every other state.

## Severity, filters
- Counts of people by worst injury: K killed, A suspected serious, B suspected minor, C possible. The crash gets its worst one.
- Only the first two vehicles are described. So motorcycles, trucks and buses, alcohol and tiredness miss a few crashes.
- "Alcohol" is police suspicion for a driver, pedestrian or bicyclist, not a test result or a limit.
- Street names: house and block numbers are cut out ("7400 N ACADEMY BLVD", "10TH AVE 2900 BLK"). Numbers that are a road's name stay: "24 1/2 RD" in Grand Junction, "HWY 285", "CR 330".

## Miles driven
CDOT publishes no table of the miles driven on all roads in each county that we could use, so there are no rates per mile.
