# Data notes (Stage 1)

What's really inside PennDOT's crash files, checked against the data dictionary
(`docs/Crash_Data_Dictionary_2026.pdf`, version "06-26").
Rebuild the raw facts any time with: `python -m pipeline.inspect_raw`

Meanings below come **only** from the dictionary. Where the dictionary and the data disagree,
or the dictionary says nothing, it's listed under **Surprises**.

## What we have

| File | Table (dictionary name) | Rows | Columns | Encoding |
|---|---|---:|---:|---|
| CRASH_2024.csv | CRASH | 110,934 | 102 | UTF-8 |
| FLAGS_2024.csv | FLAG | 110,934 | 134 | UTF-8 |
| ROADWAY_2024.csv | ROADWAY | 174,323 | 13 | UTF-8 |
| VEHICLE_2024.csv | VEHICLE | 197,736 | 42 | UTF-8 |
| PERSON_2024.csv | PERSON | 244,467 | 23 | UTF-8 |
| CYCLE_2024.csv | CYCLE | 3,433 | 21 | UTF-8 |
| COMMVEH_2024.csv | COMMERCIAL | 8,736 | 32 | UTF-8 |
| TRAILVEH_2024.csv | TRAILER | 5,181 | 8 | UTF-8 |

All from one zip: `Statewide_2024.zip` (24 MB zipped, 197 MB unzipped), dated 2026-06-05.

- **Years:** Stage 1 looked at 2024 only; see "All 20 years" below for the rest.
- **Counties:** all 67 Pennsylvania counties (it's the statewide file).
- **To cover everything:** PennDOT has statewide zips for **2006–2025**. We still need the other 19
  (`Statewide_2006.zip` … `Statewide_2025.zip`, about 24–26 MB each, ~475 MB total), from
  `https://gis.penndot.pa.gov/gishub/crashZip/Statewide/Statewide_<YEAR>.zip`. No 2026 file exists yet,
  and nothing before 2006. As we agreed, we download them after Stage 2 works with 2024.
  We can't yet tell whether older years use different file or column names; we'll check when they arrive.

## All 20 years (added after Stage 2)

All statewide zips for **2006–2025** are now in `data/raw/` (491 MB zipped). Checked:
- Every year has the same 8 file names (`<TABLE>_<YEAR>.csv`), and CRASH, FLAGS and ROADWAY have exactly the
  same columns as 2024 (102, 134 and 13). PennDOT seems to republish old years in today's format.
- All files are UTF-8. Each file only holds its own year's crashes (`CRASH_YEAR` = the file's year).
- No CRN appears in two years. Every code in the data is in the dictionary.
- **Missing locations are much worse in old years:** 2006 = 15.0% (19,367 crashes), 2007 = 3.5%, 2008 = 2.5%,
  then about 1% or less. Maps of 2006 will look emptier than they really were; the About page must say so.
  About 1,000 per year have only the old "DD MM:SS" coordinate columns; we don't use those, because we don't know
  why PennDOT left the decimal ones blank. (Possible later improvement, ask PennDOT first.)
- Totals per year and the comparison with PennDOT's booklets are in `docs/DATA_QUALITY.md`: deaths match
  every year (2013 and 2023 are 1 lower than the booklet), crashes are 0.1–1.1% higher than the booklets.

## How the tables connect

```
CRASH ──1:1── FLAG                      (by CRN)
CRASH ──1:many── ROADWAY                (by CRN; one row per road at the crash spot)
CRASH ──1:many── VEHICLE                (by CRN; one row per "unit": vehicle or non-motorist)
VEHICLE ──1:many── PERSON               (by CRN + UNIT_NUM)
VEHICLE ──1:1── CYCLE / COMMVEH         (by CRN + UNIT_NUM; motorcycles / commercial vehicles only)
VEHICLE ──1:up to 3── TRAILVEH          (by CRN + UNIT_NUM)
```

Checked on 2024: every CRASH CRN is in FLAGS and vice versa; every ROADWAY CRN is in CRASH;
every PERSON row matches a VEHICLE row by CRN + UNIT_NUM. CRN is unique in CRASH and FLAGS.

## Privacy: columns we will never publish

