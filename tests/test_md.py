"""Maryland: the rules that turn the hand-downloaded files into the site's (small made-up files, no downloads), and its stories."""

import csv
import json

import duckdb
import pytest

from pipeline import build_md, hotspots_md, miles_md, summaries_md, tours_md

OLD = {"Reportnumber": "A1", "Crashdate": "7/4/2023", "Timeofcrash": "17:35", "Latitude": "39.3", "Longitude": "-76.6", "Reporttype": "Injury Crash",
       "CountyOfCrash": "Baltimore", "Lighting": "Dark No Lights", "Surfacecondition": "Ice", "Collisiontype": "Same Direction Rear End",
       "Schoolbusinvolvement": "01", "MaintenanceZone": "N", "Harmfuleventone": "Animal", "Harmfuleventtwo": "N/A", "Road Name": "6500 EASTERN AVE",
       "Route Number": "0", "Route Type": "County Road"}
NEW = {"Reportnumber": "B1", "Crashdate": "7/4/2024", "Crashtime": "17:35", "Latitude": "39.3", "Longitude": "-76.6",
       "Crash Severity Description": "Injury Crashes", "Crash County Description": "Baltimore County", "Light Description": "Dark - Not Lighted",
       "Surface Description": "Ice/Frost", "CollisionImpact Description": "Front to Rear", "SchoolBusRelated": "01", "Work Zone Crash": "No",
       "FirstHarmEvent Description": "Animal (live)", "SecondHarmEvent Description": "", "RoadName": "EASTERN AVE (WB/L)", "Route Number": "150",
       "RouteType Description": "MARYLAND ROUTE", "JunctionRelated Description": "Intersection or Related", "IntersectingRoadName": "OAK ST OAK ST (NB/L)"}


def write(path, base, changes):
    with path.open("w", newline="", encoding="utf-8-sig") as f:  # the real files start with the same invisible mark
        out = csv.DictWriter(f, list(base))
        out.writeheader()
        out.writerows({**base, "Reportnumber": f"{base['Reportnumber']}-{i}", **c} for i, c in enumerate(changes))


def build(tmp_path, old=({},), new=({},)):
    write(tmp_path / "reports_2019_2023.csv", OLD, old)
    write(tmp_path / "reports_2024.csv", NEW, new)
    build_md.build(tmp_path, tmp_path / "md.parquet", census=None)
    rel = duckdb.sql(f"select * from '{(tmp_path / 'md.parquet').as_posix()}' order by year, lat, hour")
    return [dict(zip(rel.columns, r)) for r in rel.fetchall()]


def test_the_old_and_the_new_report_give_the_same_words(tmp_path):
    old, new = build(tmp_path)
    for field in ("month", "hour", "county", "severity", "illumination", "road_condition", "street", "deer_related", "icy_road", "work_zone",
                  "school_bus", "fatal_count", "nonfatal_injury_count", "location_status"):
        assert old[field] == new[field], field
    assert (new["county"], new["street"], new["illumination"], new["hour"]) == ("Baltimore County", "EASTERN AVE", "Dark - Not Lighted", 17)
    assert (new["fatal_count"], new["nonfatal_injury_count"], new["deer_related"], new["weather1"]) == (0, 1, 1, None)
    assert (old["day_of_week"], new["day_of_week"]) == (3, 5)  # a Tuesday and a Thursday; 1 = Sunday
    assert (old["collision_type"], new["collision_type"]) == ("Same Direction Rear End", "Front to Rear")  # another list: not translated


def test_baltimore_city_is_not_baltimore_county(tmp_path):
    rows = build(tmp_path, [{}, {"CountyOfCrash": "Baltimore City", "Latitude": "39.31"}], [{}, {"Crash County Description": "Baltimore City", "Latitude": "39.31"}])
    assert [r["county"] for r in rows] == ["Baltimore County", "Baltimore City"] * 2


def test_midnight_is_real_and_99_99_is_unknown(tmp_path):
    rows = build(tmp_path, [{"Timeofcrash": "00:00", "Latitude": "39.1"}, {"Timeofcrash": "99:99", "Latitude": "39.2"}])
    assert [r["hour"] for r in rows[:2]] == [0, None]


def test_wrong_and_missing_map_points(tmp_path):
    rows = build(tmp_path, [{}], [{"Latitude": "38.953", "Longitude": "-77.338"}, {"Latitude": "39.219", "Longitude": "-76.665"}, {"Latitude": "45"},
                                  {"Latitude": "", "Longitude": ""}])
    assert [r["location_status"] for r in rows] == ["ok", "default_point", "default_point", "wrong_place", "missing"]


