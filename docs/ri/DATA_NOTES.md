# Rhode Island data notes

Rhode Island is only on the all-states map, and only with its **fatal crashes**, from the U.S. government's file. The state has no official public
crash data page yet. Checked on 22 Dec 2026.

## What the site uses: FARS
- **Source:** U.S. NHTSA, [FARS](https://www.nhtsa.gov/research-data/fatality-analysis-reporting-system-fars), the national list of fatal crashes. The site
  already uses it for New York (decision 92). Only its crash table is read, never the tables about people, drivers or vehicles.
- **Rhode Island is state number 44.** Years 2021-2024, the years the all-states map opens on. 2025 isn't published yet (the file's address answers "not found").
  Older years exist, but the ones looked at (2006, 2015) lack some of the columns used here.

| Year | Fatal crashes | People killed | With a map point | Without |
|---|---|---|---|---|
| 2021 | 61 | 63 | 60 | 1 |
| 2022 | 51 | 52 | 51 | 0 |
| 2023 | 67 | 71 | 66 | 1 |
| 2024 | 48 | 52 | 47 | 1 |
| All | 227 | 238 | 224 (98.7%) | 3 |

- **No point** is written 77.7777, 777.7777. Those three crashes count in the totals but have no dot. Every other point is inside the state's box. No point was moved.
- **Unknown hour** is written 99, and hour 0 is midnight. None of these 227 has an unknown hour.
- **House numbers** are cut out of street names ("412 METACOM AVE").
- The file writes villages as towns ("Chepachet", "Anthony", "Fisherville"), so the cards show the county, not the town.
- **2024 is preliminary:** NHTSA calls a year's first file the "Annual Report File" and finishes it about a year later.

These are not Rhode Island's crash totals. Crashes in which people were hurt or nothing but cars was damaged aren't in this file at all, and the page says so.
So there are no hexagons, town shading, hot spots, stories, rates or page of its own.

## What exists but isn't used: a draft of RIDOT's own viewer
A public layer on ArcGIS Online, `RIDOT_KABCO_Crashes` (item `924f33709aa24879bb169add4ffb574d`), and an unfinished "RIDOT Public Crash Viewer" (item
`322abe331f974f7eaf92bca87d831e6b`). Both belong to an account of VHB, a consulting company, not of RIDOT. Neither is linked from RIDOT's home page.
We only asked the layer for counts. No crash records were downloaded.

**Its exact words about use.** The layer's description: "KABCO Crashes for the state of Rhode Island, 2021-2025. Intended for public use. Includes only VHB
Reviewed A Crashes." The fields for a license and for credits are empty. The viewer's text starts with: "RIDOT - THIS TEXT NEEDS REVIEW AND APPROVAL TO INCLUDE...", and has an open
spot for a year ("after the year ####").

**Why it isn't used:** RIDOT hasn't announced or approved it, it can change any day, and it doesn't hold every crash:

| Year | Rows | No point, or outside the state | of them, town known | Town blank or unknown |
|---|---|---|---|---|
| 2021 | 32,752 | 3,663 (11.2%) | 3,663 | 6 |
| 2022 | 31,229 | 3,098 (9.9%) | 3,098 | 229 |
| 2023 | 28,885 | 0 | 0 | 4 |
| 2024 | 25,398 | 0 | 0 | 102 |
| 2025 | 30,195 | 7 (0.0%) | 7 | 15 |

- The Boston Globe ([16 Nov 2026](https://www.bostonglobe.com/2026/11/16/metro/ri-traffic-crash-data-missing-information/)) counted "nearly 40,000" crashes in 2025 in the
  records RIDOT gave it, and more than 12,000 without a street or intersection. This layer has 30,195. A year without a single missing point
  suggests that crashes without one were left out, but the layer doesn't say so.
- Some crash report numbers are in it up to five times.
- It counts people killed, and people hurt by how badly (K, A, B, C, O). So a full Rhode Island page would copy Virginia's files, not Connecticut's.

## When RIDOT publishes its data
Read its terms, count each year on the server, and compare with RIDOT's own totals. Then follow `docs/ADD_A_STATE.md`. Ask RIDOT what happened to the crashes without a point.
