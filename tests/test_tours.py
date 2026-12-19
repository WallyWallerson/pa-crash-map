"""The safety stories count their numbers from the data, and refuse to tell a story the data doesn't support.
Made-up crashes only."""

import duckdb
import pytest

from pipeline import tours

DEFAULTS = {
    "year": 2020, "month": 6, "county": 2, "deer_related": 0, "pedestrian": 0, "severity": 0, "fatal_count": 0,
    "location_status": "ok", "lat": 40.44, "lon": -79.99, "snow_slush_road": 0, "icy_road": 0, "sv_run_off_rd": 0,
    "motorcycle": 0, "illumination": 1, "intersection": 0, "collision_type": 1, "running_red_lt": 0, "running_stop_sign": 0,
}


def crash(**values):
    return DEFAULTS | values


def fake_crashes(rows):
    con = duckdb.connect()
    cols = list(DEFAULTS)
    values = ", ".join("(" + ", ".join(repr(r[c]) for c in cols) + ")" for r in rows)
    con.sql(f"create table crashes as select * from (values {values}) t({', '.join(cols)})")
    return con


YEARS, SPAN, LINK = "year between 2019 and 2020", "2019 to 2020", "?from=2019&to=2020"
NAMES = {2: "Allegheny", 67: "Philadelphia"}
PEOPLE = {2: 1_250_000, 67: 1_600_000}


def texts(story):
    return [step["text"] for step in story["steps"]]


def test_deer():
    con = fake_crashes([crash()] * 7 + [crash(deer_related=1, month=11)] * 2 + [crash(deer_related=1, month=5)])
    t = texts(tours.deer_story(con, YEARS, SPAN, LINK, NAMES))
    assert t[0].startswith("From 2019 to 2020, 3 crashes involved hitting a deer or a deer in the road: 30%")
    assert "November alone had 2" in t[1]
    with pytest.raises(AssertionError, match="Tour 1"):
        tours.deer_story(fake_crashes([crash(deer_related=1, month=5)]), YEARS, SPAN, LINK, NAMES)


def test_snow_and_ice():
    rows = ([crash(snow_slush_road=1, month=1, sv_run_off_rd=1)] * 3 + [crash(snow_slush_road=1, month=12)]
            + [crash()] * 9 + [crash(sv_run_off_rd=1)] + [crash(icy_road=1, month=2, sv_run_off_rd=1)] * 2)
    t = texts(tours.snow_ice_story(fake_crashes(rows), YEARS, SPAN, LINK))
    assert t[0] == ("From 2019 to 2020, 4 crashes happened on roads covered in snow or slush. 100% of them were "
                    "from November to March, and January had the most (3).")
    assert t[1].startswith("On those roads, 75% of crashes were a single vehicle running off the road. "
                           "On roads without snow, slush or ice it was 10%.")
    assert t[2].startswith("Icy roads: 2 crashes in those years") and t[2].endswith("100% of them were a single vehicle running off the road.")
    with pytest.raises(AssertionError, match="November to March"):
        tours.snow_ice_story(fake_crashes([crash(snow_slush_road=1, month=7, sv_run_off_rd=1), crash()]), YEARS, SPAN, LINK)
    few_off_road = [crash(snow_slush_road=1, month=1, sv_run_off_rd=1)] * 2 + [crash(snow_slush_road=1, month=1)] * 3 + [crash()] * 10
    with pytest.raises(AssertionError, match="most snowy-road"):  # 40%: more than elsewhere, but not "most"
        tours.snow_ice_story(fake_crashes(few_off_road), YEARS, SPAN, LINK)


def test_motorcycles():
    rows = [crash()] * 18 + [crash(fatal_count=1)] + [crash(motorcycle=1, month=7, fatal_count=1)]
    t = texts(tours.motorcycle_story(fake_crashes(rows), YEARS, SPAN, LINK))
    assert t[0] == ("From 2019 to 2020, 1 crashes involved at least one motorcycle: 5% of all crashes. "
                    "But 1 people died in them: 50% of everyone killed in a crash.")
    assert t[1] == "That's 1000.0 deaths per 1,000 motorcycle crashes, compared with 52.6 per 1,000 crashes without a motorcycle."
    with pytest.raises(AssertionError, match="far more than their share"):
        tours.motorcycle_story(fake_crashes([crash(fatal_count=1), crash(motorcycle=1, month=7)]), YEARS, SPAN, LINK)


