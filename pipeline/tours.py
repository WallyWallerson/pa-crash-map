"""The safety stories (called "tours" in the code since Stage 6), written to web/public/data/tours.json by
summaries.py. Stage 6 made the first 3; Stage 10 added snow and ice, motorcycles, the dark, and intersections.

Every number in a story is counted here from the crash data, and each story's main claim is checked:
if new data ever stops supporting it, the build stops with an error instead of publishing a wrong story.
Stories use the 5 newest COMPLETE years (the newest year is still preliminary, decision 9).
Each one describes a pattern across many crashes, never one particular crash.

Each step: the words, the website settings as a link would have them (?from=...&flags=...), and where the map goes.

MATCH says which crashes a story is about, so a clicked crash (or hot spot) can link to it. Its columns are
all checked against the data dictionary (docs/DATA_NOTES.md, pipeline/codes.py).
"""

from collections import Counter

from pipeline import hexgrid

PA_VIEW = {"center": [-77.6, 40.95], "zoom": 6.6}
PHILADELPHIA, ALLEGHENY = 67, 2
DARK = "illumination in (2, 3, 6)"  # PennDOT lighting codes: dark - no streetlights, dark - streetlights, dark - unknown
SNOW_OR_ICE = "(snow_slush_road = 1 or icy_road = 1)"

# story id -> which crashes it's about (SQL on the crashes table). The 2020 story is about a year, not a kind of crash.
MATCH = {
    "deer": "deer_related = 1",
    "snow-ice": SNOW_OR_ICE,
    "motorcycles": "motorcycle = 1",
    "dark": DARK,
    "intersections": "intersection = 1",
    "walking-philadelphia": f"pedestrian = 1 and county = {PHILADELPHIA}",
}

MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October",
          "November", "December"]


def _pct(part: float, whole: float) -> str:
    return f"{100 * part / whole:.0f}%"


def _per_1000(deaths: float, crashes: float) -> str:
    return f"{1000 * deaths / crashes:.1f}"


def _one(con, sql: str):
    return con.sql(sql).fetchall()[0]


def _busiest_spot(con, where: str) -> list[float]:
    """The middle of the ~5 km² hexagon (the map's own grid, size 7) with the most matching crashes,
    as [longitude, latitude]."""
    rows = con.sql(f"select lat, lon from crashes where location_status = 'ok' and {where}").fetchall()
    busiest, _ = Counter(hexgrid.cell(lat, lon, 7) for lat, lon in rows).most_common(1)[0]
    lat, lon = hexgrid.center(busiest, 7)
    return [round(lon, 4), round(lat, 4)]


def _by_month(con, where: str) -> dict[int, int]:
    return dict(con.sql(f"select month, count(*) from crashes where {where} and month is not null group by 1").fetchall())


def deer_story(con, years: str, span: str, link: str, county_names: dict[int, str]) -> dict:
    all_crashes, deer, deer_deaths = _one(con, f"""select count(*), count(*) filter (where deer_related = 1),
        coalesce(sum(fatal_count) filter (where deer_related = 1), 0) from crashes where {years}""")
    by_month = _by_month(con, f"{years} and deer_related = 1")
    peak = max(by_month, key=by_month.get)
    fall = sum(by_month.get(m, 0) for m in (10, 11, 12))
    assert peak in (10, 11, 12), "Tour 1 says deer crashes peak in the fall: the data no longer shows that"
    top_county, top_n = _one(con, f"""select county, count(*) from crashes where {years} and deer_related = 1
        group by 1 order by 2 desc limit 1""")
    return {
        "id": "deer",
        "title": "Deer season",
        "summary": "Why the fall is the worst time for deer crashes.",
        "steps": [
            {"text": f"From {span}, {deer:,} crashes involved hitting a deer or a deer in the road: "
                     f"{_pct(deer, all_crashes)} of all crashes. {deer_deaths:,} people died in them.",
             "search": f"{link}&flags=deer_related", **PA_VIEW},
            {"text": f"They pile up in the fall. {MONTHS[peak - 1]} alone had {by_month[peak]:,}, and October to December "
                     f"together had {_pct(fall, deer)} of the year's deer crashes in just 3 months.",
             "search": f"{link}&flags=deer_related", **PA_VIEW},
            {"text": f"{county_names[top_county]} County had the most: {top_n:,}. Open the Charts tab to see "
                     f"the other counties.",
             "search": f"{link}&flags=deer_related",
             "center": _busiest_spot(con, f"{years} and deer_related = 1 and county = {top_county}"), "zoom": 9},
        ],
    }


