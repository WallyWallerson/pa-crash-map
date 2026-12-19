# Massachusetts data notes (Stage MA-1)

What's really inside MassDOT's crash data, and how it lines up with the Pennsylvania fields.
Numbers below come from `docs/ma/RAW_FACTS.md` (rebuild with `python -m pipeline.inspect_ma`).

**Dictionary status:** MassDOT's own data dictionary has **not** been found yet (its help site's security
certificate expired on 7 Apr 2026, and mass.gov blocks automated reading). Until it is found, the only
MassDOT-written descriptions we have are the one-line column "aliases" from MassDOT's map service, saved in
`docs/ma/field_aliases.csv`. Anything below marked **(check)** must be confirmed against the real dictionary
before Stage MA-2 uses it.

## Where it comes from

- **Source:** MassDOT's public crash map service, layer "StatewideCrashesDashboard" #79:
  `https://gis.crashdata.dot.mass.gov/arcgis/rest/services/MassDOT/StatewideCrashesDashboard/MapServer/79`.
  One row per crash, every year in one layer, 128 columns. No account or sign-up needed.
- **How:** `python -m pipeline.download_ma` asks for one year at a time, 1,000 rows per request (the service's
  limit), and saves `data/raw/ma/crashes_<YEAR>.csv.gz` (519 MB for all years).
- **Not saved on purpose:** `RMV_DOC_IDS` and `CRASH_RPT_IDS` (IDs of the official documents behind each
  crash) and `SHAPE` (the map point, which `LAT`/`LON`/`X`/`Y` already hold).
- **Not downloaded:** MassDOT's separate vehicle and person layers. They hold VINs, owners' home towns and
  people's age, sex and home city. The crash layer already has "all vehicles / all persons" summary columns.
- **Downloaded:** 17–18 Dec 2026. The open years (below) change nightly, so a later download will differ a little.

## Nothing is missing: rows per year

`data/raw/ma/row_counts.csv` has, for each year, MassDOT's own count and the rows we saved.
**They match for all 27 years: 3,331,900 crashes in total.** `CRASH_NUMB` never repeats (0 duplicates).

| Year | Crashes | Year | Crashes | Year | Crashes |
|---|---:|---|---:|---|---:|
| 2000 | 3 | 2009 | 117,776 | 2018 | 142,272 |
| 2001 | 55 | 2010 | 115,643 | 2019 | 140,939 |
| 2002 | 139,038 | 2011 | 120,632 | 2020 | 100,516 |
| 2003 | 141,681 | 2012 | 122,646 | 2021 | 125,212 |
| 2004 | 138,635 | 2013 | 125,285 | 2022 | 134,472 |
| 2005 | 158,084 | 2014 | 130,233 | 2023 | 135,326 |
| 2006 | 149,860 | 2015 | 139,050 | 2024 | 135,407 |
| 2007 | 144,509 | 2016 | 143,474 | 2025 | 130,929 |
| 2008 | 136,384 | 2017 | 145,068 | 2026 | 118,771 (to 16 Dec) |

## Surprises

1. **Words, not codes.** PennDOT gives numbers ("3") that the dictionary turns into words. MassDOT gives the
   words directly ("Property damage only (none injured)"). So the MA lookup file will list MassDOT's own words
   and group them, rather than translate codes.
2. **Open vs closed years.** `CRASH_STATUS` is "Open" / "Open Fatal" for every crash in 2024–2026, and "Closed"
   for almost all of 2000–2023 (the exceptions: all 58 crashes of 2000–2001, and 39 crashes spread over 2002–2012).
   MassDOT's dataset pages say open years are still being updated and are not for analysis. The site must say so.
