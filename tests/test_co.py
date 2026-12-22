"""Colorado: the rules that turn CDOT's Excel files into the site's (small made-up files, no downloads)."""

import json
import re

import duckdb
import pytest

from pipeline import borders, build_co, hotspots_co, places_co, summaries_co

OLD_COLUMNS = [both[0] for both in build_co.COLUMNS.values()] + [c for old, _ in build_co.LISTS.values() for c in old if c != "ACCTYPE"]
NEW_COLUMNS = ["CUID"] + [both[1] for both in build_co.COLUMNS.values()] + [c for _, new in build_co.LISTS.values() for c in new if c != "Crash Type"]
# Thursday, July 4, 2019, the way each period writes it (43650 = that day in Excel)
OLD = dict.fromkeys(OLD_COLUMNS, "") | {
    "DATE": "43650", "TIME": "1725", "AGENCYNAME": "CSPD", "CITY": "COLORADO SPRINGS", "COUNTY": "EL PASO", "LATITUDE": "38.83", "LONGITUDE": "-104.82",
    "LOC_01": "HOVER ST S", "LINK": "AT", "LOC_02": "2900 BLK 10TH AVE", "VEHICLES": "2", "INJURY 04": "0", "INJURY 03": "0", "INJURY 02": "0", "INJURY 01": "0",
    "SYSTEM": "CITY STREET", "ROAD_DESC": "AT INTERSECTION", "ACCTYPE": "SIDESWIPE (SAME DIRECTION)", "WEATHER": "RAIN", "LIGHTING": "DARK-LIGHTED",
    "CONDITION": "ICY W/VIS ICY ROAD TREATMENT", "VEHICLE_1": "MOTORCYCLE", "DRIVER_1": "ALCOHOL INVOLVED"}
NEW = dict.fromkeys(NEW_COLUMNS, "") | {
    "Crash Date": "45477", "Crash Time": "17:25:00", "Agency Id": "DPD", "City": "COLORADO SPRINGS", "County": "EL PASO", "Latitude": "38.83", "Longitude": "-104.82",
    "Location 1": "S HOVER ST", "Link": "AT", "Location 2": "10TH AVE", "Total Vehicles": "2", "Injury 04": "0", "Injury 03": "0", "Injury 02": "0", "Injury 01": "0",
    "System Code": "City Street", "Road Description": "At Intersection", "Crash Type": "Sideswipe Same Direction", "Weather Condition": "Rain",
    "Lighting Conditions": "Dark – Lighted", "Road Condition": "Icy w/Visible Icy Road Treatment", "TU-1 Type": "Motorcycle", "TU-1 Alcohol Suspected": "Yes - SFST"}


def write(path, rows):
    con = duckdb.connect()
    con.install_extension("excel")
    con.load_extension("excel")
    con.execute("create table t (" + ", ".join(f'"{c}" text' for c in rows[0]) + ")")
    con.executemany(f"insert into t values ({', '.join('?' * len(rows[0]))})", [list(r.values()) for r in rows])
    con.execute(f"copy t to '{path.as_posix()}' (format xlsx, header true)")


def build(tmp_path, old=(), new=()):
    if old:
        write(tmp_path / "2019.xlsx", [{**OLD, **c} for c in old])
    if new:
        write(tmp_path / "2024.xlsx", [{**NEW, "CUID": str(i), **c} for i, c in enumerate(new)])
    build_co.build(tmp_path, tmp_path / "co.parquet", census=None)
    rel = duckdb.sql(f"select * from '{(tmp_path / 'co.parquet').as_posix()}' order by year, crn")
    return [dict(zip(rel.columns, r)) for r in rel.fetchall()]


def test_old_and_new_words_give_the_same_crash(tmp_path):
    old, new = build(tmp_path, [{}], [{}])
    same = {"crn": "", "year": 0}
    assert {**old, **same} == {**new, **same}
    assert (new["month"], new["day_of_week"], new["hour"], new["street"], new["severity"]) == (7, 5, 17, "S HOVER ST & 10TH AVE", "No Apparent Injury (O)")
    assert (new["illumination"], new["road_condition"], new["collision_type"]) == ("Dark - Lighted", "Icy", "Sideswipe Same Direction")
    assert (new["motorcycle"], new["alcohol_related"], new["icy_road"], new["intersection"], new["interstate"], new["urban"]) == (1, 1, 1, 1, 0, 1)


