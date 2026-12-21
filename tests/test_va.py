"""Virginia: the rules that turn VDOT's raw files into the site's (small made-up files, no downloads)."""

import json
from datetime import date

import duckdb
import pytest

from pipeline import build_va, download_va, hotspots_va, miles_va, places_va, summaries_va
from tests.test_ct_ny import write

# July 4, 2024 (a Thursday), midnight in Virginia = 4 AM in UTC
ROW = {f: "" for f in download_va.FIELDS} | {
    "DOCUMENT_NBR": "1", "CRASH_YEAR": "2024", "CRASH_DT": "1720065600000", "CRASH_MILITARY_TM": "1725", "CRASH_SEVERITY": "O", "K_PEOPLE": "0",
    "A_PEOPLE": "0", "VEH_COUNT": "2", "COLLISION_TYPE": "1", "WEATHER_CONDITION": "1", "LIGHT_CONDITION": "2", "ROADWAY_SURFACE_COND": "1",
    "ROADWAY_ALIGNMENT": "1", "WORK_ZONE_RELATED": "2", "SCHOOL_ZONE": "3", "SYSTEM": "2", "INTERSECTION_ANALYSIS": "1", "PHYSICAL_JURIS": "29",
    "JURIS_CODE": "29", "NODE": "5", "OFFSET": "100", "ROUTE_OR_STREET_NM": "MAIN ST", "RTE_NM": "R-VA   US00050EB", "lon": "-77.3", "lat": "38.85",
} | {column: "0" for name, (column, _, _) in build_va.FLAGS.items() if column.isupper() and "_NOT" in column or column in (
    "PED_NONPED", "BIKE_NONBIKE", "MOTOR_NONMOTOR", "LGTRUCK_NONLGTRUCK", "BELTED_UNBELTED", "DRUG_NODRUG", "AREA_TYPE")}
# the same crash the way VDOT wrote it until 2016
OLD = {"CRASH_SEVERITY": "PDO. Property Damage Only", "COLLISION_TYPE": "1. Rear End", "WEATHER_CONDITION": "1. No Adverse Condition (Clear/Cloudy)",
       "LIGHT_CONDITION": "2. Daylight", "ROADWAY_SURFACE_COND": "1. Dry", "ROADWAY_ALIGNMENT": "1. Straight - Level", "WORK_ZONE_RELATED": "2. No",
       "SCHOOL_ZONE": "3. No", "SYSTEM": " VDOT Primary", "INTERSECTION_ANALYSIS": "VDOT Intersection", "PHYSICAL_JURIS": "029. Fairfax County",
       "BELTED_UNBELTED": "Belted", "AREA_TYPE": "Rural", "PED_NONPED": "No"}


def build(tmp_path, *changes):
    write(tmp_path / "crashes_2024.csv.gz", [{**ROW, "DOCUMENT_NBR": str(i), **c} for i, c in enumerate(changes)], [*download_va.FIELDS, "lon", "lat"])
    build_va.build(tmp_path, tmp_path / "va.parquet", census=None)
    rel = duckdb.sql(f"select * from '{(tmp_path / 'va.parquet').as_posix()}' order by crn")
    return [dict(zip(rel.columns, r)) for r in rel.fetchall()]


def test_old_words_and_new_codes_give_the_same_crash(tmp_path):
    new, old = build(tmp_path, {}, OLD)
    assert {**new, "crn": ""} == {**old, "crn": ""}
    assert (new["month"], new["day_of_week"], new["hour"], new["county"], new["severity"]) == (7, 5, 17, "Fairfax County", "Property Damage Only")
    assert (new["interstate"], new["intersection"], new["work_zone"], new["urban"]) == (0, 1, 0, 0)


def test_time_zero_is_unknown_but_the_first_hour_is_not(tmp_path):
    zero, half_past = build(tmp_path, {"CRASH_MILITARY_TM": "0"}, {"CRASH_MILITARY_TM": "30"})
    assert (zero["hour"], half_past["hour"]) == (None, 0)


def test_cities_stand_next_to_counties_and_towns_are_towns(tmp_path):
    county, city, town, nowhere = build(tmp_path, {}, {"PHYSICAL_JURIS": "151"}, {"PHYSICAL_JURIS": "235"}, {"PHYSICAL_JURIS": "999"})
    assert [(r["county"], r["municipality"]) for r in (county, city, nowhere)] == [("Fairfax County", None), ("Fairfax City", None), (None, None)]
    assert town["county"] is None and town["municipality"]  # its county comes from the Census (add_counties)
    assert places_va.vdot_key("City of Fairfax") == places_va.county_key("Fairfax City") != places_va.county_key("Fairfax County")
    assert places_va.town_key("Charlotte C.H. (town)") == places_va.town_key("Charlotte Court House town")


