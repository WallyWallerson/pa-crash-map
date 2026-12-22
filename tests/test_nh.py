"""New Hampshire: only fatal crashes, from the federal FARS file (small made-up files, no downloads)."""

import csv
import gzip
import io
import json
import zipfile

import duckdb
import pytest

from pipeline import borders, build_nh, download_nh, download_ny

ROW = {"ST_CASE": "330001", "COUNTY": "11", "COUNTYNAME": "HILLSBOROUGH (11)", "MONTH": "4", "DAY_WEEK": "2", "HOUR": "0", "LATITUDE": "42.99",
       "LONGITUD": "-71.46", "TWAY_ID": "SR-28", "TWAY_ID2": "MU-SILVER ST", "FATALS": "2", "VE_TOTAL": "1", "LGT_CONDNAME": "Dark - Lighted",
       "WEATHERNAME": "Reported as Unknown", "MAN_COLLNAME": "Angle"}


def build(tmp_path, *changes, year=2023):
    with gzip.open(tmp_path / f"fars_{year}.csv.gz", "wt", newline="", encoding="utf-8") as f:
        out = csv.DictWriter(f, download_ny.FARS_COLUMNS)
        out.writeheader()
        out.writerows({**ROW, "ST_CASE": str(330001 + i), **c} for i, c in enumerate(changes))
    build_nh.build(tmp_path, tmp_path / "nh.parquet")
    rel = duckdb.sql(f"select * from '{(tmp_path / 'nh.parquet').as_posix()}' order by year, crn")
    return [dict(zip(rel.columns, r)) for r in rel.fetchall()]


def test_words_and_places(tmp_path):
    ok, missing, far = build(tmp_path, {}, {"LATITUDE": "77.7777", "LONGITUD": "777.7777", "HOUR": "99"}, {"LATITUDE": "40.0"})
    assert (ok["severity"], ok["fatal_count"], ok["hour"], ok["county"]) == ("killed", 2, 0, "Hillsborough")  # hour 0 = midnight
    assert (ok["street"], ok["weather1"]) == ("SR-28 & SILVER ST", None)  # MU- = a city's road, not part of the name
    assert missing["hour"] is None  # 99 = unknown
    assert [r["location_status"] for r in (ok, missing, far)] == ["ok", "missing", "outside_nh"]


def test_stops_on_a_new_word_or_a_repeated_crash(tmp_path):
    with pytest.raises(SystemExit, match="New words"):
        build(tmp_path, {"WEATHERNAME": "Raining frogs"})
    with pytest.raises(SystemExit, match="more than once"):
        build(tmp_path, {"ST_CASE": "7"}, {"ST_CASE": "7"})
    with pytest.raises(SystemExit, match="without a death"):
        build(tmp_path, {"FATALS": "0"})


def test_the_same_number_in_another_year_is_another_crash(tmp_path):
    build(tmp_path, {}, year=2022)
    assert [r["year"] for r in build(tmp_path, {}, year=2023)] == [2022, 2023]


def test_the_site_never_gets_a_number_for_all_crashes(tmp_path):
    build(tmp_path, {}, {"LATITUDE": "77.7777"})
    [points] = build_nh.write_all(tmp_path / "nh.parquet", tmp_path / "web", tmp_path / "points")
    by_year = json.loads((tmp_path / "web/by_year.json").read_text())
    assert by_year == {"columns": ["year", "fatal_crashes", "not_on_map"], "rows": [[2023, 2, 1]]}  # no "crashes"
    assert json.loads((tmp_path / "web/meta.json").read_text())["preliminary_year"] == 2023
    assert [r["crn"] for r in csv.DictReader(points.open(encoding="utf-8"))] == ["330001"]  # only the one with a map point


def test_only_the_crash_table_and_only_this_state(tmp_path, monkeypatch):
    def fake_download(_, path):
        with zipfile.ZipFile(path, "w") as z:
            text = io.StringIO()
            out = csv.DictWriter(text, ["STATE", *download_ny.FARS_COLUMNS])
            out.writeheader()
            out.writerows([{**ROW, "STATE": "33"}, {**ROW, "STATE": "36", "ST_CASE": "360001"}])
            z.writestr("FARS/accident.csv", text.getvalue())
            z.writestr("FARS/person.csv", "AGE\n50\n")
    monkeypatch.setattr(download_ny.urllib.request, "urlretrieve", fake_download)
    for state, number in ((download_nh.STATE, "330001"), (None, "360001")):  # New York stays the usual one
        assert download_ny.fars(2023, tmp_path / "x.csv.gz", *([state] if state else [])) == 1
        rows = list(csv.DictReader(gzip.open(tmp_path / "x.csv.gz", "rt", encoding="utf-8")))
        assert [r["ST_CASE"] for r in rows] == [number] and list(rows[0]) == download_ny.FARS_COLUMNS


def test_has_an_outline_but_no_hexagons():
    assert borders.STATES["33"] == "nh"
    assert not any("33" in states for states in borders.CUTS.values())
