"""California: the rules that turn the Highway Patrol's raw files into the site's (small made-up files, no downloads)."""

import csv
import gzip
import json
from pathlib import Path

import duckdb
import pytest

from pipeline import borders, build_ca, download_ca, miles_ca, places_ca, summaries_ca, tiles_ca
from tests.test_ct_ny import write

COLUMNS = [*download_ca.COLUMNS, download_ca.COPY]
# July 4, 2024, a Thursday
ROW = {c: "" for c in COLUMNS} | {
    "NCIC Code": "1005", "Crash Date Time": "07/04/2024 05:30:00 PM", "Crash Time Description": "1730", "City Name": "Fresno", "County Code": "10",
    "Collision Type Code": "D", "IsDeleted": "False", "IsHighwayRelated": "False", "MotorVehicleInvolvedWithCode": "C", "NumberInjured": "0",
    "NumberKilled": "0", "Weather 1": "CLEAR", "Road Condition 1": "NO UNUSUAL CONDITION", "LightingCode": "A", "Latitude": "36.74", "Longitude": "-119.79",
    "PedestrianActionCode": "A", "PrimaryRoad": "1234 MAIN ST", "RoadwaySurfaceCode": "A", "SecondaryRoad": "ELM AVE", download_ca.COPY: "1",
}


def build(tmp_path, *changes):
    # another minute each, so they aren't copies of one report
    write(tmp_path / "crashes_2024.csv.gz", [{**ROW, "Collision Id": str(1000 + i), "Crash Date Time": f"07/04/2024 05:{30 + i}:00 PM", **c}
                                             for i, c in enumerate(changes)], COLUMNS)
    build_ca.build(tmp_path, tmp_path / "ca.parquet", census=None)
    rel = duckdb.sql(f"select * from '{(tmp_path / 'ca.parquet').as_posix()}' order by crn")
    return [dict(zip(rel.columns, r)) for r in rel.fetchall()]


def test_one_crash(tmp_path):
    crash, = build(tmp_path, {})
    assert (crash["year"], crash["month"], crash["day_of_week"], crash["hour"]) == (2024, 7, 5, 17)  # 5 = Thursday
    assert (crash["severity"], crash["fatal_count"], crash["municipality"], crash["location_status"]) == ("Property Damage Only", 0, "Fresno", "ok")
    assert (crash["street"], crash["collision_type"], crash["pedestrian"], crash["highway"]) == ("MAIN ST", "Broadside", 0, 0)


def test_no_date_number_or_house_comes_through(tmp_path):
    crash, = build(tmp_path, {"Collision Id": "987654"})
    assert crash["crn"] == "2024-000001" and "987654" not in str(crash) and "1234" not in str(crash)
    assert not {"day", "moment", "id", "report_number"} & set(crash)


def test_how_bad_counts_people_and_blank_stays_unknown(tmp_path):
    fatal, hurt, blank = build(tmp_path, {"NumberKilled": "2", "NumberInjured": "1"}, {"NumberInjured": "3"}, {"NumberKilled": "", "NumberInjured": ""})
    assert [(r["severity"], r["fatal_count"], r["nonfatal_injury_count"]) for r in (fatal, hurt, blank)] == [
        ("Fatal", 2, 1), ("Injury", 0, 3), ("Not recorded", None, None)]  # never "no one was hurt"


def test_midnight_and_2500_are_unknown_hours(tmp_path):
    rows = build(tmp_path, {"Crash Time Description": "0000"}, {"Crash Time Description": "2500"}, {"Crash Time Description": "0005"})
    assert [r["hour"] for r in rows] == [None, None, 0]


def test_filters(tmp_path):
    dui, speed, bike, fog = build(tmp_path, {"Primary Collision Factor Violation": "23152(A)"}, {"Primary Collision Factor Violation": "22350"},
                                  {"MotorVehicleInvolvedWithCode": "G"}, {"Weather 2": "FOG/VISIBILITY"} | ({"Weather 1": "CLOUDY"}))
    assert (dui["alcohol_related"], dui["speeding_related"], speed["alcohol_related"], speed["speeding_related"]) == (1, 0, 0, 1)
    assert (bike["bicycle"], bike["pedestrian"], fog["fog"], dui["fog"]) == (1, 0, 1, 0)


def test_a_new_code_or_a_repeated_crash_stops_the_build(tmp_path):
    with pytest.raises(SystemExit, match="New codes"):
        build(tmp_path, {"Collision Type Code": "Z"})
    with pytest.raises(SystemExit, match="more than once"):
        build(tmp_path, {"Collision Id": "7"}, {"Collision Id": "7"})


