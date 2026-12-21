"""Connecticut and New York: the rules that turn their raw files into the site's (small made-up files, no downloads)."""

import csv
import gzip
import json

import duckdb
import pytest

from pipeline import build_ct, build_ny, download_ct, download_ny, summaries_ct
from pipeline.hexgrid import HEX_SIZES, center
from pipeline.places import _connect

CT_ROW = {"CrashID": "1", "CrashDateYear": "2024", "CrashDateMonth": "7", "DayofWeekNumeric": "1", "CrashTimeHour": "17",
          "CrashTownName": "Hartford", "MostSevereInjury": "No Apparent Injury (O)", "WeatherCondition": "Sleet or Hail ",
          "TrafficSurfaceCondition": "Dry", "FirstHarmfulEvent": "Deer", "SchoolBusRelated": "No",
          "IsCrashRelatedToAWorkZone": "Unknown", "NameOfRoadway": "MAIN ST", "lat": "41.76", "lon": "-72.67"}


def write(path, rows, columns):
    with gzip.open(path, "wt", newline="", encoding="utf-8") as f:
        out = csv.DictWriter(f, columns)
        out.writeheader()
        out.writerows(rows)


def build_ct_rows(tmp_path, *changes):
    write(tmp_path / "crashes_2024.csv.gz", [{**CT_ROW, "CrashID": str(i), **c} for i, c in enumerate(changes)], [*download_ct.FIELDS, "lon", "lat"])
    build_ct.build(tmp_path, tmp_path / "ct.parquet", census=None)
    rel = duckdb.sql(f"select * from '{(tmp_path / 'ct.parquet').as_posix()}' order by crn")
    return [dict(zip(rel.columns, r)) for r in rel.fetchall()]


def test_connecticut_counts_crashes_not_people(tmp_path):
    fatal, hurt, none, blank = build_ct_rows(tmp_path, {"MostSevereInjury": "Fatal Injury (K)"}, {"MostSevereInjury": "Possible Injury (C)"},
                                             {}, {"MostSevereInjury": ""})
    assert [(r["fatal_count"], r["nonfatal_injury_count"]) for r in (fatal, hurt, none, blank)] == [(1, 0), (0, 1), (0, 0), (0, 0)]
    assert blank["severity"] == build_ct.NOT_RECORDED
    assert none["weather1"] == "Sleet or Hail"  # the raw word ends with a space
    assert (none["deer_related"], none["pedestrian"], none["wet_road"], none["work_zone"]) == (1, 0, 0, None)


def test_connecticut_places(tmp_path):
    tribal, far, missing = build_ct_rows(tmp_path, {"CrashTownName": "Mashantucket"}, {"lat": "45"}, {"lat": "", "lon": ""})
    assert tribal["municipality"] == "Ledyard"
    assert [r["location_status"] for r in (tribal, far, missing)] == ["ok", "outside_ct", "missing"]


def test_connecticut_stops_on_a_new_word_or_a_repeated_crash(tmp_path):
    with pytest.raises(SystemExit, match="New words"):
        build_ct_rows(tmp_path, {"WeatherCondition": "Raining frogs"})
    with pytest.raises(SystemExit, match="more than once"):
        build_ct_rows(tmp_path, {"CrashID": "7"}, {"CrashID": "7"})


def test_connecticut_summaries(tmp_path):
    build_ct_rows(tmp_path, {"MostSevereInjury": "Fatal Injury (K)"}, {}, {"lat": "", "lon": ""})
    summaries_ct.write_all(tmp_path / "ct.parquet", tmp_path / "web", census=None)
    by_year = json.loads((tmp_path / "web/by_year.json").read_text())
    assert dict(zip(by_year["columns"], by_year["rows"][0])) == {"year": 2024, "crashes": 3, "deaths": 1, "injuries": 0, "fatal_crashes": 1, "not_on_map": 1}
    hexes = json.loads((tmp_path / "web/hex/r5/2024.json").read_text())
    assert [dict(zip(hexes["columns"], r))["fatal_crashes"] for r in hexes["rows"]] == [1]


def test_no_personal_or_blaming_columns_are_downloaded():
    names = " ".join([*download_ct.FIELDS, download_ny.DMV_COLUMNS, download_ny.NYC_COLUMNS, *download_ny.FARS_COLUMNS]).lower()
    for word in ("officer", "badge", "agency", "contributing", "off_street", "age", "sex", "name_of_person", "drunk", "license"):
        assert word not in names.replace("village", ""), word


