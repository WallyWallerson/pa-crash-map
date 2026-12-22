"""Utah: the rules that turn UDOT's raw files into the site's (small made-up files, no downloads)."""

import json

import duckdb
import pytest

from pipeline import borders, build_ut, download_ut, hotspots_ut, miles_ut, places_de, summaries_ut, tours_ut
from tests.test_ct_ny import write

HOUR = 3_600_000
MIDNIGHT = 1720051200000 + 6 * HOUR  # July 4, 2024 (a Thursday), 0:00 in Utah = 6:00 in UTC
ROW = {f: "" for f in download_ut.FIELDS} | {column: "N" for column in build_ut.YES_NO.values()} | {
    "CRASH_DATETIME": str(MIDNIGHT + 23 * HOUR), "COUNTY_NAME": "SALT LAKE", "MAIN_ROAD_NAME": "W 3500 SOUTH", "ROUTE": "171",
    "LOCATION_DESC": "3500 SOUTH, at 20 Feet N of REDWOOD ROAD", "CRASH_SEVERITY_DESC": "No Injury/PDO", "LIGHT_CONDITION_DESC": "Dark - Lighted",
    "WEATHER_CONDITION_DESC": "Clear", "MANNER_COLLISION_DESC": "Angle", "ROADWAY_SURF_CONDITION_DESC": "Dry", "ROADWAY_JUNCT_FEATURE_DESC": "4-Leg Intersection",
    "HORIZONTAL_ALIGNMENT_DESC": "Straight", "NUMBER_VEHICLES_INVOLVED": "2", "NUMBER_FATALITIES": "0", "NUMBER_FOUR_INJURIES": "0", "lon": "-111.9388", "lat": "40.6966"}


def build(tmp_path, *changes):
    write(tmp_path / "crashes_2024.csv.gz", [{**ROW, "CRASH_ID": str(i), **c} for i, c in enumerate(changes)], [*download_ut.FIELDS, "lon", "lat"])
    build_ut.build(tmp_path, tmp_path / "ut.parquet", census=None)
    rel = duckdb.sql(f"select * from '{(tmp_path / 'ut.parquet').as_posix()}' order by crn")
    return [dict(zip(rel.columns, r)) for r in rel.fetchall()]


def test_times_are_utc_and_exactly_midnight_is_unknown(tmp_path):
    evening, midnight, after = build(tmp_path, {}, {"CRASH_DATETIME": str(MIDNIGHT)}, {"CRASH_DATETIME": str(MIDNIGHT + 60_000)})
    assert (evening["month"], evening["day_of_week"], evening["hour"]) == (7, 5, 23)  # still Thursday in Utah, already Friday in UTC
    assert (midnight["hour"], after["hour"]) == (None, 0)


def test_people_words_and_flags(tmp_path):
    fatal, single = build(tmp_path, {"CRASH_SEVERITY_DESC": "Fatal", "NUMBER_FATALITIES": "2", "NUMBER_FOUR_INJURIES": "1", "DUI": "Y"},
                          {"MANNER_COLLISION_DESC": "Not Applicable / Single Vehicle", "ROUTE": "15", "WILD_ANIMAL_RELATED": "Y", "ROADWAY_SURF_CONDITION_DESC": "Slush",
                           "ROADWAY_JUNCT_FEATURE_DESC": "", "lon": "", "lat": ""})
    assert (fatal["fatal_count"], fatal["serious_injury_count"], fatal["impaired"], fatal["intersection"], fatal["interstate"]) == (2, 1, 1, 1, 0)
    assert (single["collision_type"], single["wild_animal"], single["snow_slush_road"], single["interstate"]) == ("Single Vehicle", 1, 1, 1)
    assert (fatal["county"], single["location_status"], single["municipality"]) == ("Salt Lake", "missing", None)


def test_stops_on_anything_new_or_contradicting(tmp_path):
    for change, message in (({"WEATHER_CONDITION_DESC": "Raining Frogs"}, "New words"), ({"DUI": "U"}, "only say Y or N"), ({"NUMBER_FATALITIES": "1"}, "contradicts"),
                            ({"CRASH_DATETIME": str(MIDNIGHT - 200 * 24 * HOUR)}, "outside their year")):
        with pytest.raises(SystemExit, match=message):
            build(tmp_path, change)
    with pytest.raises(SystemExit, match="more than once"):
        build(tmp_path, {"CRASH_ID": "7"}, {"CRASH_ID": "7"})