The public files have no names, but some columns describe people or businesses. The site will
only use crash-level facts (CRASH, FLAG, and street names from ROADWAY). We will **not** put these on the site:
- COMMVEH: carrier name, street address, city, ZIP, phone, USDOT / PUC / ICC numbers
- VEHICLE: `PARTIAL_VIN`, `MAKE_CD`, `MODEL_YR`, `VEH_COLOR_CD`, `VEH_REG_STATE`
- TRAILVEH: `TRAILER_PARTIAL_VIN`, `TRL_VEH_TAG_NUM`
- PERSON: everything (age, sex, seat, license state, injuries per person)
- CRASH: `POLICE_AGCY` (which police department) is fine to publish, but not needed.

## Surprises (read these first)

1. **No day of the month.** CRASH has year, month, day of week (`DAY_OF_WEEK`) and time, but no date.
   So a crash card can say "a Sunday in March 2024, around 5 PM", not "March 3". (This changes decision 20.)
2. **File and table names differ from the dictionary:** the dictionary says FLAG, COMMERCIAL and TRAILER;
   the files are `FLAGS_2024.csv`, `COMMVEH_2024.csv`, `TRAILVEH_2024.csv`. The dictionary lists the
   work-zone columns (`WORK_ZONE_*`, `WZ_*`, `WORKERS_PRES`) under COMMVEH, but they're in the CRASH file.
3. **CRN doesn't tell you the year.** 4,239 crashes in the 2024 file have CRNs starting with 2025, 2026
   or 2023. Always use `CRASH_YEAR`.
4. **Codes are written inconsistently.** The dictionary writes codes with a leading zero ("01 - Dry"),
   but the data often doesn't (`ROAD_CONDITION = 1`). Some columns mix both: `HOUR_OF_DAY` has
   "0" *and* "00", `WEATHER1` has "3" *and* "03". Some numbers have a decimal: `RELATION_TO_ROAD = 1.0`,
   `INJ_SEVERITY = 4.0`, and the flags `HORSE_BUGGY` and `LIMIT_70MPH` are "0.0"/"1.0".
   **Fix in Stage 2:** compare codes as whole numbers.
5. **Municipality codes lose their leading zero** for counties 01–09 (`2301` = `02301` Pittsburgh City).
   After adding the zero back, all 2,400 codes in the data match the dictionary's list (2,584 names).
6. **`HOUR_OF_DAY = 99`** in 208 crashes (and 1 is blank). The dictionary only allows 00–23 and
   doesn't say what 99 means. ❓ *Needs your OK:* treat 99 as "Unknown hour".
7. **Locations:** 167 crashes (0.15%) are missing `DEC_LATITUDE` or `DEC_LONGITUDE`. Two more sit at exactly
   39.0, -75.0, a round-number point outside Pennsylvania, so it's probably a placeholder.
   (The older text columns `LATITUDE`/`LONGITUDE` use a "DD MM:SS.ddd" format and are missing for 102.)
8. **Yes/No columns aren't written the way the dictionary says.** For example `INTERSECTION_RELATED`,
   `TFC_DETOUR_IND` and `WZ_*` are documented as "1=Y, 0=N" but contain `Y`/`N`/`U`.
   `LANE_CLOSED` is documented as Y/N but contains 0, 1, 2, 9. We don't plan to use these.
9. **Urban/rural:** one part of the dictionary says `URBAN_RURAL` is 1=Rural, 2=Urbanized, 3=Urban; the code
   table says 1=Rural, 2=Urban. The data only has 1 and 2, and they line up exactly with the `RURAL` and
   `URBAN` flags, so 1 = Rural and 2 = Urban.
10. **Severity has two "unknown" levels:** `MAX_SEVERITY_LEVEL` 8 = "Injury – Unknown Severity" (9,566 crashes)
    and 9 = "Unknown if Injured" (3,519). These aren't no-injury crashes and need their own label.
11. **Counts agree where they should:** `FATAL_COUNT > 0`, the `FATAL` flag and `MAX_SEVERITY_LEVEL = 1` all
    give 1,060 fatal crashes. `INJURY_COUNT` and `TOT_INJ_COUNT` disagree in only 2 crashes.
12. **"Aggressive driving" is very broad.** The `AGGRESSIVE_DRIVING` flag is on for 56% of crashes, because the
    dictionary counts any one of 16 actions (including speeding, tailgating, careless turns). `NHTSA_AGG_DRIVING`
    (2 or more actions) is 5.5%. A guided tour must explain this, or it would mislead people.
13. **ROADWAY rows per crash:** 1 to 10 (69,074 crashes have 1). `RDWY_SEQ_NUM` starts at **3**, not 1, for
    all but one crash; the dictionary doesn't explain why. The road's county differs from the crash county
    in 561 rows, which the dictionary says can happen.
