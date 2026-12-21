"""The Connecticut stories count their numbers from the data, and refuse a story the data doesn't support."""

import duckdb
import pytest

from pipeline import tours_ct

COLUMNS = ("year, month, hour, county, municipality, illumination, pedestrian, deer_related, snow_slush_road, fatal_count, "
           "location_status, lat, lon")


def crash(year=2020, month=1, hour=17, county="Hartford", town="Hartford", light="Daylight", walk=0, deer=0, snow=0, fatal=0):
    return (year, month, hour, county, town, light, walk, deer, snow, fatal, "ok", 41.76, -72.67)


def stories(rows):
    con = duckdb.connect()
    con.sql(f"create table crashes as select * from (values {', '.join(map(str, rows))}) t({COLUMNS})")
    return {s["id"]: s for s in tours_ct.tours(con, 2019, 2020)}


# 2019: 11 crashes, 1 fatal. 2020: 10 crashes, 2 fatal.
GOOD = ([crash(2019)] * 10 + [crash(2019, light="Dark-Lighted", walk=1, fatal=1)]
        + [crash(month=11, deer=1, town="Simsbury")] * 2 + [crash(month=5, deer=1), crash(light="Dark-Not Lighted", walk=1, fatal=1),
           crash(light="Dark-Lighted", town="New Haven", county="New Haven", walk=1, fatal=1),
           crash(county="Litchfield", town="Kent", snow=1), crash(county="Litchfield", town="Kent")] + [crash()] * 3)


def test_story_numbers_come_from_the_data():
    s = stories(GOOD)
    text = lambda story, step: s[story]["steps"][step]["text"]  # noqa: E731
    assert text("deer", 0).startswith("From 2019 to 2020, 3 crashes began with hitting a deer. November had 2 of them")
    assert "from 5 PM to 6 PM had the most: 2" in text("deer", 1) and s["deer"]["steps"][1]["search"].endswith("&hour=17")
    assert text("deer", 2).startswith("Simsbury had more of them than any other town: 2.")
    assert "3 crashes happened in the dark, with or without streetlights: 14% of all" in text("dark", 0)
    assert "3 of the 3 fatal crashes (100%)" in text("dark", 0)
    assert text("walking", 1).startswith("Hartford had the most of any town, 2, then New Haven with 1.")
    assert "Litchfield County, in the northwest: 50.0%" in text("snow", 1)
    assert "In 2020 there were 1 fewer crashes (9% fewer), but 2 fatal ones." in text("2020", 1)


def test_stories_never_say_deaths():  # Connecticut counts crashes, not people (decision 91)
    words = " ".join(f"{s['title']} {s['summary']} " + " ".join(step["text"] for step in s["steps"]) for s in stories(GOOD).values())
    assert "death" not in words.lower() and "died" not in words.lower() and "killed" not in words.lower()


@pytest.mark.parametrize("extra, story", [
    ([crash(month=5, deer=1)] * 3, "deer story"), ([crash(fatal=1), crash(light="Dark-Lighted")] * 20, "dark story"),
    ([crash(snow=1, county="Fairfield", town="Norwalk")], "snow story"), ([crash()] * 5, "2020 story")])
def test_refuses_a_story_the_data_does_not_support(extra, story):
    with pytest.raises(AssertionError, match=story):
        stories(GOOD + extra)
