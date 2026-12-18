"""The guided tours count their numbers from the data, and refuse to tell a story the data doesn't support."""

import duckdb
import pytest

from pipeline.tours import tours

COLUMNS = "year, month, county, deer_related, pedestrian, severity, fatal_count, location_status, lat, lon"


def fake_crashes(rows):
    con = duckdb.connect()
    con.sql(f"create table crashes as select * from (values {', '.join(map(str, rows))}) t({COLUMNS})")
    return con


# (year, month, county, deer, pedestrian, severity, deaths, location, lat, lon)
DEER_NOV = (2020, 11, 2, 1, 0, 0, 0, "ok", 40.44, -79.99)
DEER_MAY = (2020, 5, 2, 1, 0, 0, 0, "ok", 40.44, -79.99)
PLAIN = (2019, 3, 2, 0, 0, 0, 0, "ok", 40.44, -79.99)
FATAL_2019 = (2019, 3, 2, 0, 0, 1, 1, "ok", 40.44, -79.99)
FATAL_2020 = (2020, 3, 2, 0, 0, 1, 2, "ok", 40.44, -79.99)
WALK_PHL = (2020, 6, 67, 0, 1, 1, 1, "ok", 39.95, -75.16)
WALK_PGH = (2020, 6, 2, 0, 1, 1, 1, "ok", 40.44, -79.99)
NAMES = {2: "Allegheny", 67: "Philadelphia"}
PEOPLE = {2: 1_250_000, 67: 1_600_000}


def test_tour_numbers_come_from_the_data():
    # 2019: 8 crashes, 1 death. 2020: 7 crashes, 5 deaths. 3 deer crashes (2 in November), 3 deadly ones with a pedestrian.
    con = fake_crashes([PLAIN] * 7 + [FATAL_2019, DEER_NOV, DEER_NOV, DEER_MAY, FATAL_2020, WALK_PHL, WALK_PHL, WALK_PGH])
    deer, covid, walk = tours(con, 2019, 2020, NAMES, PEOPLE)
    assert deer["steps"][0]["text"].startswith("From 2019 to 2020, 3 crashes involved hitting a deer or a deer in the road: 20%")
    assert "November alone had 2" in deer["steps"][1]["text"]
    assert covid["steps"][1]["text"].startswith("In 2020 there were 1 fewer crashes (12% fewer), but deaths went UP to 5.")
    assert walk["steps"][1]["text"].startswith("2 of them (67%) were in Philadelphia, which has 56% of Pennsylvania's people.")
    # the last step zooms to the busiest hexagon: the one holding both Philadelphia crashes (39.95, -75.16)
    lon, lat = walk["steps"][2]["center"]
    assert abs(lat - 39.95) < 0.03 and abs(lon - -75.16) < 0.03


def test_refuses_a_story_the_data_does_not_support():
    con = fake_crashes([DEER_MAY, DEER_NOV, DEER_NOV, PLAIN, FATAL_2020, WALK_PHL])  # 2019 has fewer crashes than 2020
    with pytest.raises(AssertionError, match="Tour 2"):
        tours(con, 2019, 2020, NAMES, PEOPLE)
