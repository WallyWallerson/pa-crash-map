# Oregon data notes

**Permission: ODOT said yes, as the owner reported on December 22, 2026 (decision 140). The reply itself is not on file here.** The data is public, free and needs no account, and nothing forbids using it.
Before that answer, no page of the Oregon Department of Transportation (ODOT) was found that says in plain words that the crash data may be published again. What they do say, word for word:

ODOT's crash data disclaimer (`Crash_Data_Disclaimers.pdf`):
> The ODOT CAR Unit releases crash data to local and federal governments, private consultants, engineering firms, universities, law enforcement agencies, and
> the public. As a result of this data sharing, ODOT makes no guarantee, and expressly disclaims liability, regarding the content, usage, and interpretation of
> crash data re-released by our customers.

The description inside every yearly zip. Access constraints: "None". Use constraints:
> The information contained in this data is compiled from individual driver and police crash reports submitted to the Oregon Department of Transportation as
> required in ORS 811.720. The Crash Analysis and Reporting Unit is committed to providing the highest quality crash data to customers. However, because
> submittal of crash report forms is the responsibility of the individual driver, the Crash Analysis and Reporting Unit can not guarantee that all qualifying
> crashes are represented, nor can assurances be made that all details pertaining to a single crash are accurate.

Its liability text:
> This product is for informational purposes and may not have been prepared for legal, engineering or surveying purposes. Users of this information should review
> or consult the primary data and information sources to ascertain the usability of the information.

It asks for this credit: "Crash Analysis Reporting Unit, Transportation Development Division, Oregon Department of Transportation".
TransGIS adds "Conclusions drawn from this information are the responsibility of the user." and has "Oregon Department of Transportation © 2009-2026" at the bottom.
The general terms of Oregon.gov say "as is" and give no permission to use things again.

Oregon law, ORS 276A.368(3), 2025: "All publishable data is in the public domain for purposes of applicable copyright laws." ORS 276A.350(4) calls "publishable data"
"all data and datasets collected by a state agency", with exceptions. That is a strong hint, and the first text above expects people to "re-release" the data. Whether the law covers
this data was for ODOT to say, so the owner asked. Contact: ODOTTDSCrashRequestGroup@odot.oregon.gov.

## The files
- **2007-2021:** one zip per year with an ArcGIS geodatabase, on https://www.oregon.gov/odot/Data/Pages/GIS%20Data.aspx.
- **2022-2025:** the layers "Crashes <year>" of TransGIS, https://gis.odot.state.or.us/arcgis1006/rest/services/transgis/catalog/MapServer. The same columns.
  2021 is in both places: the same 45,295 crashes, the same hours, and points about 1 m apart.
- **Downloaded:** 22 Dec 2026, 914,358 crashes. Every year matches ODOT's own count, no crash number repeats, and no month is missing or half empty.
- **Only the crash table is read.** The tables next to it (vehicles, occupants, non-motorists) are never opened. The day of the month, the police agency and the serial number are left out.
- **Documents:** "Crash Data Code Manual" (`CDS_Code_Manual.pdf`), "Crash Geodatabase Guidelines", "CDS ReadMe" and the list of database changes, all in
  https://www.oregon.gov/odot/Data/. The accepted codes are in `pipeline/or_values.csv`; anything new stops the build.

## Compared with ODOT's own totals
`Crashes_Statewide.pdf`, printed 8 Dec 2026. Fatal crashes and people killed are the same in all ten years.

| | 2016 | 2017 | 2018 | 2019 | 2020 | 2021 | 2022 | 2023 | 2024 | 2025 |
|---|---|---|---|---|---|---|---|---|---|---|
| Crashes, ODOT | 60,048 | 57,726 | 50,150 | 50,128 | 38,138 | 45,293 | 45,066 | 46,755 | 48,415 | 46,417 |
| Crashes, ours | 60,049 | 57,726 | 50,099 | 50,128 | 38,141 | 45,295 | 45,070 | 46,762 | 48,414 | 46,417 |
| Fatal crashes, both | 448 | 403 | 446 | 456 | 460 | 552 | 554 | 534 | 489 | 459 |
| People killed, both | 498 | 439 | 502 | 494 | 507 | 599 | 603 | 587 | 536 | 487 |

2007-2015 had no such list to compare with.

