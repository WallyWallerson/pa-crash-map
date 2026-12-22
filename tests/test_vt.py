"""Vermont: the rules that turn its raw files into the site's (small made-up files, no downloads), its hot spots, miles and stories."""

import csv
import gzip
import json

import duckdb
import pytest

from pipeline import build_vt, download_vt, hotspots_vt, miles_vt, places_vt, summaries_vt, tours_vt

NOON = 1719835200000  # July 1, 2024, 12:00 in Vermont
MIDNIGHT = NOON - 12 * 3600 * 1000
ROW = {"ACCIDENTDATE": NOON, "InjuryType": "Property Damage Only", "CITYORTOWNid": "0405", "CITYORTOWN": "Colchester", "STREETADDRESS": "12 Main St",
       "RoadCharacteristics": "Four-way Intersection", "DirOfCollision": "Rear End", "Animal": "None/Other", "Impairment": "None", "Involving": "None",
       "Weather": "Clear", "DayNight": "Day", "SurfaceCondition": "Dry", "LATITUDE": "44.5", "LONGITUDE": "-73.1", "lat": "44.5", "lon": "-73.1"}


def build(tmp_path, *changes, repeats=()):
    with gzip.open(tmp_path / "crashes_2024.csv.gz", "wt", newline="", encoding="utf-8") as f:
        out = csv.DictWriter(f, [*download_vt.FIELDS, "lon", "lat"])
        out.writeheader()
        out.writerows({**ROW, "OBJECTID": i, **c} for i, c in enumerate(changes, start=1))
    (tmp_path / "repeats_2024.csv").write_text("pair,OBJECTID\n" + "".join(f"{p},{i}\n" for p, i in repeats))
    counts = build_vt.build(tmp_path, tmp_path / "vt.parquet", census=None)
    rel = duckdb.sql(f"select * from '{(tmp_path / 'vt.parquet').as_posix()}' order by crn")
    return counts, [dict(zip(rel.columns, r)) for r in rel.fetchall()]


def test_counts_crashes_and_leaves_out_rows_without_a_type(tmp_path):
    counts, rows = build(tmp_path, {"InjuryType": "Fatal"}, {"InjuryType": "Injury"}, {}, {"InjuryType": ""})
    assert [(r["fatal_count"], r["nonfatal_injury_count"]) for r in rows] == [(1, 0), (0, 1), (0, 0)]
    assert counts == {"crashes": 3, "no_type": 1, "repeated": 0}
    assert (rows[0]["county"], rows[0]["month"], rows[0]["day_of_week"], rows[0]["hour"], rows[0]["crn"]) == ("Chittenden", 7, 2, 12, "2024-00001")


def test_words_become_yes_or_no(tmp_path):
    _, [r, blank] = build(tmp_path, {"Involving": "Pedestrian", "Impairment": "Alcohol and Drugs", "Animal": "Moose", "SurfaceCondition": "Slush"},
                          {"RoadCharacteristics": "Unknown", "SurfaceCondition": "Not Reported", "Animal": "", "LATITUDE": "", "lat": "", "LONGITUDE": "", "lon": ""})
    flags = ("pedestrian", "bicycle", "alcohol_related", "drug_related", "moose_related", "deer_related", "intersection", "snow_slush_road", "icy_road")
    assert [r[f] for f in flags] == [1, 0, 1, 1, 1, 0, 1, 1, 0]
    assert [blank[f] for f in ("intersection", "wet_road", "moose_related", "road_condition")] == [None] * 4  # not recorded isn't "no"
    assert (r["location_status"], blank["location_status"]) == ("ok", "missing")


def test_midnight_is_only_midnight_when_vermont_says_night(tmp_path):
    _, rows = build(tmp_path, {"ACCIDENTDATE": MIDNIGHT, "DayNight": ""}, {"ACCIDENTDATE": MIDNIGHT, "DayNight": "Night"})
    assert [r["hour"] for r in rows] == [None, 0]