def test_stops_on_a_new_code_or_a_repeated_crash(tmp_path):
    with pytest.raises(SystemExit, match="New codes in Virginia's weather1"):
        build(tmp_path, {"WEATHER_CONDITION": "42"})
    with pytest.raises(SystemExit, match="New codes in Virginia's WORK_ZONE_RELATED"):
        build(tmp_path, {"WORK_ZONE_RELATED": "7"})
    with pytest.raises(SystemExit, match="more than once"):
        build(tmp_path, {"DOCUMENT_NBR": "7"}, {"DOCUMENT_NBR": "7"})


def test_hot_spots_and_summaries(tmp_path):
    near = {"NODE": "9", "OFFSET": "3.5", "lon": "-77.4", "ROUTE_OR_STREET_NM": "0050 LEE HIGHWAY"}
    build(tmp_path, near, {**near, "OFFSET": "90", "lon": "-77.5", "RTE_NM": "R-VA   US00050WB", "ROUTE_OR_STREET_NM": "LEE HWY"},
          {**near, "RTE_NM": "S-VA029PR OAK ST", "ROUTE_OR_STREET_NM": "OAK ST"},
          {**near, "OFFSET": "300"}, {**near, "INTERSECTION_ANALYSIS": "0"}, {"CRASH_SEVERITY": "K", "K_PEOPLE": "2", "lat": "", "lon": ""})
    summaries_va.write_all(tmp_path / "va.parquet", tmp_path / "web", census=None)
    spot, = json.loads((tmp_path / "web/hotspots.json").read_text())["spots"]  # too far or not an intersection crash: not counted
    assert (spot["crashes"], spot["name"], spot["lon"]) == (3, "LEE HWY & OAK ST", -77.4)
    by_year = json.loads((tmp_path / "web/by_year.json").read_text())
    assert dict(zip(by_year["columns"], by_year["rows"][0])) == {"year": 2024, "crashes": 6, "deaths": 2, "serious_injuries": 0, "fatal_crashes": 1, "not_on_map": 1}
    columns = duckdb.sql(f"select * from '{(tmp_path / 'web/crashes/2024.parquet').as_posix()}'").columns
    assert not {"node", "node_feet", "route"} & set(columns)


def test_no_house_numbers_but_route_numbers_stay():
    for text, clean in {"321 old stage rd": "OLD STAGE RD", "2400 BLOCK OF PACIFIC AVE": "PACIFIC AVE", "1100 BLK. MAIN ST": "MAIN ST", "3100BLK N OAK ST": "N OAK ST",
                        "3202 NAPPER RD/5255": "NAPPER RD", "FORRESTER LN 1572": "FORRESTER LN", "ARMY NAVY DR (800 BLOCK)": "ARMY NAVY DR", "8500crittenden rd": "CRITTENDEN RD",
                        "B/8000 CHIPPENHAM PKWY": "CHIPPENHAM PKWY", "12 OAK ST": "OAK ST", "2224 \u00a0MONTGOMERY AVE": "MONTGOMERY AVE", "0234 SUDLEY RD": "SUDLEY RD",
                        "460 WEST": "460 WEST", "17 TH ST": "17 TH ST", "4600 N 38TH ST": "N 38TH ST", "I-95 NORTH": "I-95 NORTH", "RT/620 BRADDOCK DR": "RT/620 BRADDOCK DR",
                        "EXIT 114 SOUTH": "EXIT 114 SOUTH", "INTERSTATE 581": "INTERSTATE 581", " ": None, None: None}.items():
        assert build_va.street_name(text, "R-VA029SC00001EB") == clean, text
    assert build_va.street_name("29 LEE HWY", "R-VA   US00029NB") == "29 LEE HWY"
    assert build_va.street_name("29 LEE CT", "R-VA   SC00700NB") == "LEE CT"


def test_newest_year_share():
    assert summaries_va.newest_year_share(date(2026, 9, 30)) == 0.748
    assert summaries_va.newest_year_share(date(2024, 12, 31)) == 1


def test_miles_must_add_up_to_vdots_total():
    row = lambda code, name, miles: (None, None, code, name, *[None] * 23, miles)  # noqa: E731
    rows = [row("029", "Fairfax County", "1000"), row("151", "City of Fairfax", "500.4"), row("NC ", "North Carolina", "10"), row(None, None, "1510.4")]
    assert miles_va.parse(rows) == ({"Fairfax County": 1000, "City of Fairfax": 500}, 1510.4)
    with pytest.raises(AssertionError, match="add up"):
        miles_va.parse(rows[1:])


def test_no_personal_columns_are_downloaded():
    for name in download_va.FIELDS:
        assert name not in ("LOCAL_CASE_CD", "DIAGRAM_PG") and not any(w in name for w in ("AGE", "GENDER", "SEX", "OFFICER", "CASE")), name


def test_every_road_name_ending_comes_off():
    assert hotspots_va.clean_street("1566 Sudley Manor Drive") == "SUDLEY MANOR DR"
    assert hotspots_va.spot_name([]) == "Unnamed intersection"
