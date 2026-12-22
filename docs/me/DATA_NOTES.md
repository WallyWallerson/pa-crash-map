# Maine data notes

**Permission: not clear, so Maine is NOT published.** The data is a public dataset of MaineDOT on ArcGIS Online, free and without an account. It is
finished on the branch `add-maine` and waits for MaineDOT's written yes (decision 111). The dataset's complete license text:

> Users must assume responsibility in determining the usability of this data for their purposes. Digital maps retain the accuracy of their source
> materials. The best use of data mapped at scales of 1:500,000 and 1:250,000 is in statewide planning and studies; at 1:100,000 in regional planning
> and studies; at 1:62,500 and 1:24,000 in detailed studies and local planning; and at 1:12,000 and 1:5,000 or larger scales in parcel level studies
> and detailed local planning. In the use of Maine GIS data, please check sources, scale, accuracy, currentness and other available information. Please
> confirm that you are using the correct copy of both data and metadata from the Maine GIS Data Catalog. Updates, corrections, and feedback,
> incorporated in the Maine GIS database are made in accordance with "Data Standards for Maine Geographic Information Systems", 2002, and coordinated
> by MEGIS .

It says nothing about copying, changing or publishing the data again, neither yes nor no. No other text that allows it was found.

- **Source:** "MaineDOT Crash Locations - 10 Years Complete", ArcGIS Online item `b8dd5e49520d4b7495ad8aa3e547b255`, owner `MaineDOT.IT`, also in the
  Maine GeoLibrary catalog (https://maine.hub.arcgis.com/). The service is refreshed every week. Its address has "Test_View" in it, so it can move.
- **The address we were first given has no crashes:** `MaineDOT_OpenData_Crashes/MapServer` on gis.maine.gov is open, but its list of layers is empty.
- **Two more public MaineDOT lists**, only for street and intersection names: `MaineDOT_Node_Type` (64,320 points on the road network) and
  "MaineDOT Public Roads" (100,799 pieces of road).
- **Downloaded:** 21 Dec 2026, 365,269 crashes, 2016 to 18 Dec 2026. Every year matches the server's own count, and no crash number repeats.
- **Not downloaded:** `REPORT_NUMBER` (police case number), `REPORTING_AGENCY`, and anything about people except how many were killed or seriously hurt.
- `www.maine.gov` refuses automatic visits, so nothing was read from there.

## Which crashes are in it
- **Only public roads.** The user notes of MaineDOT's Public Crash Query Tool say: "Crash counts only include those crashes coded to Maine Public Roads. Those that occur in
  parking lots, driveways, private roads are not included." The site says so.
- **October 25, 2023: a crash without injuries needs $2,000 of damage. Before: $1,000** (Title 29-A § 2251, changed by PL 2023, c. 27). The totals show
  no clear drop (34,018 in 2022, 33,706 in 2023, 32,728 in 2024, 35,085 in 2025). The site says so next to every comparison across that date.

## Compared with MaineDOT's own numbers
The Statistics page of the Public Crash Query Tool (https://mdotapps.maine.gov/MaineCrashPublic/), 21 Dec 2026. It is updated on other days than the dataset.

| | 2016 | 2017 | 2018 | 2019 | 2020 | 2021 | 2022 | 2023 | 2024 | 2025 | 2026 |
|---|---|---|---|---|---|---|---|---|---|---|---|
| Maine, tool | 33,339 | 35,004 | 35,225 | 35,265 | 28,772 | 32,679 | 34,027 | 33,714 | 32,737 | 35,102 | 29,869 |
| Maine, ours | 33,301 | 34,972 | 35,186 | 35,248 | 28,752 | 32,648 | 34,018 | 33,706 | 32,728 | 35,085 | 29,625 |
| Bangor, tool | 1,355 | 1,366 | 1,402 | 1,398 | 1,123 | 1,266 | 1,279 | 1,333 | 1,226 | 1,324 | 1,099 |
| Bangor, ours | 1,354 | 1,364 | 1,402 | 1,398 | 1,121 | 1,266 | 1,277 | 1,333 | 1,226 | 1,324 | 1,087 |

Kittery is the same in all 11 years. Complete years differ by 39 crashes at most (0.1%).

## What the fields mean
Every code comes with MaineDOT's own word next to it. The accepted pairs are in `pipeline/me_values.csv`; anything new stops the build.
- **People:** `NO_OF_K_INJ` killed, `NO_OF_A_INJ` seriously injured. Deaths are a few more than in the federal FARS list, which not every fatal crash is in (`FARS_YN`).
- **Worst injury:** K, A, B, C or PD. The words on the site are the ones of MaineDOT's query tool.
- **Time:** 0:00 has 287 crashes, about as many as 0:30 (285), so it is midnight and not a code for "unknown". But 8% of them were in
  daylight, against 0.8% at 0:01-0:59, so a few times were probably not known.
- **Animals:** the type of crash is Deer, Moose, Bear, Turkey or All Other Animal. "Any animal" is all five.
- **Speeding:** one of the actions of a driver is "Exceeded Posted Speed Limit" or "Drove Too Fast For Conditions". The data has at most two actions, for the first two vehicles.
- **Intersection:** where three, four or more roads meet, or a traffic circle. Driveways don't count.
- **Urban and rural:** MaineDOT's own mark on the road (`STATE_URBAN_RURAL`).
- **Street:** no field for it. It is looked up from the route number and milepoint in MaineDOT's list of roads. At an intersection the names come
  from its node. MaineDOT cuts those at 80 letters, so a last, possibly half name is left out. 2,730 crashes have no street name, mostly on roads that only have an inventory number. No house numbers.

## Breaks between years
- "Rollover" as the type of crash fell from about 285 to 35 a year in 2020, so there is no rollover filter.
- From 2019-2020 on, minor injuries (B) rose while possible injuries (C) fell. The site's numbers count only A and K.

## What the data doesn't have
Alcohol, drugs, distraction, seat belts, ages, hit and run, heavy trucks, and the number of vehicles (`UNIT_COUNT` also counts pedestrians and bicyclists). So the
site has no such filters. MaineDOT's query tool has some of these as statistics, but not per crash in the open data.

## Places
- 16 counties, 518 cities, towns, plantations, reservations and unorganized areas. MaineDOT names each small township ("T2 R8 NWP"); the Census only counts people in bigger
  "unorganized territories". Such a township goes to the Census area of the same county where most of its crashes lie, shown as "(unorganized)".
- Two crashes are coded to townships in Piscataquis County, but their points lie in Hancock County. They count for the county MaineDOT names, and for no town.
- Codyville and Drew gave up their plantation government: newer population numbers have them under another code. Magalloway has no population number of its own, so no rate.
- Every crash has a map point. 72 points lie just outside every town's outline.

## Hot spots
MaineDOT codes a crash at an intersection to that intersection's main ("primary") node, and a traffic circle or a wide crossing has one main node for all its
corners. So one hot spot = one primary node, ranked by all crashes (`pipeline/hotspots_me.py`). It covers all years since 2016.

## Miles driven
No official table by county that can be downloaded automatically was found. The Maine Department of Environmental Protection has "VMT by County" files on www.maine.gov, which refuses
automatic visits. So there are no rates per mile.