def test_no_report_number_and_no_exact_date_get_out(tmp_path):
    rows = build(tmp_path, [{}, {}], [{}])
    assert not {"day", "id", "Reportnumber", "Crashdate"} & set(rows[0])
    assert sorted(r["crn"] for r in rows) == ["2023-000001", "2023-000002", "2024-000001"]


@pytest.mark.parametrize("old, new, words", [
    ([{"Lighting": "Moonlight"}], [{}], "New words in Maryland's illumination"), ([{}], [{"SecondHarmEvent Description": "Meteor"}], "New words in Maryland's harm2"),
    ([{"Reporttype": "Fatal Crashes"}], [{}], "New words in Maryland's severity"),  # the new report's word in an old file
    ([{"Reportnumber": "X"}], [{"Reportnumber": "X"}], "twice"), ([{"Timeofcrash": "27:10"}], [{}], "impossible hour")])
def test_stops_on_a_new_word_or_a_repeated_crash(tmp_path, old, new, words):
    with pytest.raises(SystemExit, match=words):
        build(tmp_path, old, new)


def test_no_house_numbers_but_route_numbers_stay():
    for (road, route, kind), clean in {("6500 EASTERN AVE", "0", "County Road"): "EASTERN AVE", ("CRAIN HWY (SB/L)", "301", None): "CRAIN HWY",
            ("BALTO BELTWAY (INNER LOOP)", "695", None): "BALTO BELTWAY", ("NO NAME (SB/L)", "95", "INTERSTATE ROUTE"): "I-95", (None, "1", "UNITED STATE ROUTE"): "US 1",
            (None, "2", "Maryland Route"): "MD 2", ("NO NAME", "1234", "COUNTY ROAD"): None, (None, None, None): None, ("83 NORTH", "0", None): "83 NORTH",
            ("RAMP 4 FR MD 210 NB TO IS695", "0", "RAMP"): "RAMP 4 FR MD 210 NB TO I-695", ("142ND ST", "0", None): "142ND ST"}.items():
        assert build_md.road_name(road, route, kind) == clean, road


def test_a_hot_spot_counts_every_crash_near_the_corner_whatever_its_name(tmp_path):
    at = lambda lat, **c: {"Latitude": str(lat), **c}  # noqa: E731
    build(tmp_path, [{}], [at(39.3), at(39.3), at(39.3001, RoadName="OAK ST", IntersectingRoadName="EASTERN AVE"), at(39.3003, RoadName="", IntersectingRoadName="OLD OAK ST"),
                           at(39.302), at(39.3, **{"JunctionRelated Description": "Non-Junction"}), at(39.3, **{"Crash Severity Description": "Fatal Crashes"})])
    summaries_md.write_all(tmp_path / "md.parquet", tmp_path / "web", census=None)
    h = json.loads((tmp_path / "web/hotspots.json").read_text())
    assert [(s["crashes"], s["deaths"], s["injuries"], s["name"]) for s in h["spots"]] == [(5, 1, 4, "EASTERN AVE & OAK ST"), (1, 0, 1, "EASTERN AVE & OAK ST")]
    assert (h["from"], h["to"]) == (2024, 2024)  # the 2023 crash has no intersection
    by_year = json.loads((tmp_path / "web/by_year.json").read_text())
    assert dict(zip(by_year["columns"], by_year["rows"][1])) == {"year": 2024, "crashes": 7, "deaths": 1, "injuries": 6, "fatal_crashes": 1, "not_on_map": 0}
    assert "weather" not in json.loads((tmp_path / "web/labels.json").read_text())
    file = f"'{(tmp_path / 'web/crashes/2024.parquet').as_posix()}'"
    assert "cross_road" not in duckdb.sql(f"select * from {file}").columns
    assert duckdb.sql(f"select max(row_group_id) from parquet_metadata({file})").fetchall() == [(0,)]  # Near me privacy


def test_hot_spot_names():
    assert hotspots_md.once("ORLEANS ST ORLEANS ST (WB/L)") == "ORLEANS ST"
    assert hotspots_md.spot_name([("CRAIN HWY", "OAK ST"), ("CRAIN HWY", "OAK ST"), ("ROBERT CRAIN HWY", "OAK ST")]) == "CRAIN HWY & OAK ST"
    assert hotspots_md.spot_name([(None, "NO NAME")]) == "Unnamed intersection"