def snow_ice_story(con, years: str, span: str, link: str) -> dict:
    """Snow- or slush-covered roads, then icy roads (PennDOT's SNOW_SLUSH_ROAD and ICY_ROAD flags)."""
    snow_where = f"{years} and snow_slush_road = 1"
    snow, snow_off_road = _one(con, f"""select count(*), count(*) filter (where sv_run_off_rd = 1)
        from crashes where {snow_where}""")
    other, other_off_road = _one(con, f"""select count(*), count(*) filter (where sv_run_off_rd = 1)
        from crashes where {years} and not {SNOW_OR_ICE}""")
    by_month = _by_month(con, snow_where)
    winter = sum(by_month.get(m, 0) for m in (11, 12, 1, 2, 3))
    peak = max(by_month, key=by_month.get)
    assert winter / snow >= 0.9, "The snow story says nearly all snowy-road crashes are November to March: no longer true"
    assert snow_off_road / snow > 2 * other_off_road / other, \
        "The snow story says running off the road is much more common on snowy roads: no longer true"
    assert snow_off_road / snow > 0.5, \
        "The snow story's summary says most snowy-road crashes are one vehicle leaving the road: no longer true"
    ice, ice_off_road = _one(con, f"""select count(*), count(*) filter (where sv_run_off_rd = 1)
        from crashes where {years} and icy_road = 1""")
    snow_link = f"{link}&flags=snow_slush_road"
    return {
        "id": "snow-ice",
        "title": "Snow and ice",
        "summary": "On snowy roads, most crashes are one vehicle leaving the road.",
        "steps": [
            {"text": f"From {span}, {snow:,} crashes happened on roads covered in snow or slush. "
                     f"{_pct(winter, snow)} of them were from November to March, and {MONTHS[peak - 1]} had the most "
                     f"({by_month[peak]:,}).",
             "search": snow_link, **PA_VIEW},
            {"text": f"On those roads, {_pct(snow_off_road, snow)} of crashes were a single vehicle running off the road. "
                     f"On roads without snow, slush or ice it was {_pct(other_off_road, other)}.",
             "search": snow_link,
             "center": _busiest_spot(con, snow_where), "zoom": 9},
            {"text": f"Icy roads: {ice:,} crashes in those years (a road can be both icy and snowy, so some crashes are "
                     f"in both counts). {_pct(ice_off_road, ice)} of them were a single vehicle running off the road.",
             "search": f"{link}&flags=icy_road", **PA_VIEW},
        ],
    }


def motorcycle_story(con, years: str, span: str, link: str) -> dict:
    all_crashes, all_deaths, moto, moto_deaths = _one(con, f"""select count(*), sum(fatal_count),
        count(*) filter (where motorcycle = 1), coalesce(sum(fatal_count) filter (where motorcycle = 1), 0)
        from crashes where {years}""")
    other, other_deaths = all_crashes - moto, all_deaths - moto_deaths
    assert moto_deaths / all_deaths > 3 * moto / all_crashes, \
        "The motorcycle story says motorcycle crashes have far more than their share of deaths: no longer true"
    by_month = _by_month(con, f"{years} and motorcycle = 1")
    peak = max(by_month, key=by_month.get)
    season = sum(by_month.get(m, 0) for m in range(5, 10))
    assert 5 <= peak <= 9, "The motorcycle story says motorcycle crashes peak from May to September: no longer true"
    moto_link = f"{link}&flags=motorcycle"
    return {
        "id": "motorcycles",
        "title": "Motorcycles",
        "summary": "Few of the crashes, many of the deaths.",
        "steps": [
            {"text": f"From {span}, {moto:,} crashes involved at least one motorcycle: {_pct(moto, all_crashes)} of all "
                     f"crashes. But {moto_deaths:,} people died in them: {_pct(moto_deaths, all_deaths)} of everyone "
                     f"killed in a crash.",
             "search": f"{moto_link}&show=deaths", **PA_VIEW},
            {"text": f"That's {_per_1000(moto_deaths, moto)} deaths per 1,000 motorcycle crashes, compared with "
                     f"{_per_1000(other_deaths, other)} per 1,000 crashes without a motorcycle.",
             "search": f"{moto_link}&sev=killed", **PA_VIEW},
            {"text": f"Motorcycle crashes follow the riding season: {_pct(season, moto)} were from May to September, "
                     f"and {MONTHS[peak - 1]} had the most ({by_month[peak]:,}).",
             "search": moto_link, **PA_VIEW},
        ],
    }


