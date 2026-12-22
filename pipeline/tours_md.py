"""The Maryland safety stories, written to web/public/data/md/tours.json by summaries_md.py (decision 114).

Same rules as the other states' (pipeline/tours.py): every number is counted here from the crash data, and each story's main
claim is checked. If new data ever stops supporting a claim, the build stops instead of publishing a wrong story.

- Maryland says whether a crash was fatal, not how many people died, so these stories say "fatal crashes", never "deaths".
- Police got a new crash report on January 1, 2024. The stories only use details whose yearly numbers run on smoothly across that
  date (docs/md/DATA_NOTES.md): the month, the place, animals, pedestrians, snow and ice, and "dark" with all its kinds of lighting
  together. Crash types, intersections and "dark without lights" changed too much. No I-95 story: ramps got a road type of their own.
"""

from pipeline.places import POP_YEARS
from pipeline.tours import MONTHS, _busiest_spot, _by_month, _one, _pct, _per_1000
from pipeline.tours_ct import _hour

MD_VIEW = {"center": [-77.1, 38.95], "zoom": 7.6}
SHORE_VIEW = {"center": [-75.25, 38.33], "zoom": 9.6}
WEST_VIEW = {"center": [-79.1, 39.57], "zoom": 9}
CITIES_VIEW = {"center": [-76.85, 39.1], "zoom": 9.2}
DARK = "illumination in ('Dark - Lighted', 'Dark - Not Lighted', 'Dark - Unknown Lighting')"  # same as `dark` in usStates.ts
SUMMER = "month in (6, 7, 8)"
WINTRY = "(snow_slush_road = 1 or icy_road = 1)"
URBAN = ("Baltimore City", "Prince George's", "Montgomery")
URBAN_SQL = "('Baltimore City', 'Prince George''s', 'Montgomery')"


def beach_story(con, years: str, span: str, link: str) -> dict:
    town, town_summer, rest, rest_summer = _one(con, f"""select count(*) filter (where municipality = 'Ocean City'),
        count(*) filter (where municipality = 'Ocean City' and {SUMMER}), count(*) filter (where municipality is distinct from 'Ocean City'),
        count(*) filter (where municipality is distinct from 'Ocean City' and {SUMMER}) from crashes where {years}""")
    # every single year, so one odd summer can't make the story
    by_year = con.sql(f"select avg(({SUMMER})::int) from crashes where {years} and municipality = 'Ocean City' group by year").fetchall()
    months = _by_month(con, f"{years} and municipality = 'Ocean City'")
    peak, low = max(months, key=months.get), min(months, key=months.get)
    county, share = _one(con, f"select county, avg(({SUMMER})::int) from crashes where {years} group by 1 order by 2 desc limit 1")
    assert all(s > 0.5 for (s,) in by_year) and peak in (6, 7, 8) and county == "Worcester", \
        "The beach story says more than half of Ocean City's crashes are in summer, every year, and Worcester has the biggest summer share: no longer true"
    return {
        "id": "beach", "title": "Summer in Ocean City",
        "summary": f"{_pct(town_summer, town)} of Ocean City's crashes were in June, July or August. In the rest of Maryland, {_pct(rest_summer, rest)}.",
        "steps": [
            {"text": f"From {span}, {town:,} crashes happened in Ocean City, and {town_summer:,} of them ({_pct(town_summer, town)}) were in June, "
                     f"July or August. In the rest of Maryland it was {_pct(rest_summer, rest)}. It was more than half in each of these years.",
             "search": link, "center": _busiest_spot(con, f"{years} and municipality = 'Ocean City'"), "zoom": 12.5},
            {"text": f"{MONTHS[peak - 1]} had the most: {months[peak]:,}. {MONTHS[low - 1]} had the fewest, {months[low]:,}. The data doesn't say how "
                     f"many people were in town, so it can't show why.",
             "search": link, **SHORE_VIEW},
            {"text": f"{county} County, where Ocean City is, had the biggest summer share of any county: {_pct(share, 1)}.",
             "search": link, **SHORE_VIEW},
        ],
    }


