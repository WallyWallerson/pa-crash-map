"""The Delaware safety stories, written to web/public/data/de/tours.json by summaries_de.py (decision 102).

Same rules as the other states' (pipeline/tours.py): every number is counted here from the crash data, and each story's main
claim is checked. If new data ever stops supporting a claim, the build stops instead of publishing a wrong story.

Delaware says whether a crash was fatal, not how many people died, so these stories say "fatal crashes", never "deaths".
"""

from pipeline.places_de import OUTSIDE
from pipeline.tours import MONTHS, _busiest_spot, _by_month, _one, _pct, _per_1000

DE_VIEW = {"center": [-75.45, 39.15], "zoom": 8.3}
SUSSEX_VIEW = {"center": [-75.35, 38.67], "zoom": 9.6}
DARK = "illumination in ('Dark-Lighted', 'Dark-Not Lighted', 'Dark-Unknown Lighting')"  # same as `dark` in usStates.ts
SUMMER = "month in (6, 7, 8)"
ALONE = "collision_type = 'Not a collision between two vehicles'"
LEAST = 200  # towns with fewer crashes than this swing too much by chance to be named for a share


def summer_story(con, years: str, span: str, link: str) -> dict:
    sussex, sussex_summer, rest, rest_summer = _one(con, f"""select count(*) filter (where county = 'Sussex'),
        count(*) filter (where county = 'Sussex' and {SUMMER}), count(*) filter (where county <> 'Sussex'),
        count(*) filter (where county <> 'Sussex' and {SUMMER}) from crashes where {years}""")
    months = _by_month(con, f"{years} and county = 'Sussex'")
    peak = max(months, key=months.get)
    # every single year, so one odd summer can't make the story
    by_year = con.sql(f"""select avg(({SUMMER})::int) filter (where county = 'Sussex')
        - avg(({SUMMER})::int) filter (where county <> 'Sussex') from crashes where {years} group by year""").fetchall()
    assert all(more > 0 for (more,) in by_year) and peak in (6, 7, 8), \
        "The summer story says Sussex County has a bigger summer share every year, and its peak in summer: no longer true"
    town, share, n = _one(con, f"""select municipality, avg(({SUMMER})::int), count(*) from crashes where {years} and county = 'Sussex'
        and municipality not like '{OUTSIDE}%' group by 1 having count(*) >= {LEAST} order by 2 desc, 1 limit 1""")
    return {
        "id": "summer", "title": "Summer in Sussex County",
        "summary": f"{_pct(sussex_summer, sussex)} of Sussex County's crashes were in June, July or August. In the other two counties, "
                   f"{_pct(rest_summer, rest)}.",
        "steps": [
            {"text": f"From {span}, {sussex:,} crashes happened in Sussex County, and {sussex_summer:,} of them ({_pct(sussex_summer, sussex)}) "
                     f"were in June, July or August. In New Castle and Kent counties together it was {_pct(rest_summer, rest)}. "
                     f"Sussex had the bigger summer share in each of these years.",
             "search": link, **SUSSEX_VIEW},
            {"text": f"{MONTHS[peak - 1]} had the most crashes of any month in Sussex County: {months[peak]:,}. The data doesn't say how much "
                     f"traffic there was, so it can't show why.",
             "search": link, **SUSSEX_VIEW},
            {"text": f"Of the county's towns with at least {LEAST} crashes, {town} had the biggest summer share: {_pct(share, 1)} of its "
                     f"{n:,} crashes.",
             "search": link, "center": _busiest_spot(con, f"{years} and municipality = '{town}'"), "zoom": 12.5},
        ],
    }


def deer_story(con, years: str, span: str, link: str) -> dict:
    deer = f"{years} and deer_related = 1"
    months = _by_month(con, deer)
    total, peak, low = sum(months.values()), max(months, key=months.get), min(months, key=months.get)
    counties = con.sql(f"""select county, count(*) filter (where deer_related = 1) as n, n / count(*) from crashes where {years}
                           group by 1 order by 2 desc""").fetchall()
    county, most, share = counties[0]
    assert peak == 11, "The deer story says November has the most deer crashes: the data no longer shows that"
    assert share == max(c[2] for c in counties), "The deer story says one county has both the most deer crashes and the biggest share: no longer true"
    lowest = min(counties, key=lambda c: c[2])
    return {
        "id": "deer", "title": "Deer season",
        "summary": f"{_pct(months[peak], total)} of the crashes with a deer as the main cause happened in {MONTHS[peak - 1]}.",
        "steps": [
            {"text": f"From {span}, police named a deer as the main cause of {total:,} crashes. {MONTHS[peak - 1]} had {months[peak]:,} of them, the "
                     f"most of any month. {MONTHS[low - 1]} had the fewest, {months[low]:,}. Crashes with another main cause aren't "
                     f"counted, even if a deer was there.",
             "search": f"{link}&flags=deer_related", **DE_VIEW},
            {"text": f"{county} County had the most: {most:,}, or {_pct(share, 1)} of all its crashes. In {lowest[0]} County it was {_pct(lowest[2], 1)}.",
             "search": f"{link}&flags=deer_related", "center": _busiest_spot(con, f"{deer} and county = '{county}'"), "zoom": 10},
        ],
    }