def test_house_numbers_go_and_road_numbers_stay():
    for text, clean in {"1234 MAIN ST": "MAIN ST", "MAIN ST 1234": "MAIN ST", "MONA BLVD (11600 BLOCK)": "MONA BLVD", "HWY 111": "HWY 111",
                        "AVENUE 392": "AVENUE 392", "29 PALMS HWY": "29 PALMS HWY", "I-10 E/B (SAN BERNARDINO FWY)": "I-10 E/B (SAN BERNARDINO FWY)"}.items():
        assert build_ca.clean_street(text) == clean, text


def test_the_download_keeps_no_report_number_and_no_notes(tmp_path):
    header = [*download_ca.COLUMNS, "Report Number", "Notes\t"]
    path = tmp_path / "crashes_2024.csv.gz"
    rows = [",".join(header), ",".join(["x"] * len(download_ca.COLUMNS) + ["SECRET-1", "a note"]), ",".join(["x"] * len(download_ca.COLUMNS) + ["SECRET-1", "a note"])]
    assert download_ca.save_columns(rows, path) == 2
    with gzip.open(path, "rt", encoding="utf-8") as f:
        text = f.read()
    assert "SECRET" not in text and "a note" not in text
    assert [r[download_ca.COPY] for r in csv.DictReader(text.splitlines())] == ["1", "2"]


def test_the_site_files(tmp_path):
    build(tmp_path, {"NumberKilled": "1", "Latitude": "", "Longitude": ""}, {}, {"NumberKilled": "", "NumberInjured": ""})
    out = tmp_path / "web"
    summaries_ca.write_all(tmp_path / "ca.parquet", out, census=None)
    year = json.loads((out / "by_year.json").read_text())
    assert dict(zip(year["columns"], year["rows"][0])) == {"year": 2024, "crashes": 3, "deaths": 1, "injuries": 0, "fatal_crashes": 1, "not_on_map": 1, "not_counted_yet": 1}
    town = json.loads((out / "by_town.json").read_text())
    assert [dict(zip(town["columns"], r)) for r in town["rows"]] == [{"year": 2024, "municipality": "Fresno", "crashes": 3, "deaths": 1, "injuries": 0}]
    crashes = (out / "crashes" / "2024.parquet").as_posix()
    columns = {r[0] for r in duckdb.sql(f"describe select * from '{crashes}'").fetchall()}
    assert not {"police", "highway_patrol", "cross_street", "r5"} & columns
    assert duckdb.sql(f"select count(distinct row_group_id) from parquet_metadata('{crashes}')").fetchall() == [(1,)]  # Near me privacy
    points, = tiles_ca.export_points(tmp_path / "ca.parquet", tmp_path / "points")
    assert len(points.read_text().splitlines()) == 3  # the heading and the two crashes with a map point


def test_miles_in_both_layouts_of_the_report():
    text = "\n".join(["ALAMEDA TOTAL 216.09 3,741.41 3,957.50 1,582.94 31,021.85 32,604.79", "NAPA TOTAL 477.18 416.41 893.59", "RURAL URBANIZED TOTAL",
                      "0.00 61.96 61.96", "1,379.67 1,384.19 2,763.86", "74", "STATEWIDE TOTAL 1.00 2.00 3.00 4.00 5.00 35,368.65"])
    assert miles_ca.parse(text) == ({"Alameda": 32_604_790, "Napa": 2_763_860}, 35_368_650)


def test_the_miles_file_has_every_county_every_year():
    with miles_ca.CSV.open(encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    assert {int(r["year"]) for r in rows} == set(miles_ca.YEARS) and len(rows) == 58 * len(miles_ca.YEARS)


def test_city_names_match_the_census():
    for ours, census in {"La Canada Flintridge": "La Cañada Flintridge", "Mt. Shasta": "Mount Shasta", "Carmel": "Carmel-by-the-Sea"}.items():
        assert places_ca.city_key(ours) == places_ca.city_key(census)


def test_borders_but_no_hexagons():
    assert borders.STATES["06"] == "ca" and not any("06" in states for states in borders.CUTS.values())


@pytest.mark.skipif(not build_ca.PROCESSED.exists(), reason="needs the real California data")
def test_the_real_totals_are_near_the_official_ones():
    """Fatal crashes: the federal FARS count. 2016 also has the Highway Patrol's own Quick Collision Facts (docs/ca/DATA_NOTES.md)."""
    fars = {2016: 3540, 2017: 3569, 2018: 3485, 2019: 3427, 2020: 3673, 2021: 4196, 2022: 4218, 2023: 3826, 2024: 3583}
    ours = dict(duckdb.sql(f"select year, count(*) from '{build_ca.PROCESSED.as_posix()}' where severity = 'Fatal' group by 1").fetchall())
    for year, official in fars.items():
        assert abs(ours[year] / official - 1) < 0.04, year
    (crashes,), = duckdb.sql(f"select count(*) from '{build_ca.PROCESSED.as_posix()}' where year = 2016 and severity = 'Injury'").fetchall()
    assert abs(crashes / 195_347 - 1) < 0.005