3. **Real coverage starts in 2002.** 2000 has 3 crashes and 2001 has 55; these look like stray records.
4. **Missing locations are common in early years:** 29.3% of 2002 crashes have no LAT/LON, 17.6% in 2006,
   11.3% in 2008, then 3–8% from 2009 on (6.4% in 2026, probably because recent crashes aren't placed yet).
   All 3.3 million have a town (`CITY_TOWN_NAME`) and county, so charts can still count them.
   Only 2 located crashes (both 2026) fall outside a rough box around Massachusetts.
5. **Injury wording changed in 2019.** Up to 2018, `MAX_INJR_SVRTY_CL` uses "Non-fatal injury - Incapacitating /
   Non-incapacitating / Possible". From 2019 it uses the national letter scale: "Suspected Serious Injury (A)",
   "Suspected Minor Injury (B)", "Possible Injury (C)", "No Apparent Injury (O)". Fatal is "Fatal injury (K)"
   in every year. 2019–2023 contain a mix. **(check)** whether the old and new words may be treated as the same levels.
6. **No injury counts by level.** MA gives `NUMB_FATAL_INJR` and `NUMB_NONFATAL_INJR` (all non-fatal together).
   PA splits non-fatal into serious / minor / possible / unknown. MA only has the *worst* injury per crash.
7. **Many crashes have no severity:** `CRASH_SEVERITY_DESCR` is "Not Reported" for 207,120 and "Unknown" for 73,707.
8. **"All vehicles" columns are text lists** like `V1:(Passenger car) / V2:(Passenger car)`, and driver ones
   like `D1: (Inattention) / D2: (No improper driving)`. Flags such as "motorcycle involved" must be read out
   of these texts.
9. **Two weather conditions in one column:** `WEATH_COND_DESCR` = "Clear/Cloudy" (122 different combinations).
10. **Odd codes in `URBAN_TYPE`:** plain numbers "6" (79,499 crashes) and "7" (2,537), only in 2024–2026, next to
    words like "Urbanized Area". Not explained anywhere we have. **(check)**
11. **`DRVR_DISTRACTED_CL` is filled for only 34.7%** of crashes and `SPEED_LIMIT` for 64.4%.
12. **Dates:** `CRASH_DATE` is a number of milliseconds (the date at midnight UTC); `CRASH_TIME` is HHMM (e.g. 1730).
13. **Towns:** `CITY_TOWN_NAME` has 350 different names in capitals (MA has 351 cities and towns; which one is
    missing is a Stage MA-2 check). `LCLTY_NAME` (Boston neighborhoods, villages) is filled for only 1.5%.
    `CNTY_NAME` has all 14 counties.
14. **Privacy:** `STREET_NUMB` (a house number, 42.8% filled) will not be shown on the site; street names
    (`RDWY`) are fine, like PA.
15. **Boston has few crashes per person in this data** (found in Stage MA-5): 2019–2023, 23,405 crashes, about
    6.9 a year per 1,000 people, against about 18.1 for the whole state. The data doesn't say why, so the site
    makes no claim about it. The Boston tour compares shares of deadly crashes instead, not crashes per person.

## How MA fields match PA fields

| PA field (crashes.parquet) | MA column(s) | Match |
|---|---|---|
| crn | CRASH_NUMB | yes (unique) |
| year | YEAR | yes |
| month, day_of_week | CRASH_DATE | yes, worked out from the date |
| hour | CRASH_TIME (HHMM) | yes |
| county | CNTY_NAME | yes (14 counties) |
| municipality | CITY_TOWN_NAME | yes (cities and towns) |
| urban_rural | URBAN_TYPE | partial: it describes the road's area, with unexplained codes (surprise 10) **(check)** |
| severity | CRASH_SEVERITY_DESCR + MAX_INJR_SVRTY_CL | partial: wording changed in 2019 (surprise 5) |
| fatal_count | NUMB_FATAL_INJR | yes |
| serious / minor / possible / unknown injury counts | — | **no**: only NUMB_NONFATAL_INJR (total) |
| vehicle_count | NUMB_VEHC | yes |
| illumination | AMBNT_LIGHT_DESCR | yes |
| weather1, weather2 | WEATH_COND_DESCR | yes, split at "/" |
| road_condition | ROAD_SURF_COND_DESCR | yes |
| collision_type | MANR_COLL_DESCR | yes |
| intersect_type, intersection | RDWY_JNCT_TYPE_DESCR | yes |
| lat, lon | LAT, LON | yes |
| street | RDWY | yes |
| hit_run | HIT_RUN_DESCR | yes |
| work_zone | WORK_ZONE_RELD_DESCR | yes |
| school_bus | SCHL_BUS_RELD_DESCR | yes |
| pedestrian, bicycle, vulnerable_road_user | NON_MTRST_TYPE_CL ("Pedestrian", "Bicyclist", …) | yes, read from the text |
| motorcycle, hvy_truck_related | VEHC_CONFIG_CL | likely, read from the text **(check)** |
| young_driver, mature_driver | AGE_DRVR_YNGST, AGE_DRVR_OLDEST (age bands like "16-17", "65-74") | likely **(check)** PA's age limits fit the bands |
| deer_related | FIRST_HRMF_EVENT_DESCR / MOST_HRMFL_EVT_CL ("Collision with animal - deer") | likely **(check)** |
| distracted | DRVR_DISTRACTED_CL | partial: filled for only 34.7% |
| wet_road, icy_road, snow_slush_road | ROAD_SURF_COND_DESCR | yes |
| interstate | F_F_CLASS = "Interstate" | likely **(check)** |
| speeding, alcohol, drugs, aggressive, red light, stop sign, tailgating, lane departure, run-off-road, overturned | DRVR_CNTRB_CIRC_CL / MOST_HRMFL_EVT_CL texts | unknown until we see the dictionary's value list **(check)** |
| unbelted, cell_phone, unlicensed, fatigue, turnpike, school_zone, curved_road, local_road_only | — | **no** column found at crash level |

Filters with "no" above will be hidden for Massachusetts (Stage MA-4).
