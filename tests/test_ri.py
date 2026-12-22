"""Rhode Island: only fatal crashes, from the federal FARS file. The shared steps are tested in test_nh.py (small made-up files, no downloads)."""

import csv
import gzip
import json

import duckdb
import pytest

from pipeline import borders, build_nh, build_ri, download_ny, download_ri

ROW = {"ST_CASE": "440001", "COUNTY": "1", "COUNTYNAME": "BRISTOL (1)", "MONTH": "7", "DAY_WEEK": "1", "HOUR": "0", "LATITUDE": "41.67", "LONGITUD": "-71.27",
       "TWAY_ID": "412 METACOM AVE", "FATALS": "1", "VE_TOTAL": "1", "LGT_CONDNAME": "Daylight", "WEATHERNAME": "Clear", "MAN_COLLNAME": "Angle"}


def build(tmp_path, *changes):
    with gzip.open(tmp_path / "fars_2023.csv.gz", "wt", newline="", encoding="utf-8") as f:
        out = csv.DictWriter(f, download_ny.FARS_COLUMNS)
        out.writeheader()
        out.writerows({**ROW, "ST_CASE": str(440001 + i), **c} for i, c in enumerate(changes))
    build_nh.build(tmp_path, tmp_path / "ri.parquet", "ri", "Rhode Island", build_ri.BOX)
    rel = duckdb.sql(f"select * from '{(tmp_path / 'ri.parquet').as_posix()}' order by crn")
    return [dict(zip(rel.columns, r)) for r in rel.fetchall()]


def test_house_numbers_are_cut_but_street_and_route_numbers_stay(tmp_path):
    rows = build(tmp_path, {}, {"TWAY_ID": "TWIN RIVER RD", "TWAY_ID2": "41 SOUTHWICK DR"}, {"TWAY_ID": "35 ST"}, {"TWAY_ID": "I-95 NORTH EXIT 40"})
    assert [r["street"] for r in rows] == ["METACOM AVE", "TWIN RIVER RD & SOUTHWICK DR", "35 ST", "I-95 NORTH EXIT 40"]


def test_a_bad_point_is_never_moved_or_shown(tmp_path):
    ok, missing, far = build(tmp_path, {}, {"LATITUDE": "77.7777", "LONGITUD": "777.7777"}, {"LATITUDE": "42.5"})
    assert [r["location_status"] for r in (ok, missing, far)] == ["ok", "missing", "outside_ri"]
    [points] = build_nh.write_all(tmp_path / "ri.parquet", tmp_path / "web", tmp_path / "points", "ri")
    assert [r["crn"] for r in csv.DictReader(points.open(encoding="utf-8"))] == ["440001"]
    assert json.loads((tmp_path / "web/by_year.json").read_text())["rows"] == [[2023, 3, 2]]  # still counted
    assert json.loads((tmp_path / "web/meta.json").read_text())["state"] == "RI"


def test_uses_its_own_word_list(tmp_path):
    with pytest.raises(SystemExit, match="Rhode Island.*ri_values.csv"):
        build(tmp_path, {"COUNTYNAME": "COOS (7)"})  # New Hampshire's


def test_its_number_and_no_hexagons():
    assert borders.STATES[download_ri.STATE] == "ri"
    assert not any(download_ri.STATE in states for states in borders.CUTS.values())