14. **57 crashes have no PERSON rows** (`PERSON_COUNT = 0`).
15. **Definitions changed over the years** (matters when we add older data): pedestrian definition changed
    Oct 2025; drug flags May 2022; EV fuel codes only exist from 2018; several codes "expired" on
    1-1-2018, 1-1-2020 or 1-1-2022 (e.g. `INTERSECT_TYPE` 04, `ROAD_CONDITION` 22, `COLLISION_TYPE` 9).
16. **Nearly empty columns** (≥99% blank): `EST_HRS_CLOSED` (100%), `CONS_ZONE_SPD_LIM`, `RDWY_SURF_TYPE_CD`,
    `SPEC_JURIS_CD` (fatal crashes only), and all work-zone detail columns. `WEATHER2` is 49% blank
    (only filled when there's a second weather condition).

## CRASH — one row per crash (110,934)

Key: `CRN`. Missing values are 0% unless noted.

| Column | Meaning (from dictionary) | Notes |
|---|---|---|
| CRN | Crash Record Number, unique crash ID | |
| CRASH_YEAR, CRASH_MONTH | Year and month of the crash | month 1–12 |
| DAY_OF_WEEK | Day of week code | 1=Sunday … 7=Saturday |
| HOUR_OF_DAY | Hour of the crash | 00–23; also 99 (see surprise 6) |
| TIME_OF_DAY | Time of the crash, HHMM | |
| ARRIVAL_TM, DISPATCH_TM | Time police arrived / were dispatched, HHMM | 0.3% blank |
| ROADWAY_CLEARED | Time roadway reopened, HHMM or 9999 | 51% blank |
| EST_HRS_CLOSED | Estimated hours roadway closed | 100% blank |
| COUNTY | County code 01–67 | see code table |
| MUNICIPALITY | Municipality code (5 digits) | leading zero dropped |
| DISTRICT | PennDOT engineering district (from county) | 1–12, no 7 |
| POLICE_AGCY | Reporting police agency code | not needed |
| URBAN_RURAL | 1=Rural, 2=Urban | see surprise 9 |
| DEC_LATITUDE, DEC_LONGITUDE | Location in decimal degrees | 0.1% blank |
| LATITUDE, LONGITUDE | Location as "DD MM:SS.ddd" text | we use the DEC_ ones |
| MAX_SEVERITY_LEVEL | Worst injury in the crash | 0 no injury, 1 fatal, 2 susp. serious, 3 susp. minor, 4 possible, 5 died prior to crash, 8 injury unknown severity, 9 unknown if injured |
| FATAL_COUNT | People killed | |
| SUSP_SERIOUS_INJ_COUNT, SUSP_MINOR_INJ_COUNT, POSSIBLE_INJ_COUNT | People with each injury level | |
| INJURY_COUNT, TOT_INJ_COUNT | All injuries (TOT_ excludes fatal) | |
| UNK_INJ_DEG_COUNT, UNK_INJ_PER_COUNT | Injured, severity unknown / unknown if injured | |
| PERSON_COUNT, VEHICLE_COUNT, TOTAL_UNITS | People / motor vehicles / vehicles + non-motorists | |
| AUTOMOBILE_, SUV_, VAN_, SMALL_TRUCK_, HEAVY_TRUCK_, BUS_, COMM_VEH_, MOTORCYCLE_, BICYCLE_, HORSE_BUGGY_, PED_, NONMOTR_, VULNERABLE_ROAD_USER_COUNT | How many of each were involved | |
| *_DEATH_COUNT, *_SUSP_SERIOUS_INJ_COUNT (BELTED, UNB, CHLDPAS, BICYCLE, MCYCLE, PED, NONMOTR, VULNERABLE_ROAD_USER) | Deaths / serious injuries for each group | CHLDPAS = child passengers under 8 |
| UNBELTED_OCC_COUNT | Unbelted occupants | |
| DRIVER_COUNT_16YR … _20YR, _50_64YR, _65_74YR, _75PLUS | Drivers of each age | |
| COLLISION_TYPE | Collision category | 0 non-collision, 1 rear-end, 2 head-on, 3 backing, 4 angle, 5 sideswipe same dir., 6 sideswipe opposite dir., 7 hit fixed object, 8 hit non-motorist, 98 other, 99 unknown |
| ILLUMINATION | Lighting | 1 daylight, 2 dark–no streetlights, 3 dark–streetlights, 4 dusk, 5 dawn, 6 dark–unknown lighting, 8 other, 9 unknown |
| WEATHER1, WEATHER2 | First / second weather condition | 01 blowing sand/soil/dirt, 02 blowing snow, 03 clear, 04 cloudy, 05 fog/smog/smoke, 06 freezing rain/drizzle, 07 rain, 08 severe crosswinds, 09 sleet/hail, 10 snow, 11 smog or smoke, 98 other, 99 unknown |
| ROAD_CONDITION | Road surface condition | 01 dry, 02 ice/frost, 03 mud/dirt/gravel, 04 oil, 05 sand, 06 slush, 07 snow, 08 water, 09 wet, 22 (expired), 98 other, 99 unknown |
| INTERSECT_TYPE | Intersection type | 00 mid-block, 01 four-way, 02 T, 03 Y, 05 multi-leg, 06 ramp end, 07 ramp begin, 08 crossover, 09 railroad crossing, 10 other, 11 L, 12 traffic circle, 13 roundabout, 99 unknown |
| INTERSECTION_RELATED | Mid-block crash related to a nearby intersection | Y/N, 34% blank |
| RELATION_TO_ROAD | Where relative to the road | 1 on roadway, 2 shoulder, 3 median, 4 roadside, 5 outside trafficway, 6 parking lane, 7 gore, 9 unknown |
| LOCATION_TYPE | Special location | 0 n/a, 1 underpass, 2 ramp, 3 bridge, 4 tunnel, 5 toll booth, 6 crossover, 7 driveway/parking lot, 8 ramp and bridge, 99 unknown |
| TCD_TYPE, TCD_FUNC_CD | Traffic control device, and whether it worked | |
| LANE_CLOSED, LN_CLOSE_DIR, TFC_DETOUR_IND, NTFY_HIWY_MAINT | Lane closure / detour / highway maintenance notified | see surprise 8 |
| SCH_BUS_IND, SCH_ZONE_IND, SECONDARY_CRASH | School bus / school zone / caused partly by an earlier crash | Y/N |
| WORK_ZONE_IND, WORK_ZONE_LOC, WORK_ZONE_TYPE, WORKERS_PRES, WZ_* | Work zone details | details 99% blank |
| CONS_ZONE_SPD_LIM | Construction-zone speed limit | 99% blank |
| RDWY_SURF_TYPE_CD, SPEC_JURIS_CD | Road surface type / special jurisdiction | fatal crashes only |

## FLAG (file FLAGS) — one row per crash, 133 yes/no flags

Every flag is 0 = no, 1 = yes, and means "**at least one** …" unless it describes the place.
Percent of 2024 crashes in brackets for the ones we plan to use.

- **Severity:** FATAL (1.0%), FATAL_OR_SUSP_SERIOUS_INJ (4.6%), SUSPECTED_SERIOUS_INJURY, SUSPECTED_MINOR_INJURY, POSSIBLE_INJURY, INJURY, INJURY_OR_FATAL, PROPERTY_DAMAGE_ONLY (52%)
- **Impairment:** ALCOHOL_RELATED (7.0%), DRINKING_DRIVER, MC_DRINKING_DRIVER, UNDERAGE_DRNK_DRV, IMPAIRED_DRIVER (8.3%), IMPAIRED_NONMOTORIST, DRUG_RELATED, DRUGGED_DRIVER, ILLEGAL_DRUG_RELATED, MARIJUANA_RELATED, MARIJUANA_DRUGGED_DRIVER, OPIOID_RELATED
- **Driver actions:** SPEEDING (3.2%), SPEEDING_RELATED (21%, includes "too fast for conditions"), DISTRACTED (9.0%), CELL_PHONE, AGGRESSIVE_DRIVING (see surprise 12), NHTSA_AGG_DRIVING, TAILGATING, RUNNING_RED_LT, RUNNING_STOP_SIGN, NO_CLEARANCE, CURVE_DVR_ERROR, FATIGUE_ASLEEP, UNLICENSED, HIT_RUN, LEFT_TURN, LANE_DEPARTURE, CROSS_MEDIAN, CROSSING_MEDIAN_REPORTED, WRONG_WAY_EXPRESSWAYS_ONLY
- **Who was involved:** PEDESTRIAN (2.7%), BICYCLE, VULNERABLE_ROAD_USER, VULNERABLE_ROAD_USER_FATAL, MOTORCYCLE (3.0%), COMM_VEHICLE, HVY_TRUCK_RELATED, HAZARDOUS_TRUCK, SCHOOL_BUS, SCHOOL_BUS_RELATED, SCHOOL_BUS_UNIT, CHILD_PASSENGER (under 12), EV, ATV, ATV_ROUTE, SNOWMOBILE, HORSE_BUGGY, TRAIN, TROLLEY, TRAIN_TROLLEY, PHANTOM_VEHICLE, UNBELTED (9.5%)
- **Driver ages:** YOUNG_DRIVER (16–20, 18%), DRIVER_16YR … DRIVER_20YR, MATURE_DRIVER ("over the age of 65", 20%), DRIVER_50_64YR, DRIVER_65_74YR, DRIVER_75PLUS
- **What was hit / crash type:** ANGLE_CRASH, REAR_END, HO_OPPDIR_SDSWP (head-on / opposite sideswipe), SINGLE_VEHICLE, MULTIPLE_VEHICLE, SV_RUN_OFF_RD, OVERTURNED, FIRE_IN_VEHICLE, HIT_FIXED_OBJECT, HIT_TREE_SHRUB, HIT_POLE, HIT_UTILITY_POLE, HIT_GDRAIL, HIT_GDRAIL_END, HIT_BARRIER, HIT_TEMP_CONSTRUCTION_BARRIER, HIT_EMBANKMENT, HIT_BRIDGE, HIT_BRIDGE_OVERHEAD_STRUCTURE, HIT_PARKED_VEHICLE, HIT_ROADWAY_EQUIPMENT, HIT_TRAFFIC_ISLAND, HIT_DEER, DEER_RELATED (5.8%), SUDDEN_DEER, VEHICLE_FAILURE, VEHICLE_TOWED
- **Road and place:** INTERSECTION, NON_INTERSECTION, INTERSECTION_RELATED, SIGNALIZED_INT, UNSIGNALIZED_INT, STOP_CONTROLLED_INT, ROUNDABOUT, INTERSTATE (non-turnpike), TURNPIKE, OTHER_FREEWAY_EXPRESSWAY, STATE_ROAD, LOCAL_ROAD, LOCAL_ROAD_ONLY, FEDERAL_AID_ROUTE, CORE_NETWORK, RAMP, RAMP_SEGMENT, RAMP_TERMINAL, SPEED_CHANGE_LANE, SHLDR_RELATED, CURVED_ROAD, LIMIT_65MPH, LIMIT_70MPH, URBAN, RURAL, SCHOOL_ZONE, WORK_ZONE (1.1%)
- **Conditions:** ILLUMINATION_DARK, WET_ROAD, ICY_ROAD, SNOW_SLUSH_ROAD
- **Traffic backups:** BACKUP_PRIOR, BACKUP_NONRECURRING, BACKUP_CONGESTION
- **Other:** PSP_REPORTED (investigated by State Police)

## ROADWAY — one row per road at the crash (174,323 rows, 110,934 crashes)

| Column | Meaning | Notes |
|---|---|---|
| CRN, RDWY_SEQ_NUM | Crash + road sequence number | starts at 3 (surprise 13) |
| STREET_NAME | Name of the roadway | 0.1% blank; e.g. "MAIN ST", "SR 0309 SH" |
| ROUTE, SEGMENT, OFFSET | State route number / segment / offset in feet | state roads only, 26–37% blank |
| COUNTY | Road's county (can differ from crash county) | no leading zero |
| ROAD_OWNER | 1 interstate (non-turnpike), 2 state highway, 3 county, 4 local, 5 turnpike E-W, 6 turnpike spur, 7 private, 9 other/unknown | |
| ACCESS_CTRL | 1 limited, 2 partial, 3 none | state roads only |
| SPEED_LIMIT, LANE_COUNT | Posted speed limit / travel lanes | 3.7% blank speed |
| RDWY_ORIENT | Direction: N, S, E, W, B, U | B isn't in the dictionary |
| RAMP | Interchange ramp, 0/1 | |

## VEHICLE — one row per unit (197,736)

A "unit" is a motor vehicle **or** a non-motorist (pedestrian, bicyclist, etc.). Key: `CRN` + `UNIT_NUM`.
Columns: `UNIT_TYPE` (1 in transport, 2/3 parked, 5 hit-and-run, 6 disabled, 21 train, 30 non-motorist,
33 personal delivery device, 51 phantom), `VEH_TYPE` (motor vehicle and non-motorist types, e.g. 01 automobile,
02 motorcycle, 06 SUV, 20 bicycle, 31 pedestrian), `BODY_TYPE`, `VINA_BODY_TYPE_CD`, `VIN_ENG_FUEL_CD` (from 2018),
`VEH_MOVEMENT`, `VEH_POSITION`, `VEH_ROLE_CD` (striking/struck), `IMPACT_POINT`, `PRIN_IMP_PT` (fatal only),
`DAMAGE_IND`, `TOW_IND`, `TRAVEL_DIRECTION`, `TRAVEL_SPD` (999 = unknown, 27% of units), `GRADE`, `RDWY_ALIGNMENT`,
`SPECIAL_USAGE`, `EMERG_VEH_USE_CD`, `COMM_VEH_IND`, `HAZMAT_IND`, `INS_IND`, `OWNER_DRIVER`, `DVR_PRES_IND`,
`PEOPLE_IN_UNIT`, `TRL_VEH_CNT`, `UNDER_RIDE_IND`, `AVOID_MAN_CD` (fatal only), non-motorist details `NM_*`
(97.5% blank, only for non-motorists), and identifying details we won't publish (`PARTIAL_VIN`, `MAKE_CD`,
`MODEL_YR`, `VEH_COLOR_CD`, `VEH_REG_STATE`).

