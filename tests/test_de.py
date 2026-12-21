"""Delaware: the rules that turn its raw files into the site's (small made-up files, no downloads), and its stories."""

import csv
import gzip
import json

import duckdb
import pytest

from pipeline import build_de, download_de, miles_de, summaries_de, tours_de

JULY_1 = 1719806400000  # midnight in Delaware on July 1, 2024
ROW = {"OBJECTID": "1", "CRASH_DATE": JULY_1, "CRASH_TIME": "1735", "CRASH_DATETIME": "1719869700000", "DAY_OF_WEEK": "2", "CRASH_CLASS": "02",
       "PRIV_PROP_COLL": "N", "PED_INVOLVED": "N", "BIKE_INVOLVED": "N", "MC_INVOLVED": "Y", "ALCOHOL_INVOLVED": "N", "DRUG_INVOLVED": "N",
       "SEATBELT_USED": "Y", "SCHOOL_BUS_INVOLVED": "00", "WORK_ZONE": "N", "IMPACT": "01", "ROAD_SURFACE": "02", "LIGHT_COND": "05",
       "WEATHER_1": "04", "PRI_CONTRIB_CIRCUM": "17", "COUNTY": "S", "YEAR": "2024", "lat": "38.7", "lon": "-75.4"}


def build(tmp_path, *changes):
    with gzip.open(tmp_path / "crashes_2024.csv.gz", "wt", newline="", encoding="utf-8") as f:
        out = csv.DictWriter(f, [*download_de.FIELDS, "lon", "lat"])
        out.writeheader()
        out.writerows({**ROW, "OBJECTID": i, "CRASH_DATETIME": 1719869700000 + 60000 * i, **c} for i, c in enumerate(changes))
    counts = build_de.build(tmp_path, tmp_path / "de.parquet", census=None)
    rel = duckdb.sql(f"select * from '{(tmp_path / 'de.parquet').as_posix()}' order by crn")
    return counts, [dict(zip(rel.columns, r)) for r in rel.fetchall()]


def test_counts_crashes_and_leaves_out_non_reportable(tmp_path):
    counts, rows = build(tmp_path, {"CRASH_CLASS": "04"}, {"CRASH_CLASS": "03"}, {}, {"CRASH_CLASS": "01"}, {"CRASH_CLASS": ".3"}, {"YEAR": "2009"})
    assert [(r["fatal_count"], r["nonfatal_injury_count"]) for r in rows] == [(1, 0), (0, 1), (0, 0)]
    assert counts == {"crashes": 3, "non_reportable": 1, "unknown_class": 1, "repeated": 0}


def test_codes_become_words(tmp_path):
    _, [r, blank] = build(tmp_path, {}, {"IMPACT": "3.", "ROAD_SURFACE": "99", "PRI_CONTRIB_CIRCUM": "NA", "CRASH_TIME": "0000", "lat": "10"})
    assert (r["month"], r["day_of_week"], r["hour"]) == (7, 2, 17)
    assert blank["hour"] is None  # 0000 = no time recorded
    assert (r["county"], r["municipality"]) == ("Sussex", "Outside a town (Sussex)")
    assert (r["collision_type"], r["weather1"], r["illumination"]) == ("Front to rear", "Rain", "Dark-Not Lighted")
    assert (r["motorcycle"], r["deer_related"], r["wet_road"], r["icy_road"], r["location_status"]) == (1, 1, 1, 0, "ok")
    assert (blank["collision_type"], blank["wet_road"], blank["deer_related"], blank["location_status"]) == (None, None, None, "outside_de")


def test_a_repeated_row_is_one_crash(tmp_path):
    same = {"CRASH_DATETIME": 1719869700000}
    counts, rows = build(tmp_path, same, same, {**same, "lat": "38.8"})  # OBJECTID differs in each
    assert counts["repeated"] == 1 and [r["crn"] for r in rows] == ["2024-00001", "2024-00002"]


@pytest.mark.parametrize("change, words", [({"WEATHER_1": "42"}, "New codes"), ({"BIKE_INVOLVED": "?"}, "Y or N")])
def test_stops_on_a_new_code(tmp_path, change, words):
    with pytest.raises(SystemExit, match=words):
        build(tmp_path, change)