def test_new_york_names():
    towns = [("Orange", "Newburgh"), ("Saint Lawrence", "Canton"), ("Clinton", "Plattsburgh"), ("Brooklyn", "Brooklyn"), ("Nassau", "Hempstead")]
    villages = [("Nassau", "Garden City", "Hempstead"), ("Orange", "Newburgh", "Somewhere else")]
    dmv = {("ORANGE", "NEWBURGH"), ("ST. LAWRENCE", "CANTON"), ("CLINTON", "PLATTSBURG"), ("KINGS", "KINGS"), ("NASSAU", "GARDEN CITY"),
           ("NASSAU", ""), ("ERIE", "HEMPSTEAD")}
    assert build_ny.match_towns(dmv, towns, villages) == {
        ("ORANGE", "NEWBURGH"): ("Orange", "Newburgh"),  # the town wins from a village with its name
        ("ST. LAWRENCE", "CANTON"): ("Saint Lawrence", "Canton"),
        ("CLINTON", "PLATTSBURG"): ("Clinton", "Plattsburgh"),
        ("KINGS", "KINGS"): ("Brooklyn", "Brooklyn"),
        ("NASSAU", "GARDEN CITY"): ("Nassau", "Hempstead")}  # and nothing for a blank or a town in the wrong county


def test_new_york_dots(tmp_path):
    nyc = {"collision_id": "9", "month": "3", "dow": "0", "crash_time": "0:15", "borough": "QUEENS", "latitude": "40.7", "longitude": "-73.8",
           "on_street_name": "MAIN ST", "number_of_persons_killed": "0", "number_of_persons_injured": "2"}
    fars = {"ST_CASE": "360001", "COUNTY": "59", "COUNTYNAME": "NASSAU (59)", "MONTH": "4", "DAY_WEEK": "2", "HOUR": "99", "LATITUDE": "40.72",
            "LONGITUD": "-73.6", "TWAY_ID": "SR-24", "FATALS": "1", "VE_TOTAL": "2", "LGT_CONDNAME": "Daylight", "WEATHERNAME": "Not Reported", "MAN_COLLNAME": "Angle"}
    write(tmp_path / "nyc_2023.csv.gz", [nyc, {**nyc, "collision_id": "8", "latitude": "0", "longitude": "0"}], download_ny.NYC_COLUMNS
          .replace("date_extract_m(crash_date) as ", "").replace("date_extract_dow(crash_date) as ", "").split(","))
    write(tmp_path / "fars_2023.csv.gz", [fars, {**fars, "ST_CASE": "360002", "COUNTY": "81"}, {**fars, "ST_CASE": "360003", "LATITUDE": "99.9999"}],
          download_ny.FARS_COLUMNS)
    [file] = build_ny.export_points([2023], tmp_path, tmp_path / "points", tmp_path / "web")
    rows = list(csv.DictReader(file.open(encoding="utf-8")))
    assert [(r["crn"], r["severity"], r["source"]) for r in rows] == [("9", "injured", "NYPD"), ("360001", "killed", "U.S. NHTSA (FARS)")]
    assert (rows[0]["day_of_week"], rows[0]["hour"], rows[0]["municipality"]) == ("1", "0", "Queens")  # 1 = Sunday
    assert (rows[1]["county"], rows[1]["hour"], rows[1]["weather1"]) == ("Nassau", "", "")  # 99 and "Not Reported" are unknown


def test_hexagons_stop_at_new_yorks_border(tmp_path):
    lat, lon = center("0,0", 7)
    for res in HEX_SIZES:
        folder = tmp_path / f"hex/r{res}"
        folder.mkdir(parents=True)
        (folder / "2024.json").write_text(json.dumps({"columns": ["hex", "crashes"], "rows": [["0,0", 5], ["40,0", 1]]}))
    con = _connect()
    con.sql(f"create table simple as select ST_MakeEnvelope({lon}, {lat - 1}, {lon + 0.1}, {lat + 1}) as geom")  # New York: everything to the east
    cuts = build_ny.hex_cuts(con, [tmp_path])
    assert list(cuts[7]) == ["0,0"]  # the far one keeps its shape
    [ring] = cuts[7]["0,0"]["coordinates"]
    assert max(x for x, _ in ring) == pytest.approx(lon, abs=1e-3) and min(x for x, _ in ring) < lon - 0.01
    con.sql(f"create or replace table simple as select ST_MakeEnvelope({lon - 0.1}, {lat - 1}, {lon + 0.1}, {lat + 1}) as geom")
    con.sql("drop table land")
    assert build_ny.hex_cuts(con, [tmp_path])[7]["0,0"] is None  # all of it is in New York


def test_hexagon_sizes_match_the_website():
    text = open("web/src/hexgrid.ts", encoding="utf-8").read()
    assert ", ".join(f"{k}: {v}" for k, v in HEX_SIZES.items()) in text
