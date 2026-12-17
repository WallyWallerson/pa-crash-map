"""Code -> label lookups, copied from PennDOT's Crash Data Dictionary (version 06-26).

Only codes that appear in the dictionary are here. Codes the dictionary marks "(Expired ...)" are kept,
because older years of data still use them. The one thing NOT from the dictionary is SEVERITY_PLAIN:
everyday words we agreed to show next to the official term (decision 21).
"""

import csv
from pathlib import Path


def code_int(value) -> int | None:
    """Turn a code as PennDOT writes it ("03", "3", "3.0", 3, blank) into a whole number, or None if blank."""
    if value is None:
        return None
    text = str(value).strip()
    if text == "":
        return None
    try:
        return int(float(text))  # float() first so "3.0" works; int("3.0") would fail
    except ValueError:
        return None  # not a number at all, e.g. "U"


def label(table: dict[int, str], value) -> str | None:
    """Look up a code in one of the tables below. Returns None if blank or not in the dictionary."""
    code = code_int(value)
    return None if code is None else table.get(code)


DAY_OF_WEEK = {1: "Sunday", 2: "Monday", 3: "Tuesday", 4: "Wednesday", 5: "Thursday",
               6: "Friday", 7: "Saturday", 9: "Unknown"}

# MAX_SEVERITY_LEVEL: worst injury in the crash.
SEVERITY = {
    0: "Property Damage Only",
    1: "Fatal",
    2: "Suspected Serious Injury",
    3: "Suspected Minor Injury",
    4: "Possible Injury",
    5: "Died Prior to Crash",
    8: "Injury - Unknown Severity",
    9: "Unknown if Injured",
}
SEVERITY_PLAIN = {  # our everyday words (decision 21), always shown with the official term above
    0: "No one was hurt",
    1: "Someone was killed",
    2: "Someone was seriously hurt",
    3: "Someone had a minor injury",
    4: "Someone may have been hurt",
    5: "Someone died before the crash",
    8: "Someone was hurt, how badly is unknown",
    9: "Unknown if anyone was hurt",
}

ILLUMINATION = {1: "Daylight", 2: "Dark - no streetlights", 3: "Dark - streetlights", 4: "Dusk",
                5: "Dawn", 6: "Dark - unknown roadway lighting", 8: "Other", 9: "Unknown"}

# WEATHER1 and WEATHER2 use the same list.
WEATHER = {1: "Blowing Sand, Soil, Dirt", 2: "Blowing Snow", 3: "Clear", 4: "Cloudy", 5: "Fog, Smog, Smoke",
           6: "Freezing Rain or Freezing Drizzle", 7: "Rain", 8: "Severe Crosswinds", 9: "Sleet or Hail",
           10: "Snow", 11: "Smog or Smoke", 98: "Other", 99: "Unknown"}

ROAD_CONDITION = {1: "Dry", 2: "Ice/Frost", 3: "Mud, Dirt, Gravel", 4: "Oil", 5: "Sand", 6: "Slush", 7: "Snow",
                  8: "Water (Standing or Moving)", 9: "Wet", 22: "Mud, Sand, Dirt, Oil (Expired 1-1-20)",
                  98: "Other", 99: "Unknown"}

COLLISION_TYPE = {0: "Non-collision", 1: "Rear-end", 2: "Head-on", 3: "Backing", 4: "Angle",
                  5: "Sideswipe (same dir.)", 6: "Sideswipe (Opposite dir.)", 7: "Hit Fixed Object",
                  8: "Hit Non-Motorist", 9: "Other/Unknown (Expired)", 98: "Other", 99: "Unknown"}

INTERSECT_TYPE = {0: "Mid-block", 1: "Four-way intersection", 2: '"T" intersection', 3: '"Y" intersection',
                  4: "Traffic Circle/Roundabout (EXPIRED 1/1/18)", 5: "Multi-leg intersection", 6: "Ramp End",
                  7: "Ramp Begin", 8: "Crossover", 9: "Railroad crossing", 10: "Other", 11: '"L" Intersection',
                  12: "Traffic Circle", 13: "Roundabout", 99: "Unknown"}

# The code table says 1 = Rural, 2 = Urban (another page says 2 = Urbanized, 3 = Urban; the data only has 1 and 2,
# and they match the RURAL / URBAN flags exactly, see docs/DATA_NOTES.md surprise 9).
URBAN_RURAL = {1: "Rural", 2: "Urban"}