def winter_story(con, years: str, span: str, link: str) -> dict:
    counties = con.sql(f"""select county, count(*) filter (where {WINTRY}) as n, count(*), n / count(*) from crashes where {years}
                           group by 1 order by 4 desc""").fetchall()
    (first, n, crashes, share), (second, n2, _, share2), *others = counties
    ahead = con.sql(f"""select avg(({WINTRY})::int) filter (where county = 'Garrett') - avg(({WINTRY})::int) filter (where county <> 'Garrett')
                        from crashes where {years} and {WINTRY} is not null group by year""").fetchall()
    assert (first, second) == ("Garrett", "Allegany") and share > 2 * share2 and all(a > 0 for (a,) in ahead), \
        "The winter story says Garrett County has by far the biggest share of crashes on snow and ice, then Allegany: no longer true"
    return {
        "id": "winter", "title": "Snow in the mountains",
        "summary": f"{_pct(share, 1)} of Garrett County's crashes were on a snowy, slushy or icy road, the biggest share in Maryland.",
        "steps": [
            {"text": f"From {span}, {n:,} of the {crashes:,} crashes in Garrett County, in the far west, were on a road with snow, slush or ice: "
                     f"{_pct(share, 1)}. No other county came close. The map shows crashes on snow or slush.",
             "search": f"{link}&flags=snow_slush_road", **WEST_VIEW},
            {"text": f"Its neighbor Allegany County was second, with {_pct(share2, 1)} ({n2:,} crashes). In {others[-1][0]} it was "
                     f"{_pct(others[-1][3], 1)}. Crashes where the road surface wasn't recorded count as neither.",
             "search": f"{link}&flags=icy_road", **WEST_VIEW},
        ],
    }


def animal_story(con, years: str, span: str, link: str) -> dict:
    animal = f"{years} and deer_related = 1"
    months = _by_month(con, animal)
    total, peak, low = sum(months.values()), max(months, key=months.get), min(months, key=months.get)
    fall = months[10] + months[11]
    hour, at_hour = _one(con, f"select hour, count(*) from crashes where {animal} and month = {peak} and hour is not null group by 1 order by 2 desc, 1 limit 1")
    county, share = _one(con, f"select county, avg(deer_related) from crashes where {years} group by 1 order by 2 desc limit 1")
    assert peak == 11 and fall / total > 0.4, "The animal story says November has the most animal crashes, and the fall over 40%: no longer true"
    return {
        "id": "animals", "title": "Animals on the road",
        "summary": f"{_pct(fall, total)} of the crashes with an animal happened in October or November.",
        "steps": [
            {"text": f"From {span}, {total:,} crashes involved hitting an animal. The data doesn't say which animal. {MONTHS[peak - 1]} had "
                     f"{months[peak]:,} of them, the most of any month. {MONTHS[low - 1]} had the fewest, {months[low]:,}.",
             "search": f"{link}&flags=deer_related", **MD_VIEW},
            {"text": f"In {MONTHS[peak - 1]}, the hour from {_hour(hour)} to {_hour(hour + 1)} had the most: {at_hour:,}. The map shows animal "
                     f"crashes in that hour, in every month.",
             "search": f"{link}&flags=deer_related&hour={hour}", **MD_VIEW},
            {"text": f"{county} County had the biggest share: {_pct(share, 1)} of its crashes involved an animal.",
             "search": f"{link}&flags=deer_related", "center": _busiest_spot(con, f"{animal} and county = '{county.replace(chr(39), chr(39) * 2)}'"), "zoom": 10},
        ],
    }


