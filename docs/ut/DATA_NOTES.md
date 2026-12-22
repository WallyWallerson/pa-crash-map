# Utah data notes

**Permission: yes.** UDOT said the data may be used on this site (told to us by the owner, 22 Dec 2026, decision 139; the answer itself isn't on file here).
They were asked because none of their pages says so. What the pages do say, word for word:
- The layer's own "licenseInfo": "This data is for informational purposes and must be field verified prior to being used on a project. UDOT makes no warranty with
  respect to the accuracy, completeness or usefulness of this content or consequential damages resulting from the use or misuse of the content or any of the
  information contained herein. Please contact the UDOT GIS Department at udotgis@utah.gov for more information."
- The layer's description: "This service shows crash locations with all personal identification information removed..." The fields for credits
  (`accessInformation`, `copyrightText`) are empty.
- UDOT's Open Data Guide (July 3, 2017) lists "UDOT's public data layers offered for download through the Open Data site" with the same warning.
- UDOT's safety website says that its information "may be protected under 23 USC 407".

None of these forbids using the data on a website, and none allows it. Contact: udotgis@utah.gov.

- **Source:** UDOT's map service "Crash Locations", one layer per year, free and without an account:
  https://central.udot.utah.gov/central/rest/services/TrafficAndSafety/Crash_Locations/MapServer. `maps.udot.utah.gov` has the same service, but it refuses Python's
  requests (error 403), so the download uses the first address.
- **Downloaded:** 22 Dec 2026, 449,804 crashes, 2018-2025. Every layer gave as many rows as the service's own count, and no crash number repeats.
- **The file has stopped.** The description says it is refreshed every night, but every row says "current as of" August 5, 2025. So **2025 ends on August 4**
  (the last days have fewer crashes than usual) and there is no 2026. The site says "2025 is not complete" instead of "still being updated". Rates count 216 of 365 days.
- **December 31 is missing in every year.** All other days have crashes. UDOT doesn't say why.
- **Times are in UTC.** In Utah's own time every layer runs from January 1 to December 30, and the light conditions fit the hours.
- The description says the data starts in 2017. There is no 2017 layer.

## Crashes per year
| Year | Crashes | People killed | People seriously injured | On the map | Official crashes | Difference | Officially killed |
|---|---|---|---|---|---|---|---|
| 2018 | 61,903 | 260 | 1,396 | 99.99% | not found | | |
| 2019 | 64,465 | 248 | 1,351 | 99.9% | not found | | |
| 2020 | 50,387 | 275 | 1,536 | 99.8% | 51,629 | -1,242 | |
| 2021 | 61,113 | 332 | 1,734 | 100% | 61,406 | -293 | 332 |
| 2022 | 58,820 | 317 | 1,651 | 100% | 58,992 | -172 | 319 |
| 2023 | 59,955 | 278 | 1,723 | 99.98% | 60,021 | -66 | 279 |
| 2024 | 59,314 | 277 | 1,922 | 100% | 59,437 | -123 | |
| 2025, to August 4 | 33,847 | 147 | 1,191 | 98.0% | | | |

Official numbers: the Utah Highway Safety Office's yearly crash facts (highwaysafety.utah.gov, "2021/2022/2023 crash facts" and the fact sheets of 2020 and 2024).
One missing day explains about 150 to 200 crashes a year. It doesn't explain 2020, where 2.4% are missing. The links to the 2018 facts are dead.

## What the fields mean
UDOT's "Rollup Definitions" (version 5.8.2, September 2025, linked from its Crash Data Overview page) explains the ready-made yes/no fields:

| Filter on the site | UDOT's field | Meaning |
|---|---|---|
| Driver 15-19, Driver 65+ | TEENAGE_DRIVER_INVOLVED, OLDER_DRIVER_INVOLVED | a driver of that age was in the crash, whoever caused it |
| Alcohol or drugs | DUI | a driver's test was positive for alcohol or drugs |
| Speeding | SPEED_RELATED | over the limit, or too fast for the conditions |
| Motorcycle | MOTORCYCLE_INVOLVED | scooters and mopeds count too |
| Wild animal | WILD_ANIMAL_RELATED | "Live Animal-Wild" is one of the crash's events. No kind of animal is given |
| Drowsy | DROWSY_DRIVING | drowsy, asleep or fatigued |
| Bus or rail transit | TRANSIT_VEHICLE_INVOLVED | school bus, transit bus, motor coach, other bus, light rail, passenger train |
| Train | TRAIN_INVOLVED | freight train, light rail, passenger rail |
| No seatbelt | UNRESTRAINED | someone in a car, truck or van without one |
| Left the lane | ROADWAY_DEPARTURE | ran off the road, or crossed the centerline or median |

- **People:** NUMBER_FATALITIES = killed. NUMBER_FOUR_INJURIES = seriously injured. Proof: UDOT's document calls 4 "Suspected Serious Injury" and 5 "Fatal". In the data,
  99.93% of the crashes whose worst injury is "Suspected Serious Injury" have at least one (7 don't), and no milder crash does. A number of people killed above 0 and the
  word "Fatal" always go together; the build stops if that changes.
- **Not offered, because the yearly numbers jump and UDOT doesn't say why:** hit and run (2,281 to 5,200 crashes a year), work zone (3,146 to 1,249), improper restraint (954 to
  13,106) and commercial vehicle (3,117 to 5,614).
- **Not in the data:** urban or rural, school bus alone, heavy truck alone, school zone.
- **Type of crash:** "Head On" goes from 1,341 (2018) to 597 (2021) and 963 (2024). "Unknown" is mostly in 2019-2021. The site says so under the chart. UDOT's "Not Applicable /
  Single Vehicle" is shown as "Single Vehicle".
- **Midnight:** crashes at exactly 0:00:00 are 42% of that hour's crashes in 2018 and 31% in 2019, against 5 to 10% for a normal round hour, and the light is often "Unknown". They
  count as "no recorded hour" (1,216 crashes).
- **Interstate:** the route number is 15, 70, 80, 84 or 215, or the road's name says so. 38% of 2025's crashes have no route number yet.
- **Which crashes must be reported:** someone was killed or hurt, or damage of $2,500 or more (Utah Code 41-6a-401). It was $1,500 before H.B. 302 took effect on May 14, 2019. The yearly
  numbers show no visible jump (`ruleChange` in `usStates.ts`).

## Places
- The data names the county but no town. Towns come from the map point and the Census Bureau's **2024** borders: the 2020 ones miss two newer cities, Erda and Lake Point.
  About 14% of crashes are "Outside a town (County)". The Census has yearly numbers of people for those too.
- 838 crashes aren't on the map: 562 have no point, 8 lie outside Utah, and 268 lie more than about 1 mile outside their own county, so the point must be wrong.
- House numbers are cut out of street names. "MAIN STREET" and "MAIN ST" are one street, and so are both directions of a freeway.
- **Hot spots** (`pipeline/hotspots_ut.py`): Vermont's way, a point and the intersection crashes within 250 feet of it, 2021-2025, the first 50 places (49 after a tie). Route plus
  milepoint was not used, because so many newer crashes have none.
- **Miles driven** (`pipeline/miles_ut.py`): UDOT's sheet "Annual Vehicle Miles Traveled" by county, 2018-2024. 2025 and 2026 are estimates there, so they are left out.

## When UDOT updates its file
`python -m pipeline.download_ut 2025` (and a new year by itself, without a number), then `build_ut`, `summaries_ut`, `tiles_ut`. Then take the `stopped` line out of `usStates.ts` and
check the words about 2025 in `index.html`.