def test_time_zero_is_unknown_only_in_the_older_files(tmp_path):
    old, new = build(tmp_path, [{"TIME": "0000"}], [{"Crash Time": "00:00:00"}])
    assert (old["hour"], new["hour"]) == (None, 0)


def test_a_12_hour_clock_without_am_or_pm_gives_no_hour(tmp_path):
    # Colorado Springs' police wrote 3:00 for 3 PM until March 2024 (45352 = March 1, 45383 = April 1)
    rows = build(tmp_path, new=[{"Agency Id": "CSPD", "Crash Date": "45352", "Crash Time": "03:00:00"},
                                {"Agency Id": "CSPD", "Crash Date": "45383", "Crash Time": "03:00:00"}, {"Crash Date": "45352", "Crash Time": "03:00:00"}])
    assert sorted((r["month"], r["hour"]) for r in rows if r["hour"] is not None) == [(3, 3), (4, 3)]
    assert sum(r["hour"] is None for r in rows) == 1


def test_repeated_crashes(tmp_path):
    assert len(build(tmp_path, old=[{}, {}, {"VEHICLES": "3"}])) == 2  # no crash number: the same row twice is one crash
    with pytest.raises(SystemExit, match="more than once"):
        build(tmp_path, new=[{"CUID": "7"}, {"CUID": "7"}])


@pytest.mark.parametrize("column", ["Crash Type", "Weather Condition", "System Code", "TU-1 Type", "Second HE", "TU-2 Human Contributing Factor"])
def test_stops_on_a_new_word(tmp_path, column):
    with pytest.raises(SystemExit, match="New words in Colorado's"):
        build(tmp_path, new=[{column: "Spaceship"}])


def test_severity_and_location(tmp_path):
    rows = build(tmp_path, new=[{"Injury 04": "2", "Injury 03": "1"}, {"Injury 01": "3", "Latitude": "", "Longitude": ""}, {"Longitude": "-90"}])
    assert sorted(r["severity"] for r in rows) == ["Fatal Injury (K)", "No Apparent Injury (O)", "Possible Injury (C)"]
    assert sorted(r["location_status"] for r in rows) == ["missing", "ok", "outside_co"]
    assert sum(r["fatal_count"] for r in rows) == 2


def test_no_house_numbers_but_road_numbers_stay():
    for text, clean in {"10TH AVE 2900 BLK W": "W 10TH AVE", "7400 N ACADEMY BLVD": "N ACADEMY BLVD", "BIG ELK DR 786": "BIG ELK DR", "ARKANSAS DR E 15302": "E ARKANSAS DR",
                        "2900 BLOCK OF MAIN STREET": "MAIN ST", "HOVER ST S": "S HOVER ST", "BROADWAY S": "S BROADWAY", "AVENUE E": "AVENUE E", "NORTH AVENUE": "NORTH AVE",
                        "29 RD": "29 RD", "24 1/2 RD": "24 1/2 RD", "HWY 285": "HWY 285", "HIGHWAY 50": "HWY 50", "I-70": "I-70", "C-470": "C-470", "CR 330": "CR 330",
                        "W 32ND AVE": "W 32ND AVE", "12345 COUNTY ROAD 49": "COUNTY ROAD 49", "MM 142": None, "MM165": None, "2799 ST CLAIR AVE": "ST CLAIR AVE", "17 TH ST": "17 TH ST", "BRIARGATE PKWY [ ]/4804": "BRIARGATE PKWY [ ]", "W ALAMO PL 10864/10860": "W ALAMO PL", "D 1/2 RD": "D 1/2 RD", "123 1/2 MAIN ST": "MAIN ST", "UNKNOWN LOCATION": None, "123": None, "": None, None: None}.items():
        assert build_co.road_name(text) == clean, text