def walking_story(con, years: str, span: str, link: str, population: dict[str, list[int]]) -> dict:
    total, fatal, fatal_dark, here = _one(con, f"""select count(*), sum(fatal_count), sum(fatal_count) filter (where {DARK}),
        count(*) filter (where county in {URBAN_SQL}) from crashes where {years} and pedestrian = 1""")
    all_crashes, all_dark, crashes, fatal_all = _one(con, f"select count(*), count(*) filter (where {DARK}), count(*), sum(fatal_count) from crashes where {years}")
    city, = _one(con, f"select count(*) from crashes where {years} and pedestrian = 1 and county = 'Baltimore City'")
    people = lambda places: sum(population[p][-1] for p in places)  # noqa: E731
    people_share = people(URBAN) / people(population)
    top = [c for (c,) in con.sql(f"select county from crashes where {years} and pedestrian = 1 group by 1 order by count(*) desc limit 3").fetchall()]
    assert sorted(top) == sorted(URBAN) and top[0] == "Baltimore City" and here / total > 1.2 * people_share, \
        "The walking story says Baltimore City, Prince George's and Montgomery have the most pedestrian crashes, more than their share of people: no longer true"
    assert fatal_dark / fatal > 0.6 > 1.5 * all_dark / all_crashes, "The walking story says most fatal pedestrian crashes happen in the dark: no longer true"
    return {
        "id": "walking", "title": "On foot in the city and its suburbs",
        "summary": f"{_pct(here, total)} of crashes with a pedestrian were in Baltimore City, Prince George's County and Montgomery County.",
        "steps": [
            {"text": f"From {span}, {total:,} crashes involved a pedestrian. {here:,} of them ({_pct(here, total)}) were in Baltimore City and in two "
                     f"counties next to Washington, D.C.: Prince George's and Montgomery. {_pct(people_share, 1)} of Marylanders live there "
                     f"(Census estimate for {POP_YEARS[-1]}).",
             "search": f"{link}&flags=pedestrian", **CITIES_VIEW},
            {"text": f"Baltimore City had the most: {city:,}. Zoom in to see where.",
             "search": f"{link}&flags=pedestrian", "center": _busiest_spot(con, f"{years} and pedestrian = 1 and county = 'Baltimore City'"), "zoom": 12.5},
            {"text": f"In all of Maryland, {fatal:,} crashes with a pedestrian were fatal, and {fatal_dark:,} of those ({_pct(fatal_dark, fatal)}) happened "
                     f"in the dark, with or without lights. Of all crashes, {_pct(all_dark, all_crashes)} did.",
             "search": f"{link}&sev=killed&flags=pedestrian,dark", **MD_VIEW},
        ],
    }


def dark_story(con, years: str, span: str, link: str) -> dict:
    crashes, fatal, dark, dark_fatal, day, day_fatal = _one(con, f"""select count(*), sum(fatal_count), count(*) filter (where {DARK}),
        sum(fatal_count) filter (where {DARK}), count(*) filter (where illumination = 'Daylight'), sum(fatal_count) filter (where illumination = 'Daylight')
        from crashes where {years}""")
    assert dark_fatal / fatal > 0.5 > dark / crashes and dark_fatal / dark > 1.5 * day_fatal / day, \
        "The dark story says a minority of crashes but most fatal ones happen in the dark: no longer true"
    return {
        "id": "dark", "title": "After dark",
        "summary": f"{_pct(dark, crashes)} of crashes happened in the dark, but {_pct(dark_fatal, fatal)} of fatal crashes did.",
        "steps": [
            {"text": f"From {span}, {dark:,} crashes happened in the dark, with or without lights: {_pct(dark, crashes)} of all crashes. They include "
                     f"{dark_fatal:,} of the {fatal:,} fatal crashes ({_pct(dark_fatal, fatal)}).",
             "search": f"{link}&sev=killed&flags=dark", **MD_VIEW},
            {"text": f"In the dark, {_per_1000(dark_fatal, dark)} of every 1,000 crashes were fatal. In daylight it was {_per_1000(day_fatal, day)}. "
                     f"The data doesn't say why.",
             "search": f"{link}&flags=dark", **MD_VIEW},
        ],
    }


def tours(con, first: int, last: int, population: dict[str, list[int]]) -> list[dict]:
    """`con` has a `crashes` table (data/processed/md_crashes.parquet). Years first..last are complete. population: {county: people by year}."""
    where = (f"year between {first} and {last}", f"{first} to {last}", f"?from={first}&to={last}")
    return [beach_story(con, *where), winter_story(con, *where), animal_story(con, *where), walking_story(con, *where, population), dark_story(con, *where)]
