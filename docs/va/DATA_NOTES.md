# Virginia data notes

**Permission: no written yes from VDOT.** The data is on VDOT's open portal (https://www.virginiaroads.org/), free and without an account. But the
license text of the ArcGIS items says: "VDOT's digital data files are for use in performing the official business of the
Commonwealth of Virginia. VDOT Divisions set all policy on the allowable uses of this data". The owner knew this
and decided on 21 Dec 2026 to publish (decision 109).

- **Source:** two ArcGIS services of the Virginia Department of Transportation (VDOT). The reports come from the police (form FR300) and
  belong to the Virginia Department of Motor Vehicles.
  - 2009-2016: `CrashData/FeatureServer/0`, written in words ("1. Rear End"). Its description says "2008 - current", but it holds only these years.
  - 2017-2026: `Full_Crash/FeatureServer/0`, written in codes ("1").
  - Neither has all years, and they don't overlap, so the site joins them. This is the longest complete set: 18 years.
- **Downloaded:** 21 Dec 2026, 2,158,639 crashes. Every year matches the server's own count, and no crash number repeats.
- **2026 stops at September 30.** Its months are about as full as 2025's, so it is shown, marked preliminary, and rates count 75% of the year.
- **Not downloaded:** `CrashData_Details` (ages and genders), `LOCAL_CASE_CD` (police case number) and the crash diagram page.
- **Dictionary:** "VDOT Crash Data Dictionary", item `f6232c5428404c23924d8b9b48fc6f96` on arcgis.com.

## Breaks between years
- **July 1, 2025: a crash without injuries is only reported from $3,000 of damage. Before: $1,500** (Code of Virginia § 46.2-373).
  Crashes without injuries fell from 21,407 (July-September 2024) to 12,973 (July-September 2025). The site says so next to every total with 2025 or later, and
  the stories use 2020-2024.
- **Minor injuries rose at the same time.** C injuries went from 1,932 people in November 2024 to 3,501 in November 2025, already climbing from
  May. We don't know why. The site doesn't count them.
- **Serious injuries** (`A_PEOPLE`) fell from 13,116 people in 2009 to 8,643 in 2013, while B injuries doubled in 2012, when the police form
  was revised. So part of that drop can come from the form.
- **2009** has more drug, hit-and-run and school-zone crashes than any later year (drugs: 2.8%, then 1.3% and about 1%). We don't know why.
- 2016 to 2017, where the two services meet: no filter jumps.

## What the fields mean (VDOT's words)
- **People:** `K_PEOPLE` killed, `A_PEOPLE` severe injuries. Counted per person, like Pennsylvania.
- **Time:** `CRASH_MILITARY_TM` is a number, 1725 = 5:25 PM. **0 means midnight or unknown:** 47% of those crashes were in daylight in 2010-2015,
  against 1% of those at 0:01-0:59. So 0 counts as "no recorded hour" (6,893 crashes).
- **Node:** "The Node ID of the nearest intersection in the LRS" (LRS = VDOT's list of all roads). **Offset:** "The distance in feet
  from the crash to the nearest intersection in the LRS." **Intersection crash:** "A crash in which the first harmful event occurs within 250 feet
  of the center of an intersection or that was identified as intersection-related by the reporting officer."
  Hot spots use the node (`pipeline/hotspots_va.py`). Before 2015 fewer intersection crashes have one, so "all years" on a hot spot starts in 2017.
- **Young driver:** at least 15 and not yet 21. **Senior driver:** 65 or older. Pennsylvania's are 16-20 and over 65.
- **Heavy vehicle:** commercial trucks, buses and single-unit trucks. The button says "Truck or bus".
- **Alcohol:** any driver, bicyclist or pedestrian who had been drinking, also when not impaired.
- **Distracted** includes tiredness, so a drowsy crash can be in both.
- **Deer** is the collision type "Deer". VDOT's wider `ANIMAL` field (also other animals, and swerving for one) isn't used.
- **Curve** is `ROADWAY_ALIGNMENT` with "Curve" in it. On/off ramps are a separate value and don't count.
- **Street** is typed by the police and often holds a house number. `build_va.street_name` takes those out and keeps route numbers.

## Places
- Virginia's 38 cities are not inside a county. The site shows 95 counties and 38 cities next to each other, as `county`. Together they are the state.
- 189 towns are `municipality`. A town's crashes also count for its county, never twice in a total. VDOT's miles are added up the same way.
- A town in two counties: the map point decides, or without one the county where most of its people live.
- VDOT lists six places the Census doesn't have as towns: Columbia and St. Charles (no longer towns), Castlewood, Whaleyville, Clover and Holland (never, or
  no longer, towns). Their few crashes count for the county or city only. Two crashes have no county at all.
- 16,392 crashes (0.8%) have no map location, nearly all from 2009-2014.

## Miles driven
VDOT report 1206, "DVMT by Physical Jurisdiction, with Towns Combined into Counties", all roads, on https://data.virginia.gov/.
2019-2025 are used: older files are in a format (.xls) our tools can't read. Each year adds up to VDOT's own state total. In 2019, 64 miles a
day are listed under the old "Nansemond Maintenance Area" and are left out.