def test_denver_counts_once_and_unincorporated_places_are_outside_a_town(monkeypatch):
    lists = {"DENVER": "Denver", "SUMMIT": "Summit", "ADAMS": "Adams"}, {"DENVER": "Denver", "MOUNTCRESTEDBUTTE": "Mount Crested Butte", "AURORA": "Aurora"}
    key = places_co.key
    monkeypatch.setattr(places_co, "_lists", lambda folder: tuple({key(v): v for v in names.values()} for names in lists))
    assert places_co.names("DENVER", "DENVER") == ("Denver", None) == places_co.names("ADAMS", "DENVER")  # the city says it, not the county next to it
    assert places_co.names("ADAMS", "AURORA") == ("Adams", "Aurora")
    assert places_co.names("SUMMIT", "MT CRESTED BUTTE")[1] == "Mount Crested Butte"
    assert places_co.names("SUMMIT", "HIGHLANDS RANCH") == places_co.names("SUMMIT", None) == ("Summit", places_co.outside("Summit"))
    with pytest.raises(SystemExit, match="no county called"):
        places_co.names("NOWHERE", None)


def test_hot_spots_and_summaries(tmp_path):
    corner = {"Location 1": "I-225 NB ON RAMP", "Location 2": "COLFAX AVE E"}
    build(tmp_path, old=[{}], new=[corner, corner, {**corner, "Road Description": "Non-Intersection"}, {"Longitude": "-104.9", "Injury 04": "1"}])
    summaries_co.write_all(tmp_path / "co.parquet", tmp_path / "web", census=None)
    web = tmp_path / "web"
    spots = json.loads((web / "hotspots.json").read_text(encoding="utf-8"))
    assert (spots["from"], spots["method"]) == (2024, "roads")  # 2019 has too few points
    assert (spots["spots"][0]["name"], spots["spots"][0]["crashes"]) == ("I-225 & E COLFAX AVE", 2)
    by_year = json.loads((web / "by_year.json").read_text())
    assert dict(zip(by_year["columns"], by_year["rows"][1])) == {"year": 2024, "crashes": 4, "deaths": 1, "serious_injuries": 0, "fatal_crashes": 1, "not_on_map": 0}
    assert duckdb.sql(f"select count(distinct row_group_id) from parquet_metadata('{(web / 'crashes/2024.parquet').as_posix()}')").fetchall()[0][0] == 1
    columns = duckdb.sql(f"select * from '{(web / 'crashes/2024.parquet').as_posix()}'").columns
    assert not {"road", "cross_road", "day", "agency", "date"} & set(columns)


def test_town_counts_are_the_crashes_of_all_its_years(tmp_path):
    build(tmp_path, new=[{"Injury 04": "1", "Latitude": "", "Longitude": ""}, {}])  # one without a map point: it still counts for its town
    con = duckdb.connect()
    con.sql(f"create table crashes as select * from '{(tmp_path / 'co.parquet').as_posix()}'")
    square = {"type": "Polygon", "coordinates": [[[-105, 39], [-104.9, 39], [-104.9, 39.1], [-105, 39.1], [-105, 39]]]}
    towns = {"features": [{"properties": {"code": "COLORADO SPRINGS"}, "geometry": square}]}
    con.install_extension("spatial")
    summaries_co.add_town_counts(con, towns, [2024], {"COLORADO SPRINGS": "El Paso"})
    p = towns["features"][0]["properties"]
    assert (p["c2024"], p["f2024"], p["d2024"], p["s2024"], p["county"]) == (2, 1, 1, 0, "El Paso")
    assert p["flat_km2"] == pytest.approx(11.13 * 14.33, rel=0.01)  # the flat map stretches north-south by 1/cos(39.05)
    with pytest.raises(SystemExit, match="no outline"):
        summaries_co.add_town_counts(con, {"features": []}, [2024], {})


def test_ramps_are_named_by_their_highway():
    assert [hotspots_co.plain(r) for r in ("I-225 NB RAMPS INT", "PENA BLVD INBOUND", "E GVR BLVD", "MAIN ST", None)] == ["I-225", "PENA BLVD", "E GREEN VALLEY RANCH BLVD", "MAIN ST", None]


def test_colorado_has_hexagon_cuts():
    assert borders.STATES["08"] == "co" and borders.CUTS["co/hexcuts"] == ["08"] and "08" in borders.CUTS["hexcuts_all"]


def test_nothing_about_people_is_read():
    for column in [*OLD_COLUMNS, *NEW_COLUMNS]:
        assert not re.search(r"\bAGE(_|\b)|SEX|LICENSE|VIOLATION|CITATION|INSURANCE|SPEED|VIN\b", column.upper()), column
