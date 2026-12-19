"""The Massachusetts tours count their numbers from the data, and refuse a story the data doesn't support."""

import duckdb
import pytest

from pipeline.tours_ma import tours

COLUMNS = "year, month, county, municipality, severity, pedestrian, icy_road, fatal_count, location_status, lat, lon"


def fake_crashes(rows):
    con = duckdb.connect()
    con.sql(f"create table crashes as select * from (values {', '.join(map(str, rows))}) t({COLUMNS})")
    return con


def crash(year=2020, month=1, county="WORCESTER", town="WORCESTER", fatal=False, walk=0, ice=0):
    return (year, month, county, town, "Fatal injury" if fatal else "Property damage only (none injured)", walk, ice,
            int(fatal), "ok", 42.36, -71.06)


# 2019: 8 crashes, 1 death. 2020: 7 crashes, 3 deaths.
GOOD = ([crash(2019, 12)] * 6 + [crash(2019, 1, fatal=True), crash(2019, 8, "DUKES", "TISBURY")]
        + [crash(2020, 7, "DUKES", "EDGARTOWN"), crash(2020, 7, "BARNSTABLE", "FALMOUTH"),
           crash(2020, 1, "BERKSHIRE", "PITTSFIELD", ice=1), crash(2020, 1, "BERKSHIRE", "PITTSFIELD"),
           crash(2020, 2, "SUFFOLK", "BOSTON", fatal=True, walk=1),
           crash(2020, 3, "SUFFOLK", "BOSTON", fatal=True), crash(2020, 12)])


def test_tour_numbers_come_from_the_data():
    islands, boston, ice, covid = tours(fake_crashes(GOOD), 2019, 2020)
    assert islands["steps"][0]["text"].startswith("From 2019 to 2020, Dukes County (Martha's Vineyard) had 2 crashes.")
    assert "busiest month was December, with 7 crashes" in islands["steps"][2]["text"]
    assert boston["steps"][0]["text"].startswith("From 2019 to 2020, 1 of Massachusetts' 3 deadly crashes involved a pedestrian (33%).")
    assert boston["steps"][1]["text"].startswith("In Boston it was 1 of 2 deadly crashes: 50%.")
    assert ice["steps"][1]["text"].startswith("The biggest share was in Berkshire County, in the west: 50.0%")
    assert covid["steps"][1]["text"].startswith("In 2020 there were 1 fewer crashes (12% fewer), but deaths went up to 2.")


def test_refuses_a_story_the_data_does_not_support():
    winter_vineyard = [r for r in GOOD if r[2] != "DUKES"] + [crash(2020, 1, "DUKES", "TISBURY")] * 2
    with pytest.raises(AssertionError, match="Tour 1"):
        tours(fake_crashes(winter_vineyard), 2019, 2020)
