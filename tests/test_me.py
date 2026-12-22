"""Maine: the rules that turn MaineDOT's raw files into the site's (small made-up files, no downloads)."""

import json

import duckdb
import pytest

from pipeline import borders, build_me, download_me, places_me, summaries_me
from tests.test_ct_ny import write

WORDS = {(field, code): theirs for field, code, theirs, _ in build_me.values()}


def coded(field: str, word: str) -> dict:
    """The two columns MaineDOT writes for one of its words, e.g. TYPE_OF_CRASH and TYPE_OF_CRASH_DESCR."""
    column = build_me.CODED[field]
    code, = [c for (f, c), w in WORDS.items() if f == field and w == word]
    return {column: code, f"{column}_DESCR": word}


# July 4, 2024 (a Thursday), midnight in Maine = 4 AM in UTC
ROW = {f: "" for f in download_me.FIELDS} | {
    "CRASH_ID": "1", "ACCIDENT_DATE": "1720065600000", "ACCIDENT_YEAR": "2024", "ACCIDENT_MONTH_NUM": "7", "ACCIDENT_DAY_OF_WEEK_NUM": "5",
    "ACCIDENT_HOUR": "17", "COUNTY_CODE": "19", "COUNTY_NAME": "Penobscot", "TOWN_NAME": "Bangor", "PRIMARY_ROUTE_NAME": "MAIN ST",
    "PRIMARY_ROUTE_NUMBER": "0001", "PRIMARY_ROUTE_MP": "2.5", "INJURY_LEVEL": "PD", "NO_OF_K_INJ": "0", "NO_OF_A_INJ": "0",
    "PED_YN": "N", "BICYCLE_YN": "N", "MOTORCYCLE_YN": "N", "STATE_URBAN_RURAL": "2", "lon": "-68.77", "lat": "44.8",
}
for f, w in {"collision_type": "Went Off Road", "weather1": "Clear", "illumination": "Daylight", "road_condition": "Dry", "place": "Curved Road"}.items():
    ROW |= coded(f, w)
NODES = [{"NODE_ID": "9", "NODE_DESCR": "Int of ELM ST  RAMP OFF TO ELM ST"}, {"NODE_ID": "8", "NODE_DESCR": "TOWN LINE"}]
ROADS = [{"prirtecode": "0001", "prim_bmp": b, "prim_emp": e, "strtname": s} for b, e, s in (("0", "2", "FIRST RD"), ("2", "4", "MAIN ST"), ("4", "9", "LAST RD"))]


def build(tmp_path, *changes):
    write(tmp_path / "crashes_2024.csv.gz", [{**ROW, "CRASH_ID": str(i), **c} for i, c in enumerate(changes)], [*download_me.FIELDS, "lon", "lat"])
    for name, rows in {"nodes": NODES, "roads": ROADS}.items():
        write(tmp_path / f"{name}.csv.gz", rows, download_me.LISTS[name][1])
    build_me.build(tmp_path, tmp_path / "me.parquet", census=None)
    rel = duckdb.sql(f"select * from '{(tmp_path / 'me.parquet').as_posix()}' order by crn")
    return [dict(zip(rel.columns, r)) for r in rel.fetchall()]


def test_one_crash(tmp_path):
    crash, = build(tmp_path, {})
    assert (crash["month"], crash["day_of_week"], crash["hour"], crash["county"], crash["severity"]) == (7, 5, 17, "Penobscot", "No Apparent Injury (O)")
    assert (crash["street"], crash["curved_road"], crash["urban"], crash["intersection"], crash["animal_related"], crash["node"]) == ("MAIN ST", 1, 1, 0, 0, None)
    assert "day" not in crash  # never the exact date


def test_animals_speeding_and_midnight(tmp_path):
    moose, bear, fast = build(tmp_path, coded("collision_type", "Moose"), coded("collision_type", "Bear"),
                              {"DRIVER_ACTION2_UNIT2_DESCR": "Drove Too Fast For Conditions", "ACCIDENT_HOUR": "0"})
    assert [(r["deer_related"], r["moose_related"], r["animal_related"]) for r in (moose, bear, fast)] == [(0, 1, 1), (0, 0, 1), (0, 0, 0)]
    assert (fast["speeding_related"], fast["hour"], bear["speeding_related"]) == (1, 0, 0)