def dark_story(con, years: str, span: str, link: str) -> dict:
    all_crashes, all_deaths, dark, dark_deaths = _one(con, f"""select count(*), sum(fatal_count),
        count(*) filter (where {DARK}), coalesce(sum(fatal_count) filter (where {DARK}), 0) from crashes where {years}""")
    day, day_deaths = _one(con, f"select count(*), sum(fatal_count) from crashes where {years} and illumination = 1")
    no_lights, no_lights_deaths = _one(con, f"select count(*), sum(fatal_count) from crashes where {years} and illumination = 2")
    assert dark_deaths / dark > day_deaths / day, "The dark story says crashes in the dark are deadlier: no longer true"
    assert 0.28 <= dark / all_crashes < 0.39 and dark_deaths / all_deaths > dark / all_crashes, \
        "The dark story's summary says about a third of crashes, and a bigger share of the deaths: no longer true"
    walk_deaths, walk_dark_deaths = _one(con, f"""select sum(fatal_count), coalesce(sum(fatal_count) filter (where {DARK}), 0)
        from crashes where {years} and pedestrian = 1""")
    assert walk_dark_deaths / walk_deaths > 0.5, \
        "The dark story says most deaths in crashes with a pedestrian were in the dark: no longer true"
    dark_link = f"{link}&flags=dark"
    return {
        "id": "dark",
        "title": "After dark",
        "summary": "A third of the crashes, a bigger share of the deaths.",
        "steps": [
            {"text": f"From {span}, {dark:,} crashes ({_pct(dark, all_crashes)}) happened in the dark, as the crash "
                     f"report recorded the lighting. {dark_deaths:,} people died in them: {_pct(dark_deaths, all_deaths)} "
                     f"of everyone killed in a crash.",
             "search": f"{dark_link}&show=deaths", **PA_VIEW},
            {"text": f"Crashes in the dark had {_per_1000(dark_deaths, dark)} deaths per 1,000 crashes; in daylight, "
                     f"{_per_1000(day_deaths, day)}. On dark roads with no streetlights it was "
                     f"{_per_1000(no_lights_deaths, no_lights)}.",
             "search": f"{dark_link}&sev=killed", **PA_VIEW},
            {"text": f"Crashes with a pedestrian lean even more toward the dark: {walk_dark_deaths:,} of the "
                     f"{walk_deaths:,} deaths in them ({_pct(walk_dark_deaths, walk_deaths)}) happened in the dark, "
                     f"compared with {_pct(dark_deaths, all_deaths)} of all crash deaths.",
             "search": f"{dark_link},pedestrian&sev=killed",
             "center": _busiest_spot(con, f"{years} and {DARK} and pedestrian = 1 and severity = 1"), "zoom": 11},
        ],
    }


def intersection_story(con, years: str, span: str, link: str) -> dict:
    all_crashes, all_deaths, at, at_deaths, at_angle, other_angle, red, stop = _one(con, f"""select count(*),
        sum(fatal_count), count(*) filter (where intersection = 1),
        coalesce(sum(fatal_count) filter (where intersection = 1), 0),
        count(*) filter (where intersection = 1 and collision_type = 4),
        count(*) filter (where intersection = 0 and collision_type = 4),
        count(*) filter (where intersection = 1 and running_red_lt = 1),
        count(*) filter (where intersection = 1 and running_stop_sign = 1)
        from crashes where {years}""")
    away = all_crashes - at
    assert at_angle / at > 2 * other_angle / away, \
        "The intersection story says angle crashes are far more common at intersections: no longer true"
    assert at_angle / at > 0.5, "The intersection story's summary says most of its crashes are angle crashes: no longer true"
    at_link = f"{link}&flags=intersection"
    return {
        "id": "intersections",
        "title": "Intersections",
        "summary": "Most crashes at intersections are angle crashes.",
        "steps": [
            {"text": f"From {span}, {at:,} crashes ({_pct(at, all_crashes)}) happened at an intersection, as PennDOT "
                     f"marks it. {at_deaths:,} people died in them ({_pct(at_deaths, all_deaths)} of all crash deaths).",
             "search": at_link, **PA_VIEW},
            {"text": f"{_pct(at_angle, at)} of intersection crashes were angle crashes (one vehicle striking another at "
                     f"an angle). Away from intersections, {_pct(other_angle, away)} were.",
             "search": at_link, **PA_VIEW},
            {"text": f"PennDOT's data records a driver running a red light in {red:,} intersection crashes, and running a "
                     f"stop sign in {stop:,}. The Hot spots tab lists the intersections with the most crashes.",
             "search": at_link,
             "center": _busiest_spot(con, f"{years} and intersection = 1"), "zoom": 11},
        ],
    }