def test_a_repeated_report_is_one_crash_but_two_towns_are_two(tmp_path):
    counts, _ = build(tmp_path, {}, {}, {}, {"CITYORTOWNid": "0402", "CITYORTOWN": "Burlington"}, {}, repeats=[(1, 1), (1, 2), (2, 3), (2, 4)])
    assert (counts["crashes"], counts["repeated"]) == (4, 1)


def test_stops_on_a_new_word_or_a_row_read_twice(tmp_path):
    with pytest.raises(SystemExit, match="New words"):
        build(tmp_path, {"Weather": "Frogs"})
    with pytest.raises(SystemExit, match="more than once"):
        build(tmp_path, {}, {"OBJECTID": 1})


@pytest.mark.parametrize("written, shown", [
    ("499 Canal St", "CANAL ST"), ("US-2 (1220 Williston Road)", "US-2 WILLISTON ROAD"), ("103-109 Ethan Allen Hwy", "ETHAN ALLEN HWY"), ("12A Oak St", "OAK ST"),
    ("1128 Vt Rt 100-C", "VT RT 100-C"), ("TH-4 (141 East Lake Road)", "EAST LAKE ROAD"), ("Min. C 0782 (743 Maquam Shore Rd)", "MAQUAM SHORE RD"),
    ("5th St", "5TH ST"), ("Interstate 93 South", "INTERSTATE 93 SOUTH"), ("I-91 North 79/50", "I-91 NORTH"), ("Williston Road Family Dental", "WILLISTON ROAD"),
    ("Best Shoe Store", None), ("Jane Example MD", None), ("", None), (None, None)])
def test_streets_lose_house_numbers_and_names(written, shown):
    assert build_vt.street_name(written) == shown


def test_no_personal_columns_are_downloaded():
    assert not {"ReportingAgency", "REPORTNUMBER"} & set(download_vt.FIELDS)


def test_a_town_must_be_in_its_county():
    con = duckdb.connect()
    con.sql("create table towns as select * from (values ('Barre City', 'Washington'), ('Isle La Motte', 'Grand Isle')) t(name, county)")
    assert places_vt.match(con, [("Isle Lamotte", "702")]) == {"Isle Lamotte": ("Isle La Motte", "Grand Isle")}
    with pytest.raises(SystemExit, match="another county"):
        places_vt.match(con, [("Barre City", "0101")])


def test_hot_spots_go_by_distance_and_are_named_after_two_streets(tmp_path):
    here = {"STREETADDRESS": "US-2 Williston Rd", "INTERSECTIONWITH": "Dorset St"}
    near, far = {**here, "STREETADDRESS": "Williston Road", "LATITUDE": "44.5004"}, {**here, "LATITUDE": "44.52"}  # 45 m and 2 km away
    build(tmp_path, here, here, near, far, {**here, "RoadCharacteristics": "Not at a Junction"})
    con = duckdb.connect()
    con.sql(f"create table crashes as select * from '{(tmp_path / 'vt.parquet').as_posix()}'")
    [spot] = hotspots_vt.hotspots(con, 2024, 2024, least=2)["spots"]
    assert (spot["name"], spot["crashes"], spot["municipality"], spot["types"]) == ("DORSET ST & WILLISTON RD", 3, "Colchester", [["Rear End", 3]])
    assert hotspots_vt.spot_name(["SHELBURNE ST", "SHELBURNE ST", "SHELBURNE RD", "I-189"]) == "SHELBURNE ST & I-189"


def test_summaries(tmp_path):
    build(tmp_path, {"InjuryType": "Fatal"}, {})
    summaries_vt.write_all(tmp_path / "vt.parquet", tmp_path / "web", census=None, no_type=5)
    read = lambda name: json.loads((tmp_path / "web" / name).read_text())  # noqa: E731
    by_year = read("by_year.json")
    assert dict(zip(by_year["columns"], by_year["rows"][0])) == {"year": 2024, "crashes": 2, "deaths": 1, "injuries": 0, "fatal_crashes": 1, "not_on_map": 0}
    meta = read("meta.json")
    assert (meta["non_reportable"], meta["last_day"], meta["newest_year_share"]) == (5, "2024-07-01", 0.5)
    assert "cross_street" not in duckdb.sql(f"select * from '{(tmp_path / 'web/crashes/2024.parquet').as_posix()}'").columns