def test_a_crash_without_a_shape_uses_its_own_coordinates(tmp_path):
    fields, outside, nowhere = build(tmp_path, {"lat": "", "lon": "", "LATITUDE": "44.5", "LONGITUDE": "-69.5"}, {"lat": "41", "lon": "-73"}, {"lat": "", "lon": ""})
    assert (fields["lat"], fields["location_status"], outside["location_status"], nowhere["location_status"]) == (44.5, "ok", "outside_me", "missing")


def test_stops_on_a_new_code_a_repeated_crash_or_a_contradiction(tmp_path):
    for change, message in (({"WEATHER_CONDITION": "42"}, "WEATHER_CONDITION"), ({"WEATHER_CONDITION_DESCR": "Cloudy"}, "WEATHER_CONDITION"),
                            ({"INJURY_LEVEL": "X"}, "INJURY_LEVEL"), ({"PED_YN": "?"}, "PED_YN"), ({"ACCIDENT_MONTH_NUM": "8"}, "contradicts"),
                            ({"NO_OF_K_INJ": "1"}, "contradicts")):
        with pytest.raises(SystemExit, match=message):
            build(tmp_path, change)
    with pytest.raises(SystemExit, match="more than once"):
        build(tmp_path, {"CRASH_ID": "7"}, {"CRASH_ID": "7"})


def test_street_names():
    street = build_me.street
    assert street("MAIN ST", None) == "MAIN ST"
    assert street("MAIN ST", "Int of ELM ST  MAIN ST") == "MAIN ST & ELM ST"
    assert street("ELM ST", "Int of ELM ST  RAMP OFF TO ELM ST") == "ELM ST & RAMP"
    assert street("RAMP ON TO I 95", None) is None
    assert street(None, "Int of STILLWATER AV  KOHLS Z RD  ENTRANCE TO MALL") == "STILLWATER AV"
    long = "Int of ALFRED RD  MAIN ST  " + "X" * 60  # MaineDOT cuts at 80 letters: the last name may be half a name
    assert street(None, long[:80]) == "ALFRED RD & MAIN ST"


def test_hot_spots_and_summaries(tmp_path):
    node = {"NODE_ID": "9"}
    build(tmp_path, node, {**node, "lat": "44.9"}, {"NODE_ID": "8"}, {"INJURY_LEVEL": "K", "NO_OF_K_INJ": "2", "lat": "", "lon": ""})
    summaries_me.write_all(tmp_path / "me.parquet", tmp_path / "web", census=None)
    spot, = json.loads((tmp_path / "web/hotspots.json").read_text())["spots"]  # a town line isn't an intersection
    assert (spot["crashes"], spot["name"], spot["lat"]) == (2, "ELM ST & MAIN ST", 44.85)
    by_year = json.loads((tmp_path / "web/by_year.json").read_text())
    assert dict(zip(by_year["columns"], by_year["rows"][0])) == {"year": 2024, "crashes": 4, "deaths": 2, "serious_injuries": 0, "fatal_crashes": 1, "not_on_map": 1}
    columns = duckdb.sql(f"select * from '{(tmp_path / 'web/crashes/2024.parquet').as_posix()}'").columns
    assert not {"node", "place"} & set(columns)


def test_names_of_unorganized_areas_and_plantations():
    assert places_me.place_name("Central Hancock UT") == "Central Hancock (unorganized)"
    assert places_me.place_name("Rangeley plantation") == "Rangeley Plantation" != places_me.place_name("Rangeley town")
    assert places_me.town_key("Rangeley Plt") == places_me.town_key("Rangeley Plantation") != places_me.town_key("Rangeley")
    assert places_me.town_key("Saint Agatha") == places_me.town_key("St. Agatha")


def test_no_personal_columns_are_downloaded():
    for name in download_me.FIELDS:
        assert not any(w in name for w in ("REPORT_NUMBER", "AGENCY", "AGE_", "GENDER", "SEX", "OFFICER", "OPERATOR")), name


def test_maine_is_in_the_border_and_hexagon_lists():
    assert borders.STATES["23"] == "me" and "23" in borders.CUTS["me/hexcuts"] and "23" in borders.CUTS["hexcuts_all"]