COUNTY = {
    1: "Adams", 2: "Allegheny", 3: "Armstrong", 4: "Beaver", 5: "Bedford", 6: "Berks", 7: "Blair",
    8: "Bradford", 9: "Bucks", 10: "Butler", 11: "Cambria", 12: "Cameron", 13: "Carbon", 14: "Centre",
    15: "Chester", 16: "Clarion", 17: "Clearfield", 18: "Clinton", 19: "Columbia", 20: "Crawford",
    21: "Cumberland", 22: "Dauphin", 23: "Delaware", 24: "Elk", 25: "Erie", 26: "Fayette", 27: "Forest",
    28: "Franklin", 29: "Fulton", 30: "Greene", 31: "Huntingdon", 32: "Indiana", 33: "Jefferson",
    34: "Juniata", 35: "Lackawanna", 36: "Lancaster", 37: "Lawrence", 38: "Lebanon", 39: "Lehigh",
    40: "Luzerne", 41: "Lycoming", 42: "McKean", 43: "Mercer", 44: "Mifflin", 45: "Monroe",
    46: "Montgomery", 47: "Montour", 48: "Northampton", 49: "Northumberland", 50: "Perry", 51: "Pike",
    52: "Potter", 53: "Schuylkill", 54: "Snyder", 55: "Somerset", 56: "Sullivan", 57: "Susquehanna",
    58: "Tioga", 59: "Union", 60: "Venango", 61: "Warren", 62: "Washington", 63: "Wayne",
    64: "Westmoreland", 65: "Wyoming", 66: "York", 67: "Philadelphia",
}


def _load_municipalities() -> dict[int, str]:
    # Made by pipeline/extract_municipalities.py from the dictionary. Codes are 5 digits, e.g. 02301.
    path = Path(__file__).with_name("municipalities.csv")
    with path.open(encoding="utf-8") as f:
        return {int(row["code"]): row["name"] for row in csv.DictReader(f)}


MUNICIPALITY = _load_municipalities()

# The yes/no flags we keep (from the FLAG table), with the dictionary's description.
FLAGS = {
    "ALCOHOL_RELATED": "At least one driver or non-motorist with reported or suspected alcohol use",
    "DRUG_RELATED": "A driver or non-motorist had drug use reported, suspected, or a positive drug test (definition changed May 2022)",
    "IMPAIRED_DRIVER": "At least one driver was impaired by drugs or alcohol",
    "SPEEDING": "At least one vehicle was speeding",
    "SPEEDING_RELATED": "At least one vehicle was speeding, racing or driving too fast for conditions",
    "AGGRESSIVE_DRIVING": "At least one aggressive driver action (any 1 of 16 actions, including speeding)",
    "NHTSA_AGG_DRIVING": "Meets the NHTSA definition of aggressive driving (2 or more aggressive actions)",
    "DISTRACTED": "At least one driver action indicating a distraction",
    "CELL_PHONE": "Driver using cell phone (hand held or hands free)",
    "FATIGUE_ASLEEP": "At least one driver with a condition listed fatigued or asleep",
    "RUNNING_RED_LT": "At least one driver ran a red light",
    "RUNNING_STOP_SIGN": "At least one driver ran a stop sign",
    "TAILGATING": "At least one driver was tailgating or following too closely",
    "HIT_RUN": "At least one hit and run unit",
    "UNLICENSED": "At least one unlicensed driver",
    "UNBELTED": "Anyone in the crash unbelted (applicable vehicles only)",
    "YOUNG_DRIVER": "At least one driver age 16-20",
    "MATURE_DRIVER": "At least one driver over the age of 65",
    "PEDESTRIAN": "At least one pedestrian (definition changed Oct 2025)",
    "BICYCLE": "A bicycle was involved",
    "VULNERABLE_ROAD_USER": "At least one vulnerable road user (pedestrian, bicyclist, other pedalcyclist, personal conveyance)",
    "MOTORCYCLE": "At least one motorcycle",
    "HVY_TRUCK_RELATED": "At least one heavy truck was involved",
    "SCHOOL_BUS": "At least one school bus",
    "DEER_RELATED": "Deer struck or deer in roadway",
    "WORK_ZONE": "Work zone",
    "SCHOOL_ZONE": "The crash took place in a school zone",
    "INTERSECTION": "Crash took place at an intersection",
    "INTERSTATE": "Crash took place on a non-turnpike interstate",
    "TURNPIKE": "Crash took place on the Turnpike or a Turnpike spur",
    "LOCAL_ROAD_ONLY": "The crash involved only local roadway",
    "CURVED_ROAD": "Curve in road",
    "WET_ROAD": "Wet road",
    "ICY_ROAD": "Icy road",
    "SNOW_SLUSH_ROAD": "Snow or slush covered road",
    "LANE_DEPARTURE": "At least one vehicle departed its lane of travel",
    "SV_RUN_OFF_RD": "Single vehicle ran off the road",
    "HO_OPPDIR_SDSWP": "Head-on or opposite direction sideswipe",
    "OVERTURNED": "At least one overturned vehicle",
}