def test_summaries(tmp_path):
    build(tmp_path, {"CRASH_CLASS": "04"}, {})
    summaries_de.write_all(tmp_path / "de.parquet", tmp_path / "web", census=None, non_reportable=5)
    read = lambda name: json.loads((tmp_path / "web" / name).read_text())  # noqa: E731
    by_year = read("by_year.json")
    assert dict(zip(by_year["columns"], by_year["rows"][0])) == {"year": 2024, "crashes": 2, "deaths": 1, "injuries": 0, "fatal_crashes": 1, "not_on_map": 0}
    assert read("meta.json")["non_reportable"] == 5 and "" not in read("labels.json")["collision_type"]


def test_miles_must_add_up():
    row = lambda miles: "Total Mileage " + " ".join(["1.0", "2.0", miles] + ["-"] * 9)  # noqa: E731
    layout = "Newcastle County\nKent County\nSussex County\nDelaware Totals"
    raw = lambda state: "\n".join(map(row, ["1.0", "1,000.0", "900.0", "2.0", "3.0", "5.0", "4.0", "6.0", "10.0", "7.0", "1,009.0", state]))  # noqa: E731
    assert miles_de.parse(raw("1,016.0"), layout) == {"New Castle": 1001, "Kent": 5, "Sussex": 10, "Delaware": 1016}  # the 900 is ignored
    with pytest.raises(AssertionError, match="add up"):
        miles_de.parse(raw("2,000.0"), layout)


COLUMNS = ("year, month, county, municipality, illumination, road_condition, collision_type, pedestrian, deer_related, wet_road, fatal_count, "
           "location_status, lat, lon")


def crash(month=3, county="Kent", town="Dover", light="Daylight", road="Dry", kind="Angle", walk=0, deer=0, fatal=0):
    return (2024, month, county, town, light, road, kind, walk, deer, int(road == "Wet"), fatal, "ok", 38.7, -75.1)


ALONE = "Not a collision between two vehicles"
GOOD = ([crash()] * 300 + [crash(county="New Castle", town="Newark")] * 300 + [crash(7, "Sussex", "Lewes")] * 200 + [crash(4, "Sussex", "Lewes")] * 50
        + [crash(11, "Sussex", "Lewes", deer=1, kind=ALONE)] * 3 + [crash(8, deer=1)] + [crash(5, "New Castle", deer=1)] * 2
        + [crash(road="Wet", kind=ALONE)] * 4 + [crash(light="Dark-Not Lighted", walk=1, fatal=1)] * 2 + [crash(fatal=1)])


def stories(rows):
    con = duckdb.connect()
    con.sql(f"create table crashes as select * from (values {', '.join(map(str, rows))}) t({COLUMNS})")
    return {s["id"]: s for s in tours_de.tours(con, 2024, 2024)}


def test_story_numbers_come_from_the_data():
    s = stories(GOOD)
    text = lambda story, step: s[story]["steps"][step]["text"]  # noqa: E731
    assert "253 crashes happened in Sussex County, and 200 of them (79%)" in text("summer", 0)
    assert "Lewes had the biggest summer share: 79% of its 253 crashes" in text("summer", 2)
    assert "main cause of 6 crashes. November had 3 of them" in text("deer", 0) and text("deer", 1).startswith("Sussex County had the most: 3,")
    assert "4 crashes happened on a wet road" in text("rain", 0) and "On wet roads, 100% of crashes" in text("rain", 1)
    assert "include 2 of the 3 fatal crashes (67%)" in text("dark", 0) and "2 of the 2 fatal crashes with a pedestrian" in text("dark", 2)
    words = json.dumps(s).lower()
    assert "death" not in words and "died" not in words  # Delaware counts crashes, not people


@pytest.mark.parametrize("extra, story", [([crash(4, "Sussex")] * 900, "summer story"), ([crash(5, deer=1)] * 9, "deer story"),
                                          ([crash(kind=ALONE)] * 9000, "rain story"), ([crash(light="Dark-Not Lighted")] * 900, "dark story")])
def test_refuses_a_story_the_data_does_not_support(extra, story):
    with pytest.raises(AssertionError, match=story):
        stories(GOOD + extra)