def test_miles_must_add_up():
    def pdf(state):
        rows = [f"Rural {c} 3 10.000 100.000\nUrban {c} 7 5.000 20.5\nCounty TOTALS: 15.000 120.500" for c in places_vt.COUNTIES]
        return "\n".join([*rows, "Statewide Total (2024): No Ramps", "Miles Annual VMT (millions)", f"14,090 {state}"])
    assert miles_vt.parse(pdf("1,687.0"))["Grand Isle"] == 120.5
    with pytest.raises(AssertionError, match="state's"):
        miles_vt.parse(pdf("2,000.0"))


def crash(year=2024, month=7, day=3, hour=12, county="Windsor", town="Ludlow", light="Day", road="Dry", kind="Rear End", deer=0, moose=0, drink=0, fatal=0):
    return (year, month, day, hour, county, town, light, road, kind, deer, moose, drink, int(road == "Snow"), int(road == "Ice"), fatal, "ok", 43.4, -72.7)


WINTER = [crash(month=1, day=1 + i % 2 * 2, town=t, county=c) for t, c in (("Ludlow", "Windsor"), ("Dover", "Windham"), ("Winhall", "Bennington")) for i in range(160)]
REST = [crash(month=m, day=2 + i % 5, town="Burlington", county="Chittenden") for m in range(1, 13) for i in range(70)]
ANIMALS = [crash(month=5, hour=21, moose=1, county=c) for c in ("Essex", "Essex", "Caledonia", "Orleans")] + [crash(month=11, deer=1)] * 2
SNOW = [crash(month=1, road="Snow", kind="Single Vehicle Crash"), crash(month=1, road="Ice", kind="Single Vehicle Crash", fatal=1)]
NIGHT = [crash(light="Night", fatal=1, drink=1), crash(light="Night"), crash(light="Night", county="Chittenden")]


def stories(rows):
    con = duckdb.connect()
    con.execute("""create table crashes (year int, month int, day_of_week int, hour int, county text, municipality text, illumination text, road_condition text,
        collision_type text, deer_related int, moose_related int, alcohol_related int, snow_slush_road int, icy_road int, fatal_count int,
        location_status text, lat double, lon double)""")
    con.executemany(f"insert into crashes values ({', '.join('?' * 18)})", rows)
    return {t["id"]: t for t in tours_vt.tours(con, 2024, 2024)}


def test_story_numbers_come_from_the_data():
    found = stories(WINTER + REST + ANIMALS + SNOW + NIGHT)
    text = lambda story, step: found[story]["steps"][step]["text"]  # noqa: E731
    assert "2 of those (0%) were on snow, slush or ice, and 1 of them were fatal" in text("snow", 0) and text("snow", 1).startswith("100% of the crashes on snow")
    assert "4 crashes involved a moose. 4 of them (100%)" in text("moose", 0) and text("moose", 1).startswith("Essex County (2) had the most")
    assert "November had 2 of them" in text("moose", 2)
    assert "Ludlow (" in text("winter", 0) and "include 1 of the 2 fatal crashes (50%)" in text("night", 0) and "In 1 of the 1 fatal night crashes" in text("night", 1)
    words = json.dumps(list(found.values()))
    assert "death" not in words and "died" not in words  # Vermont counts crashes, not people


@pytest.mark.parametrize("extra, story", [
    ([crash(month=1, road="Snow")] * 90 + [crash(kind="Single Vehicle Crash", town="Burlington")] * 100, "snow story"), ([crash(month=1, hour=8, moose=1)] * 9, "moose story"),
    ([crash(month=2, town="Stowe", county="Lamoille")] * 200, "winter story"), ([crash(fatal=1, town="Burlington")] * 900, "night story")])
def test_refuses_a_story_the_data_does_not_support(extra, story):
    with pytest.raises(AssertionError, match=story):
        stories(WINTER + REST + ANIMALS + SNOW + NIGHT + extra)