def covid_story(con) -> dict:
    (c19, d19), (c20, d20) = con.sql("""select count(*), sum(fatal_count) from crashes where year in (2019, 2020)
                                        group by year order by year""").fetchall()
    assert c20 < c19 and d20 > d19, "Tour 2 says 2020 had fewer crashes but more deaths: the data no longer shows that"
    return {
        "id": "2020",
        "title": "2020: fewer crashes, more deaths",
        "summary": "Crashes went down in 2020. Deaths went up.",
        "steps": [
            {"text": f"In 2019, PennDOT counted {c19:,} crashes and {d19:,} deaths. The map shows where people died.",
             "search": "?from=2019&to=2019&show=deaths", **PA_VIEW},
            {"text": f"In 2020 there were {c19 - c20:,} fewer crashes ({_pct(c19 - c20, c19)} fewer), but deaths went "
                     f"UP to {d20:,}. That's {_per_1000(d19, c19)} deaths per 1,000 crashes in 2019 and "
                     f"{_per_1000(d20, c20)} in 2020. The crashes that did happen were deadlier.",
             "search": "?from=2020&to=2020&show=deaths", **PA_VIEW},
            {"text": "Try Compare → Two years with 2019 and 2020 to see when in the week the difference was.",
             "search": "?from=2019&to=2020&show=deaths", **PA_VIEW},
        ],
    }


def walking_story(con, years: str, span: str, link: str, county_population: dict[int, int]) -> dict:
    where = f"{years} and pedestrian = 1 and severity = 1"  # fatal crashes that involved a pedestrian
    n, deaths = _one(con, f"select count(*), sum(fatal_count) from crashes where {where}")
    phl, alg = (_one(con, f"select count(*) from crashes where {where} and county = {c}")[0] for c in (PHILADELPHIA, ALLEGHENY))
    people = sum(county_population.values())
    assert phl / n > county_population[PHILADELPHIA] / people, \
        "Tour 3 says Philadelphia has more than its share of these crashes: the data no longer shows that"
    walk_link = f"{link}&sev=killed&flags=pedestrian"
    return {
        "id": "walking-philadelphia",
        "title": "Walking in Philadelphia",
        "summary": "Where crashes with people on foot turn deadly.",
        "steps": [
            {"text": f"From {span}, {n:,} crashes with a pedestrian involved killed someone ({deaths:,} people died).",
             "search": walk_link, **PA_VIEW},
            {"text": f"{phl:,} of them ({_pct(phl, n)}) were in Philadelphia, which has "
                     f"{_pct(county_population[PHILADELPHIA], people)} of Pennsylvania's people. "
                     f"Allegheny County, home of Pittsburgh, had {alg:,}.",
             "search": walk_link, "center": [-75.13, 40.0], "zoom": 10.5},
            {"text": "Here is the area with the most. Each red-orange dot is one of these crashes: click one to read about it.",
             "search": walk_link, "center": _busiest_spot(con, f"{where} and county = {PHILADELPHIA}"), "zoom": 13.5},
        ],
    }


def tours(con, first: int, last: int, county_names: dict[int, str], county_population: dict[int, int]) -> list[dict]:
    """`con` has a `crashes` table. Years first..last are the complete years the stories talk about."""
    years = f"year between {first} and {last}"
    span = f"{first} to {last}"
    link = f"?from={first}&to={last}"
    return [
        deer_story(con, years, span, link, county_names),
        snow_ice_story(con, years, span, link),
        motorcycle_story(con, years, span, link),
        dark_story(con, years, span, link),
        intersection_story(con, years, span, link),
        walking_story(con, years, span, link, county_population),
        covid_story(con),
    ]


def story_ids_sql() -> str:
    """SQL for a comma-separated list of the stories a crash matches, like 'motorcycles,dark' ('' for none).
    The map tiles carry it, so clicking a crash can link to its stories without loading anything."""
    cases = ", ".join(f"case when {where} then '{story}' end" for story, where in MATCH.items())
    return f"concat_ws(',', {cases})"