## Location
ODOT marks a crash it couldn't place with `UNLOCT_FLG` = 1 and draws it at a made-up spot. Those 19,561 points are thrown away: the crashes are in the totals and charts, never on
the map, in a hexagon, in a hot spot or in Near me. All other points lie inside a box around Oregon, 99.9% of them in the county ODOT names.

| Year | 2007 | 2008 | 2009 | 2010 | 2011 | 2012 | 2013 | 2014 | 2015 | 2016 | 2017 | 2018 | 2019 | 2020 | 2021 | 2022 | 2023 | 2024 | 2025 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Not placed | 2,098 | 1,463 | 1,072 | 1,068 | 1,278 | 970 | 1,022 | 1,124 | 1,213 | 1,202 | 1,137 | 833 | 919 | 563 | 757 | 694 | 688 | 582 | 878 |
| On the map, % | 95.3 | 96.5 | 97.4 | 97.6 | 97.4 | 98.1 | 97.9 | 97.8 | 97.8 | 98.0 | 98.0 | 98.3 | 98.2 | 98.5 | 98.3 | 98.5 | 98.5 | 98.8 | 98.1 |

## Breaks between years
The site shows these next to every comparison that crosses them (`ruleChange` and `moreRuleChanges` in `usStates.ts`). No story does.
- **2011:** the data now includes reports of crashes without deaths that weren't available before. More crashes than before 2011 doesn't have to mean more happened.
- **2015:** a crash with a pedestrian or a bicyclist always counts as at least a possible injury.
- **2016:** fewer details for crashes without injuries.
- **January 1, 2018:** a crash without injuries needs more than $2,500 of damage. Before: $1,500.
- **2021:** people seriously injured (`TOT_INJ_LVL_A_CNT`) went from 1,590 in 2020 to 2,499, 3,308, 3,710, 3,664 and 3,831 in 2025. All injured people grew by only 32% from 2020 to 2022. No ODOT
  document we found says why, so the site warns about it and has no story on it. It also fell from 1,913 to 1,231 between 2008 and 2009.

## What the fields mean
- **Who reports:** many reports come only from drivers. ODOT's disclaimer of April 2026: "On average, 60% of crash report packets received included a police crash report" (2020-2024). An older one says
  about 50%. So causes like alcohol and speeding are often missing. Animal crashes are under-reported too, ODOT says.
- **People:** `TOT_FATAL_CNT` killed, `TOT_INJ_LVL_A_CNT` seriously injured, like Pennsylvania and Virginia.
- **Worst injury:** ODOT only has fatal, injury and property damage. "Serious Injury" is ours: an injury crash with at least one seriously injured person.
- **Time:** the hour only, in its own column. "00" is the hour after midnight, "99" is unknown (7,078 crashes). There is no time stamp that could be in UTC.
- **Yes and no:** 1 and 0, but in 2017 ODOT wrote yes as -1.
- **Hit and run:** not recorded for crashes without injuries since 2016, so no year counts those.
- **Drugs:** since 2016 marijuana has its own field and isn't in this one.
- **Work and school zone:** empty for about half of all crashes, so some are missed.
- **Deer or elk:** event 035, **rollover:** event 010 or crash type "&", among the first three things ODOT lists for the crash.
- **Curve:** ODOT lists one kind of place per crash, so a curve at an intersection isn't counted.
- **Interstate, urban, rural:** from the road's class (`FC_CD`).
- **Street:** at an intersection both names. On rural highways ODOT writes only the highway's name. In 2025 the route numbers (`RTE_NM`) are empty. No house numbers are in the data.

## What the site doesn't have
Motorcycles, trucks, drivers' ages, distraction and seat belts: only in ODOT's tables about vehicles and people. Rates per mile driven: ODOT's `VMT_County.xlsx` counts state highways only.

## Places
All 36 counties and every city match the Census. Portland comes in ten parts, joined here. Damascus stopped being a city, so its crashes count for the county only.
Granite and Lonerock have no crashes in the data.

## Hot spots
`hotspots.py`, the same as Pennsylvania: the same two street names within 150 m, ranked by all crashes, 2021-2025. 79,661 of the 95,944 intersection crashes on the map have two names. The other 17% can't be
matched, most of them on rural highways, so rural corners can be missing. When a street got a new name, "all years" can miss its older crashes.