def test_no_house_numbers_but_numbered_streets_stay():
    for text, clean in {"2342 S 5600 W": "5600 W", "801 W RIVERDALE RD": "RIVERDALE RD", "MAIN STREET": "MAIN ST", "7200 SOUTH": "7200 S", "MAIN ST; US89": "MAIN ST",
                        "W NORTH TEMPLE ST": "W NORTH TEMPLE ST", "WEST TEMPLE": "WEST TEMPLE", "I-15 (SOUTHBOUND)": "I-15", "INTERSTATE 15 NB": "I-15", "1-15": "I-15",
                        "4TH AVE": "4TH AVE", "1234": None, "": None, None: None}.items():
        assert build_ut.street_name(text) == clean, text
    assert build_ut.cross_street("MAIN ST, at 20 Feet N of 750 NORTH, at 1 tenths of a mile S of MP 16") == "750 N"


def test_a_hot_spot_is_named_after_its_two_streets(tmp_path):
    assert hotspots_ut.spot_name(["N REDWOOD RD & E PIONEER XING", "PIONEER XING", "REDWOOD ROAD", "REDWOOD ROAD", "REDWOOD"]) == "REDWOOD RD & PIONEER XING"
    assert hotspots_ut.spot_name(["500 W", "500 WEST", "S 500 W / W 4500 S", "4500 S", "700 W"]) == "500 W & 4500 S"  # "500" is inside "4500", but not the same road
    assert hotspots_ut.spot_name(["CENTER ST", "CENTER STREET", "I-15S X ON", "OFF RAMP"]) == "CENTER ST & I-15"
    assert hotspots_ut.spot_name([]) == "Unnamed intersection"


def test_summaries(tmp_path):
    build(tmp_path, *[{}] * 19, {"CRASH_SEVERITY_DESC": "Fatal", "NUMBER_FATALITIES": "2"}, {"ROADWAY_JUNCT_FEATURE_DESC": ""}, {"lon": "", "lat": ""})
    summaries_ut.write_all(tmp_path / "ut.parquet", tmp_path / "web", census=None)
    spots = json.loads((tmp_path / "web/hotspots.json").read_text())
    spot, = spots["spots"]
    assert (spot["crashes"], spot["name"], spot["deaths"], spot["serious_injuries"], spots["method"]) == (20, "3500 S & REDWOOD RD", 2, 0, "junction")
    by_year = json.loads((tmp_path / "web/by_year.json").read_text())
    assert dict(zip(by_year["columns"], by_year["rows"][0])) == {"year": 2024, "crashes": 22, "deaths": 2, "serious_injuries": 0, "fatal_crashes": 1, "not_on_map": 1}
    assert "Single Vehicle" in json.loads((tmp_path / "web/labels.json").read_text())["collision_type"]
    assert not {"route", "cross_street"} & set(duckdb.sql(f"select * from '{(tmp_path / 'web/crashes/2024.parquet').as_posix()}'").columns)


def test_a_story_that_stops_being_true_stops_the_build():
    con = duckdb.connect()
    con.execute("""create table crashes as select 2024 as year, 6 as month, 12 as hour, 'Kane' as county, 1 as wild_animal, 40.0 as lat, -111.0 as lon, 'ok' as location_status
                   from range(600)""")  # every animal crash in June at noon
    with pytest.raises(AssertionError, match="November"):
        tours_ut.animal_story(con, "year = 2024", "2024 to 2024", "?")


def test_miles_leave_out_estimates_and_must_add_up():
    counties = [f"County {i},\"1,000\",2000,5" for i in range(29)]
    sheet = "\n".join(["Last Updated,,,", "County,VMT2017,VMT2018,VMT2025          Est", *counties, "Cumulative Total,\"29,000\",\"58,000\",1", "Annual VMT,1,1,1"])
    assert set(miles_ut.parse(sheet).items()) == {((2018, f"County {i}"), 2000) for i in range(29)}
    with pytest.raises(AssertionError, match="add up"):
        miles_ut.parse(sheet.replace("58,000", "59,000"))


def test_layers_are_found_by_name():
    answer = {"layers": [{"name": "Crash Locations 2019", "id": 9}, {"name": "Crash Locations 2018", "id": 10}, {"name": "Other", "id": 1}]}
    assert download_ut.layers(lambda _, url: answer) == {2018: 10, 2019: 9}


def test_utah_is_on_the_map_of_borders():
    assert borders.STATES["49"] == "ut" and borders.CUTS["ut/hexcuts"] == ["49"] and "49" in borders.CUTS["hexcuts_all"]
    assert places_de.TOWNS_YEAR["49"] == 2024  # the 2020 borders miss Erda and Lake Point


def test_no_personal_columns_are_downloaded():
    for name in download_ut.FIELDS:
        assert not any(w in name for w in ("GENDER", "SEX", "OFFICER", "CASE", "PLATE", "BIRTH", "NAME_")) and name != "AGE", name