## PERSON — one row per person (244,467)

Key: `CRN` + `UNIT_NUM` + `PERSON_NUM`. Columns: `PERSON_TYPE` (1 driver, 2 passenger, 4/5 non-motorist, 7 pedestrian),
`INJ_SEVERITY` (same scale as MAX_SEVERITY_LEVEL), `AGE` (1 = under 1, 98 = 98+, 99 = unknown; 2.6% unknown), `SEX`,
`SEAT_POSITION`, `RESTRAINT_HELMET`, `AIRBAG1–4`, `AIRBAG_PADS`, `EJECTION_IND`, `EJECT_PATH_CD`, `EXTRIC_IND`,
`TRANSPORTED`, `TRANSPORTED_BY`, `DVR_PED_CONDITION`, `DVR_LIC_STATE`, `NON_MOTORIST`, `VULNERABLE_ROAD_USER`.
We don't need this table for the map (CRASH already has the counts), and we won't publish it.

## CYCLE — motorcycle details (3,433)

Key: `CRN` + `UNIT_NUM`. Driver (`MC_DVR_*`) and passenger (`MC_PAS_*`) safety gear: helmet worn, helmet
certified, helmet type, eye protection, long sleeves, long pants, boots; plus `MC_DVR_EDC_IND` (safety training),
`MC_ENGINE_SIZE`, `MC_PASSNGR_IND`, `MC_BAG_IND`, `MC_TRAIL_IND`. Values are Y/N/U (the dictionary says 1/0).