def test_after_dark():
    rows = ([crash()] * 6 + [crash(illumination=6)] + [crash(fatal_count=1)] + [crash(illumination=2, fatal_count=1)]
            + [crash(illumination=3, pedestrian=1, severity=1, fatal_count=1)])
    t = texts(tours.dark_story(fake_crashes(rows), YEARS, SPAN, LINK))
    assert t[0].startswith("From 2019 to 2020, 3 crashes (30%) happened in the dark")
    assert t[0].endswith("2 people died in them: 67% of everyone killed in a crash.")
    assert t[1] == ("Crashes in the dark had 666.7 deaths per 1,000 crashes; in daylight, 142.9. "
                    "On dark roads with no streetlights it was 1000.0.")
    assert t[2].endswith("1 of the 1 deaths in them (100%) happened in the dark, compared with 67% of all crash deaths.")
    with pytest.raises(AssertionError, match="deadlier"):
        tours.dark_story(fake_crashes([crash(fatal_count=1), crash(illumination=2, pedestrian=1)]), YEARS, SPAN, LINK)
    with pytest.raises(AssertionError, match="a third"):  # 2 of 10 in the dark: not "a third of the crashes"
        tours.dark_story(fake_crashes(rows[:6] + rows[7:]), YEARS, SPAN, LINK)


def test_intersections():
    rows = ([crash(intersection=1, collision_type=4, running_red_lt=1)] * 3 + [crash(intersection=1)]
            + [crash()] * 5 + [crash(collision_type=4), crash(fatal_count=1)])
    t = texts(tours.intersection_story(fake_crashes(rows), YEARS, SPAN, LINK))
    assert t[0].startswith("From 2019 to 2020, 4 crashes (36%) happened at an intersection")
    assert t[1].startswith("75% of intersection crashes were angle crashes") and t[1].endswith("14% were.")
    assert t[2].startswith("PennDOT's data records a driver running a red light in 3 intersection crashes, and running a stop sign in 0.")
    with pytest.raises(AssertionError, match="angle crashes"):
        tours.intersection_story(fake_crashes([crash(intersection=1), crash(collision_type=4)]), YEARS, SPAN, LINK)
    few_angle = [crash(intersection=1, collision_type=4)] * 2 + [crash(intersection=1)] * 3 + [crash()] * 5
    with pytest.raises(AssertionError, match="most of its crashes"):  # 40%: not "most"
        tours.intersection_story(fake_crashes(few_angle), YEARS, SPAN, LINK)


def test_2020_and_walking():
    rows = ([crash(year=2019)] * 7 + [crash(year=2019, severity=1, fatal_count=1)] + [crash(severity=1, fatal_count=2)]
            + [crash()] * 3 + [crash(county=67, pedestrian=1, severity=1, fatal_count=1, lat=39.95, lon=-75.16)] * 2
            + [crash(pedestrian=1, severity=1, fatal_count=1)])
    con = fake_crashes(rows)
    covid = texts(tours.covid_story(con))
    assert covid[1].startswith("In 2020 there were 1 fewer crashes (12% fewer), but deaths went UP to 5.")
    walk = texts(tours.walking_story(con, YEARS, SPAN, LINK, PEOPLE))
    assert walk[1].startswith("2 of them (67%) were in Philadelphia, which has 56% of Pennsylvania's people.")
    # the last step zooms to the busiest hexagon: the one holding both Philadelphia crashes (39.95, -75.16)
    lon, lat = tours.walking_story(con, YEARS, SPAN, LINK, PEOPLE)["steps"][2]["center"]
    assert abs(lat - 39.95) < 0.03 and abs(lon - -75.16) < 0.03
    with pytest.raises(AssertionError, match="Tour 2"):
        tours.covid_story(fake_crashes([crash(year=2019), crash(fatal_count=1)] * 1 + [crash()]))


def test_every_story_has_an_id_and_its_links_use_real_filters():
    rows = ([crash(year=2019)] * 40 + [crash(year=2019, severity=1, fatal_count=1, illumination=3)]
            + [crash()] * 8 + [crash(illumination=3)] * 22  # about a third in the dark, as the dark story says
            + [crash(deer_related=1, month=11)] * 2
            + [crash(snow_slush_road=1, icy_road=1, month=1, sv_run_off_rd=1)]
            + [crash(motorcycle=1, fatal_count=2, severity=1)]
            + [crash(illumination=2, pedestrian=1, severity=1, fatal_count=1, county=67)]
            + [crash(intersection=1, collision_type=4)])
    stories = tours.tours(fake_crashes(rows), 2019, 2020, NAMES, PEOPLE)
    assert [s["id"] for s in stories] == ["deer", "snow-ice", "motorcycles", "dark", "intersections",
                                          "walking-philadelphia", "2020"]
    assert set(tours.MATCH) <= {s["id"] for s in stories}  # every story a crash can link to exists


def test_story_ids_for_a_crash():
    con = fake_crashes([crash(), crash(motorcycle=1, illumination=3), crash(pedestrian=1, county=67)])
    ids = [r[0] for r in con.sql(f"select {tours.story_ids_sql()} from crashes").fetchall()]
    assert ids == ["", "motorcycles,dark", "walking-philadelphia"]