def miles_page(year, last="7", allegany="8"):
    row = lambda name, total: f"{name} " + " ".join(["0"] * 7 + ["0"] + ["0"] * 7 + [total, total])  # noqa: E731
    names = ["BALTIMORE CO.", "BALTIMORE CITY", "ST. MARY'S", "PRINCE GEORGE'S", *(f"COUNTY {chr(65 + i)}" for i in range(19))]
    return f"{year} ANNUAL VEHICLE MILES OF TRAVEL IN MILLIONS BY FUNCTIONAL CLASSIFICATION\nALLEGANY\n1 2 3 4 5 6 7 TOTAL\n" + "\n".join(
        [row("", allegany).strip(), *(row(n, "1,000") for n in names), row("GRAND TOTAL", last)]) + "\n"


def test_yearly_miles_become_daily_miles():
    found = miles_md.parse(miles_page(2016) + miles_page(2023, "23,008") + miles_page(2024, "23,010"))
    assert list(found) == [2023, 2024] and len(found[2024]) == 24  # 2016 is too old
    assert found[2024]["Allegany"] == 8 and {"Baltimore County", "Baltimore City", "St. Mary's", "Prince George's"} <= set(found[2024])
    assert (miles_md.daily(365, 2023), miles_md.daily(366, 2024)) == (1_000_000, 1_000_000)  # 2024 has 366 days
    with pytest.raises(AssertionError, match="not the table"):
        miles_md.parse(miles_page(2023, "30,000"))


def test_the_miles_in_git_match_the_states_total():
    with miles_md.CSV.open(encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    assert len(rows) == 24 * 7
    total = sum(int(r["daily_miles"]) for r in rows if r["year"] == "2025") * 365
    assert abs(total - 57_130_000_000) < 12_000_000  # "GRAND TOTAL 57,130", in millions, rounded per county


PEOPLE = {"Baltimore City": [5, 5], "Prince George's": [5, 5], "Montgomery": [5, 5], "Kent": [40, 40]}


def crash(month=3, county="Kent", town=None, light="Daylight", road="Dry", walk=0, animal=0, fatal=0):
    return (2024, month, 17, county, town, light, road, walk, animal, int(road == "Snow"), int(road == "Ice/Frost"), fatal, "ok", 39.3, -76.6)


def story_data(rows):
    con = duckdb.connect()
    con.execute("""create table crashes (year int, month int, hour int, county text, municipality text, illumination text, road_condition text, pedestrian int,
        deer_related int, snow_slush_road int, icy_road int, fatal_count int, location_status text, lat double, lon double)""")
    con.executemany(f"insert into crashes values ({', '.join('?' * 15)})", rows)
    return con


def test_stories_count_from_the_data_and_stop_when_untrue():
    dark = "Dark - Lighted"
    rows = [*[crash(7, "Worcester", "Ocean City")] * 6, *[crash(1, "Worcester", "Ocean City")] * 2, *[crash()] * 40, *[crash(11, animal=1)] * 5, *[crash(10, animal=1)] * 2,
            crash(2, animal=1), *[crash(1, "Garrett", road="Snow")] * 4, crash(1, "Garrett"), crash(1, "Allegany", road="Ice/Frost"), *[crash(1, "Allegany")] * 4,
            *[crash(county="Baltimore City", walk=1, light=dark)] * 4, *[crash(county="Prince George's", walk=1)] * 3, *[crash(county="Montgomery", walk=1)] * 2,
            *[crash(county="Montgomery", walk=1, light=dark, fatal=1)] * 1, crash(walk=1), crash(fatal=0)]
    stories = tours_md.tours(story_data(rows), 2024, 2024, PEOPLE)
    assert [s["id"] for s in stories] == ["beach", "winter", "animals", "walking", "dark"]
    beach, winter, animals, walking, _ = stories
    assert "8 crashes happened in Ocean City, and 6 of them (75%)" in beach["steps"][0]["text"]
    assert "4 of the 5 crashes in Garrett County" in winter["steps"][0]["text"]
    assert "8 crashes involved hitting an animal" in animals["steps"][0]["text"] and "10 of them (91%)" in walking["steps"][0]["text"]
    assert not any("deaths" in step["text"] for s in stories for step in s["steps"])
    with pytest.raises(AssertionError, match="beach story"):
        tours_md.tours(story_data([*rows, *[crash(2, "Worcester", "Ocean City")] * 9]), 2024, 2024, PEOPLE)
