"""Stage 6: the 3 guided tours, written to web/public/data/tours.json by summaries.py.

Every number in a tour is counted here from the crash data, and each story's main claim is checked:
if new data ever stops supporting it, the build stops with an error instead of publishing a wrong story.
Tours use the 5 newest COMPLETE years (the newest year is still preliminary, decision 9).

Each step: the words, the website settings as a link would have them (?from=...&flags=...), and where the map goes.
"""

from collections import Counter

from pipeline import hexgrid

PA_VIEW = {"center": [-77.6, 40.95], "zoom": 6.6}
PHILADELPHIA, ALLEGHENY = 67, 2


def _pct(part: float, whole: float) -> str:
    return f"{100 * part / whole:.0f}%"


def _one(con, sql: str):
    return con.sql(sql).fetchall()[0]


def _busiest_spot(con, where: str) -> list[float]:
    """The middle of the ~5 km² hexagon (the map's own grid, size 7) with the most matching crashes,
    as [longitude, latitude]."""
    rows = con.sql(f"select lat, lon from crashes where location_status = 'ok' and {where}").fetchall()
    busiest, _ = Counter(hexgrid.cell(lat, lon, 7) for lat, lon in rows).most_common(1)[0]
    lat, lon = hexgrid.center(busiest, 7)
    return [round(lon, 4), round(lat, 4)]


def tours(con, first: int, last: int, county_names: dict[int, str], county_population: dict[int, int]) -> list[dict]:
    """`con` has a `crashes` table. Years first..last are the complete years the tours talk about."""
    years = f"year between {first} and {last}"
    span = f"{first} to {last}"
    link = f"?from={first}&to={last}"

    # 1. Deer
    all_crashes, deer, deer_deaths = _one(con, f"""select count(*), count(*) filter (where deer_related = 1),
        coalesce(sum(fatal_count) filter (where deer_related = 1), 0) from crashes where {years}""")
    by_month = dict(con.sql(f"select month, count(*) from crashes where {years} and deer_related = 1 group by 1").fetchall())
    peak = max(by_month, key=by_month.get)
    fall = sum(by_month.get(m, 0) for m in (10, 11, 12))
    assert peak in (10, 11, 12), "Tour 1 says deer crashes peak in the fall: the data no longer shows that"
    top_county, top_n = _one(con, f"""select county, count(*) from crashes where {years} and deer_related = 1
        group by 1 order by 2 desc limit 1""")
    month_name = {10: "October", 11: "November", 12: "December"}[peak]
    deer_tour = {
        "title": "Deer season",
        "summary": "Why the fall is the worst time for deer crashes.",
        "steps": [
            {"text": f"From {span}, {deer:,} crashes involved hitting a deer or a deer in the road: "
                     f"{_pct(deer, all_crashes)} of all crashes. {deer_deaths:,} people died in them.",
             "search": f"{link}&flags=deer_related", **PA_VIEW},
            {"text": f"They pile up in the fall. {month_name} alone had {by_month[peak]:,}, and October to December "
                     f"together had {_pct(fall, deer)} of the year's deer crashes in just 3 months.",
             "search": f"{link}&flags=deer_related", **PA_VIEW},
            {"text": f"{county_names[top_county]} County had the most: {top_n:,}. Open the Charts tab to see "
                     f"the other counties.",
             "search": f"{link}&flags=deer_related",
             "center": _busiest_spot(con, f"{years} and deer_related = 1 and county = {top_county}"), "zoom": 9},
        ],
    }

    # 2. 2020: fewer crashes, more deaths
    (c19, d19), (c20, d20) = con.sql("""select count(*), sum(fatal_count) from crashes where year in (2019, 2020)
                                        group by year order by year""").fetchall()
    assert c20 < c19 and d20 > d19, "Tour 2 says 2020 had fewer crashes but more deaths: the data no longer shows that"
    covid_tour = {
        "title": "2020: fewer crashes, more deaths",
        "summary": "Crashes went down in 2020. Deaths went up.",
        "steps": [
            {"text": f"In 2019, PennDOT counted {c19:,} crashes and {d19:,} deaths. The map shows where people died.",
             "search": "?from=2019&to=2019&show=deaths", **PA_VIEW},
            {"text": f"In 2020 there were {c19 - c20:,} fewer crashes ({_pct(c19 - c20, c19)} fewer), but deaths went "
                     f"UP to {d20:,}. That's {1000 * d19 / c19:.1f} deaths per 1,000 crashes in 2019 and "
                     f"{1000 * d20 / c20:.1f} in 2020. The crashes that did happen were deadlier.",
             "search": "?from=2020&to=2020&show=deaths", **PA_VIEW},
            {"text": "Try Compare → Two years with 2019 and 2020 to see when in the week the difference was.",
             "search": "?from=2019&to=2020&show=deaths", **PA_VIEW},
        ],
    }

    # 3. People walking in Philadelphia
    where = f"{years} and pedestrian = 1 and severity = 1"  # fatal crashes that involved a pedestrian
    n, deaths = _one(con, f"select count(*), sum(fatal_count) from crashes where {where}")
    phl, alg = (_one(con, f"select count(*) from crashes where {where} and county = {c}")[0] for c in (PHILADELPHIA, ALLEGHENY))
    people = sum(county_population.values())
    assert phl / n > county_population[PHILADELPHIA] / people, \
        "Tour 3 says Philadelphia has more than its share of these crashes: the data no longer shows that"
    walk_link = f"{link}&sev=killed&flags=pedestrian"
    walk_tour = {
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
    return [deer_tour, covid_tour, walk_tour]