def rain_story(con, years: str, span: str, link: str) -> dict:
    crashes, wet, wet_alone, dry, dry_alone = _one(con, f"""select count(*), count(*) filter (where wet_road = 1),
        count(*) filter (where wet_road = 1 and {ALONE}), count(*) filter (where road_condition = 'Dry'),
        count(*) filter (where road_condition = 'Dry' and {ALONE}) from crashes where {years}""")
    fatal, = _one(con, f"select sum(fatal_count) from crashes where {years} and wet_road = 1")
    assert wet_alone / wet > 1.2 * dry_alone / dry, "The rain story says crashes without a second vehicle are more common on wet roads: no longer true"
    return {
        "id": "rain", "title": "Wet roads",
        "summary": f"{_pct(wet, crashes)} of crashes happened on a wet road, and more of those had no second moving vehicle.",
        "steps": [
            {"text": f"From {span}, {wet:,} crashes happened on a wet road: {_pct(wet, crashes)} of all crashes. {fatal:,} of them were fatal.",
             "search": f"{link}&flags=wet_road", **DE_VIEW},
            {"text": f"On wet roads, {_pct(wet_alone, wet)} of crashes were \"not a collision between two vehicles\", as Delaware puts it: for "
                     f"example, a car that hit a deer. On dry roads it was {_pct(dry_alone, dry)}. The data doesn't say why.",
             "search": f"{link}&flags=wet_road", **DE_VIEW},
        ],
    }


def dark_story(con, years: str, span: str, link: str) -> dict:
    crashes, fatal, unlit, unlit_fatal, day, day_fatal, walk, walk_dark = _one(con, f"""select count(*), sum(fatal_count),
        count(*) filter (where illumination = 'Dark-Not Lighted'), sum(fatal_count) filter (where illumination = 'Dark-Not Lighted'),
        count(*) filter (where illumination = 'Daylight'), sum(fatal_count) filter (where illumination = 'Daylight'),
        count(*) filter (where fatal_count = 1 and pedestrian = 1), count(*) filter (where fatal_count = 1 and pedestrian = 1 and {DARK})
        from crashes where {years}""")
    assert unlit_fatal / fatal > 2 * unlit / crashes and unlit_fatal / unlit > 2 * day_fatal / day, \
        "The dark story says crashes on dark roads without lights are fatal much more often: the data no longer shows that"
    assert walk_dark > walk / 2, "The dark story says most fatal pedestrian crashes happen in the dark: no longer true"
    return {
        "id": "dark", "title": "After dark",
        "summary": f"{_pct(unlit, crashes)} of crashes happened in the dark on a road without lights, but {_pct(unlit_fatal, fatal)} of fatal crashes did.",
        "steps": [
            {"text": f"From {span}, {unlit:,} crashes happened in the dark on a road without lights: {_pct(unlit, crashes)} of all crashes. They "
                     f"include {unlit_fatal:,} of the {fatal:,} fatal crashes ({_pct(unlit_fatal, fatal)}). The map shows fatal crashes in the "
                     f"dark, with or without lights.",
             "search": f"{link}&sev=killed&flags=dark", **DE_VIEW},
            {"text": f"There, {_per_1000(unlit_fatal, unlit)} of every 1,000 crashes were fatal. In daylight it was {_per_1000(day_fatal, day)}. "
                     f"The data doesn't say why.",
             "search": f"{link}&flags=dark", **DE_VIEW},
            {"text": f"{walk_dark:,} of the {walk:,} fatal crashes with a pedestrian happened in the dark, with or without lights "
                     f"({_pct(walk_dark, walk)}).",
             "search": f"{link}&sev=killed&flags=pedestrian,dark", **DE_VIEW},
        ],
    }


def tours(con, first: int, last: int) -> list[dict]:
    """`con` has a `crashes` table (data/processed/de_crashes.parquet). Years first..last are complete years."""
    where = (f"year between {first} and {last}", f"{first} to {last}", f"?from={first}&to={last}")
    return [summer_story(con, *where), deer_story(con, *where), rain_story(con, *where), dark_story(con, *where)]