## COMMVEH — commercial vehicle details (8,736)

Key: `CRN` + `UNIT_NUM`. Axles, cargo body type, GVWR, hazmat codes and release flags, oversize/permitted load,
special sizing, carrier type, vehicle configuration, and the carrier's name, address and phone (won't publish).

## TRAILVEH — trailers (5,181)

Key: `CRN` + `UNIT_NUM` + `TRL_SEQ_NUM`. Trailer type, registration state/year, and partial VIN and tag
number (won't publish).

## Lookup lists in the dictionary

- County codes 01–67, municipality codes (2,584), police agency codes, state codes, vehicle make codes,
  and code tables for every "See Column Code" column. Stage 2's `codes.py` will copy the ones we use.

## Borders and population (added in Stage 6)

- Source: U.S. Census Bureau 2020 "cartographic boundary" files (simplified for 1:500,000 maps) and the
  2020-2024 population estimates file. Population is `ESTIMATESBASE2020`: the April 2020 census count,
  adjusted for later border fixes. Pennsylvania adds up to 13,002,909.
- PennDOT numbers counties alphabetically 1-67 but puts **Philadelphia last (67)**; the Census uses its own
  codes. So counties are matched by name, never by number.
- Towns are matched by county + name, ignoring spaces, punctuation and the type word ("Oil City" = "Oil City city",
  "Black Lick" = "Blacklick"). The type word only breaks ties (Milford Borough vs Milford Township in Pike County).
- PennDOT's dictionary misspells 10 boroughs ("EdinBorough Borough" for Edinboro); the site shows the Census spelling.
- Philadelphia is a city and a county at once, so its population is the county's.
- 8 small boroughs in PennDOT's list (e.g. Wyomissing Hills) aren't in the 2024 Census list; none has a crash in 2006-2025.
- 3 towns have two PennDOT codes each (e.g. Lower Macungie 39104 and 39203); the crash data only ever uses one of them.
