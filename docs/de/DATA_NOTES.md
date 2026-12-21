# Delaware data notes

- **Source:** `https://enterprise.firstmap.delaware.gov/arcgis/rest/services/Transportation/DE_Public_Crash_Data/MapServer/0`, by the
  Delaware Department of Safety and Homeland Security (DSHS). No account. The code meanings are on its `/metadata` page.
- **Terms:** public data with nothing that identifies a person (21 Del. C. § 313), given "as is", and not an official crash record.
  The metadata names no other license.
- **Downloaded:** 21 Dec 2026. The state updates it every month, up to about six months ago; the newest crash was 31 May 2026.
- **Years on the site: 2010-2025**, 402,396 crashes. 2009 is left out: 91% of its crashes have no cause, and nearly all its
  Non-Reportable crashes are missing (196, against about 12,000 a year later). 2026 is left out: only January to May so far.
  2025 is marked preliminary to be careful: the state doesn't say when a year is finished.

## What is counted

"Non-Reportable" crashes are left out, as the owner planned (decision 102). Reportable means someone was killed or hurt on a public
road, or damage of at least $2,000 ($1,500 before 30 Sep 2021).

| Year | Non-Reportable (left out) | Property damage only | Injury | Fatal |
|---|---|---|---|---|
| 2010 | 12,291 | 13,736 | 5,154 | 91 |
| 2011 | 11,481 | 14,397 | 5,103 | 85 |
| 2012 | 11,252 | 14,706 | 5,177 | 97 |
| 2013 | 11,155 | 15,957 | 5,248 | 90 |
| 2014 | 9,815 | 17,690 | 5,129 | 105 |
| 2015 | 10,932 | 18,495 | 5,463 | 125 |
| 2016 | 10,500 | 20,594 | 5,752 | 109 |
| 2017 | 9,078 | 22,311 | 5,653 | 103 |
| 2018 | 8,640 | 23,245 | 5,516 | 94 |
| 2019 | 8,318 | 23,237 | 5,770 | 110 |
| 2020 | 7,492 | 19,084 | 4,986 | 103 |
| 2021 | 9,293 | 22,762 | 5,585 | 126 |
| 2022 | 9,642 | 22,264 | 5,405 | 134 |
| 2023 | 9,813 | 22,155 | 5,181 | 130 |
| 2024 | 9,602 | 22,394 | 5,075 | 127 |
| 2025 | 9,291 | 22,544 | 4,944 | 102 |

(Before repeated rows are taken out.) From 2010 to 2019 crashes with only damage grew by 69%, while Non-Reportable ones fell. The data
gives no reason. No drop is visible after the 2021 change of the damage limit.

## Problems found, and what we do

- **No number of people killed or hurt**, only the crash class. So the site says "fatal crashes" and "injury crashes", like Connecticut.
- **No crash number.** `OBJECTID` runs from 1 to the number of rows with no gap and isn't in date order, so it looks like a row number
  made again at each update. We couldn't test that across two updates. We don't show it or keep it.
- **Repeated rows:** 47 rows are exactly the same as another one (minute, map point and every code). They are counted once.
- **Private property:** about 14,700 crashes marked "on private property" are still classed as reportable, which the state's own
  definition doesn't expect. We follow the crash class.
- **Time `0000`** (4,226 crashes) mostly means "no time recorded": 49% of them were in daylight, against 1% of the crashes from 00:01 to
  00:59. Their hour is left empty.
- **Seat belts: not used.** `SEATBELT_USED` is "N" in only 23 of 1,731 fatal crashes, and more often in minor crashes than in serious ones.
- **Speeding and distraction: not used.** They are only in the main cause (one per crash), so most would be missed. Deer has the same
  limit, but it is offered with a warning.
- **No street names**, so none on the crash card or in downloads.
- **No hot spots:** about 97% of a year's map points are used by one crash only, so crashes at one corner don't share a point.
- **No town:** it comes from the map point and the Census' 2020 city and town borders (57 of them). The rest is "Outside a town", one place per
  county, with the Census' own population for it. Milford and Smyrna lie in two counties: their report cards count both parts.
- **Map points:** every crash has one; one crash (2025) is outside Delaware.
- 7 crashes have a crash class that isn't a code (".3", "'1"); they are left out. A few such typing mistakes in other fields count as blank.
- **Words:** `pipeline/de_values.csv` lists every code we accept. The build stops on a new one.

## Miles driven

DelDOT's yearly HPMS reports, table "Daily Vehicle Miles Traveled", by county: <https://deldot.gov/Publications/reports/hpms/index.shtml>.
2016-2025 are read by `pipeline/miles_de.py` into `pipeline/de_county_miles.csv`, and the counties add up to the state's total in every year.
In 2022 New Castle's own total row is 115,254 too low, so we add its rural and urban rows, which do match. 2012-2015 have another
layout and aren't read. 2010 and 2011 have no counties.
