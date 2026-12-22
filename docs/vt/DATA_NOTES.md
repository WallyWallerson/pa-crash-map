# Vermont: what the data says and how this site uses it

Checked on 2026-12-21. Every number here was counted from the downloaded files.

## Source

- The state's page: the **Public Crash Data Query Tool** of the Vermont Agency of Transportation (VTrans),
  http://apps.vtrans.vermont.gov/CrashPublicQueryTool/ (linked from https://vtrans.vermont.gov/operations/OSB/data/crash).
- The tool draws its map from a public map layer without a sign-in, and `pipeline/download_vt.py` reads that layer:
  https://services1.arcgis.com/NXmBVyW5TaiCXqFs/arcgis/rest/services/CrashPQT/FeatureServer/0 . VTrans rebuilds it every night.
- **Never downloaded:** the reporting police agency and the report number. The layer has no table about people. To find rows that are in
  the data twice, the download compares report numbers in memory and saves only "these two rows are a pair" (`repeats_<year>.csv`).

## Terms: NOT settled

No license was found. What there is:
- The tool shows a page of disclaimers first: the data may contain errors, people who use it are responsible for their own searches, only non-personal
  data is given, the information is exempt from discovery under 23 U.S.C. 409, and results may differ from VTrans' own. It ends: "By using this tool you agree to all
  disclaimers and limitations applicable to the data and this tool." The owner clicked "I agree" on 2026-12-21. Nothing on that page allows or forbids reuse.
- The map layer is public, and its license field is empty.
- VTrans' website says at the bottom: "Copyright (c) 2026 State of Vermont All rights reserved."

So Vermont is built on a branch only. **It must not be merged or published until the owner decides** (decision 111). An email that asks VTrans for
permission, with credit, was drafted for the owner to send to AOT-CrashRequests@vermont.gov. It has not been sent.

## The years

| Year | Rows downloaded (= VTrans' own count) | Left out: no type | Counted twice | Crashes on the site | Fatal | Injury | With a map point | No hour | No weather | No road surface | No junction type |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 2010 | 11,200 | 165 | 0 | 11,035 | 63 | 2,212 | 100.0% | 62 | 6% | 3% | 2% |
| 2011 | 12,647 | 13 | 2 | 12,632 | 48 | 2,355 | 99.1% | 176 | 9% | 6% | 3% |
| 2012 | 11,649 | 13 | 0 | 11,636 | 70 | 2,264 | 99.4% | 149 | 8% | 5% | 3% |
| 2013 | 13,798 | 2,138 | 0 | 11,660 | 64 | 2,128 | 99.3% | 128 | 10% | 7% | 5% |
| 2014 | 12,731 | 1,413 | 1 | 11,317 | 42 | 2,132 | 99.3% | 112 | 10% | 7% | 5% |
| 2015 | 14,113 | 3,273 | 0 | 10,840 | 50 | 2,117 | 99.3% | 132 | 0% | 8% | 5% |
| 2016 | 12,657 | 2,027 | 0 | 10,630 | 59 | 2,301 | 97.5% | 125 | 9% | 7% | 4% |
| 2017 | 12,669 | 2,428 | 0 | 10,241 | 64 | 1,967 | 99.5% | 122 | 12% | 10% | 7% |
| 2018 | 10,272 | 313 | 0 | 9,959 | 61 | 1,904 | 99.8% | 115 | 20% | 19% | 16% |
| 2019 | 13,552 | 3,785 | 186 | 9,581 | 44 | 1,912 | 99.5% | 125 | 22% | 20% | 17% |
| 2020 | 10,549 | 3,753 | 177 | 6,619 | 57 | 1,427 | 99.4% | 75 | 20% | 19% | 16% |
| 2021 | 10,533 | 3,507 | 0 | 7,026 | 69 | 1,556 | 99.4% | 59 | 23% | 22% | 19% |
| 2022 | 8,433 | 1,013 | 0 | 7,420 | 73 | 1,783 | 99.6% | 66 | 22% | 20% | 11% |
| 2023 | 7,177 | 116 | 0 | 7,061 | 65 | 1,667 | 99.2% | 83 | 22% | 21% | 2% |
| 2024 | 7,064 | 113 | 1 | 6,950 | 57 | 1,725 | 99.3% | 73 | 24% | 23% | 1% |
| 2025 | 7,632 | 138 | 0 | 7,494 | 60 | 1,770 | 98.9% | 77 | 26% | 25% | 1% |
| 2026* | 6,733 | 188 | 0 | 6,545 | 46 | 1,504 | 98.6% | 64 | 31% | 30% | 2% |

\* 2026 is preliminary. The newest crash is from December 20, 2026, and November and December aren't complete yet.

- The layer also has 123 rows without a date. They have no type either and aren't downloaded, because they can't be put in a year.
- **Checked against VTrans' published totals:** its yearly summaries say "over 5,300" damage-only, "over 1,600" injury and 65 fatal crashes in 2023 (here 5,329,
  1,667 and 65), over 5,100, over 1,700 and 57 in 2024 (5,168, 1,725 and 57), and over 5,600, over 1,700 and 60 in 2025 (5,664, 1,770 and 60).
- **No year is missing or half empty**, but 2020 and later have about 30% fewer crashes than 2019 (see below).

## Rules this site uses

- **One row is one crash.** The type is Fatal, Injury or Property Damage Only. It says IF a crash was fatal, not how many people died, so the site counts
  *fatal crashes* and *injury crashes*, like Connecticut.
- **Rows without a type are left out** (24,396). 23,038 of them carry VTrans' "non-reportable" mark. The other 1,300 or so can't be told apart from those.
- **The same crash twice:** rows with one report number, on one day, in one town count once (367 rows, nearly all from 2019 and 2020). Two pairs in 2012 share a
  number but are in different towns, so they are two crashes. A few rows a year (2 to 16) look alike but have different report numbers: they are kept.
- **Time:** the layer stores Vermont's clock time. 0:00 means midnight only when VTrans' own Day/Night field is filled in (113 crashes); it is empty for the
  other 1,750, which means the time is unknown.
- **Day or night** is by the clock: VTrans' "Night" is 6 pm to 7 am from October to March and 8 pm to 6 am from April to September. The data doesn't say
  whether it was dark or whether there were streetlights, so the filter is called "Night".
- **Map points:** every row has a point twice, as columns and as a shape. They differ for 2,590 crashes. The columns are inside the named town more often (98.5%
  against 96.3%), so they are used.
- **Town and county:** the data names the town. The county comes from the Census borders and is checked against the first two digits of VTrans' town
  code. City and town pairs keep VTrans' names: Barre, Newport, Rutland and St. Albans "City" and "Town". Essex Junction became a city in July 2022;
  its crashes and people are counted with Essex, because the data rarely names it (225 rows).
- **Streets:** police type this field by hand, often with a house number or a shop's or doctor's name. `build_vt.street_name()` takes out every number that isn't a
  route or an exit, and leaves out text that doesn't read like a road. So 2% to 7% of each year's crash cards show no street.

## What this data can't support

- **Motorcycles: no filter.** The data lists none from August 2020 to April 2022, and some in every other period.
- **One kind per crash.** The field "Involving" holds one value: heavy truck, motorcycle, pedestrian or bicycle. A crash with two of them shows only one.
- **No** speeding, distraction, seat belt, hit-and-run, age or school bus fields. Work zone is one choice in a single field and is
  filled in about 40 times a year, so it isn't offered.
- **Weather, road surface and junction type** are missing much more often since 2018 (table above). Shares in the stories use only crashes where the field is filled in.

## Fewer crashes since 2020

2019 has 9,581 crashes and 2020 has 6,619. VTrans explains it in its yearly summary: since the COVID-19 pandemic, police report fewer minor crashes where no one was
hurt. The legal limit for reporting ($3,000 of damage) already was the same before 2020, so no change of the law was found. The site says so next to
everything that compares years across 2020 (`ruleChange` in `usStates.ts`).

## Hot spots (`pipeline/hotspots_vt.py`, decision 113)

An intersection has no number in this data, and one street is written in many ways. So a hot spot is a point and the intersection crashes within 250 feet of it. The
list has at most 25 places, each with at least 20 crashes in 5 years. Now it has 23, because the next three places tie (34 crashes each) and a tie at the end is
left out.

## Miles driven (`pipeline/miles_vt.py`)

VTrans' "Miles and Annual Vehicle Miles Traveled (AVMT) By County and Functional Class", one PDF a year for 2021 to 2025, from
https://vtrans.vermont.gov/operations/OSB/data/traffic . The numbers are millions of miles per YEAR. Checked: the rows add up to each county, and the counties to
the state (6,644.0, 7,127.3, 7,155.5, 7,188.3 and 7,242.8 million). Small differences in the PDFs themselves: 2023 rounds four of Caledonia's numbers and is 0.09
miles off in Essex's road length, and in 2024 the counties add up to 7,187.4. Older years weren't found.

## Population

U.S. Census Bureau, `sub-est2025.csv`: the 2020 count and the 2021 to 2025 estimates. The towns add up to 643,077 in 2020, the same as the counties. 89 of the 255 places have
fewer than 1,000 people, so their rates swing a lot by chance; the report card says so.
