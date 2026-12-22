"""The Vermont safety stories, written to web/public/data/vt/tours.json by summaries_vt.py (decision 114).

Same rules as the other states' (pipeline/tours.py): every number is counted here from the crash data, and each story's main
claim is checked. If new data ever stops supporting a claim, the build stops instead of publishing a wrong story.

Vermont says whether a crash was fatal, not how many people died, so these stories say "fatal crashes", never "deaths".
"""

from pipeline.tours import MONTHS, _busiest_spot, _by_month, _one, _pct, _per_1000

VT_VIEW = {"center": [-72.55, 43.9], "zoom": 7.3}
WINTER = "month in (12, 1, 2, 3)"
WEEKEND = "day_of_week in (1, 7)"
SNOW_OR_ICE = "(snow_slush_road = 1 or icy_road = 1)"
ALONE = "collision_type = 'Single Vehicle Crash'"
NIGHT = "illumination = 'Night'"  # Vermont's own hours, and the site's "Night" filter (usStates.ts)
LEAST = 150  # towns with fewer crashes than this swing too much by chance to be named for a share


def snow_story(con, years: str, span: str, link: str) -> dict:
    known, crashes, snow, snow_alone, dry, dry_alone, fatal = _one(con, f"""select count(*) filter (where road_condition <> 'Unknown'), count(*), count(*) filter (where {SNOW_OR_ICE}),
        count(*) filter (where {SNOW_OR_ICE} and {ALONE}), count(*) filter (where road_condition = 'Dry'),
        count(*) filter (where road_condition = 'Dry' and {ALONE}), sum(fatal_count) filter (where {SNOW_OR_ICE}) from crashes where {years}""")
    months = _by_month(con, f"{years} and {SNOW_OR_ICE}")
    peak = max(months, key=months.get)
    january, january_known = _one(con, f"select count(*) filter (where {SNOW_OR_ICE}), count(*) filter (where road_condition <> 'Unknown') from crashes where {years} and month = {peak}")
    assert snow_alone / snow > 1.5 * dry_alone / dry, "The snow story says single-vehicle crashes are much more common on snow and ice: no longer true"
    return {
        "id": "snow", "title": "Snow and ice",
        "summary": f"On snow, slush or ice, {_pct(snow_alone, snow)} of crashes involved a single vehicle. On dry roads, {_pct(dry_alone, dry)} did.",
        "steps": [
            {"text": f"From {span}, police wrote down the road surface for {known:,} of {crashes:,} crashes. {snow:,} of those ({_pct(snow, known)}) "
                     f"were on snow, slush or ice, and {fatal:,} of them were fatal. In {MONTHS[peak - 1]} it was {_pct(january, january_known)}. "
                     f"The map shows the snowy and slushy roads.",
             "search": f"{link}&flags=snow_slush_road", **VT_VIEW},
            {"text": f"{_pct(snow_alone, snow)} of the crashes on snow, slush or ice involved a single vehicle. On dry roads it was "
                     f"{_pct(dry_alone, dry)}. The map shows the icy roads.",
             "search": f"{link}&flags=icy_road", **VT_VIEW},
        ],
    }


def moose_story(con, years: str, span: str, link: str) -> dict:
    """Moose crashes are rare, so this one uses every complete year."""
    first, last = _one(con, f"select min(year), (select max(year) from crashes where {years}) from crashes")
    every, search = f"year between {first} and {last}", f"?from={first}&to={last}"
    moose, deer = (_by_month(con, f"{every} and {animal}_related = 1") for animal in ("moose", "deer"))
    n_moose, n_deer = sum(moose.values()), sum(deer.values())
    peak_moose, peak_deer = max(moose, key=moose.get), max(deer, key=deer.get)
    counties = con.sql(f"""select county, count(*) from crashes where {every} and moose_related = 1 and county is not null
                           group by 1 order by 2 desc, 1 limit 3""").fetchall()
    late, = _one(con, f"select count(*) from crashes where {every} and moose_related = 1 and hour between 20 and 23")
    spring = sum(moose.get(m, 0) for m in (4, 5, 6, 7))
    assert peak_deer == 11 and spring > n_moose / 2 and late > n_moose / 2, \
        "The moose story says deer crashes peak in November, and most moose crashes are in April to July and from 8 pm to midnight: no longer true"
    names = [f"{county} County ({n:,})" for county, n in counties]
    return {
        "id": "moose", "title": "Moose and deer",
        "summary": f"Crashes with deer peak in {MONTHS[peak_deer - 1]}. Crashes with moose peak in {MONTHS[peak_moose - 1]}.",
        "steps": [
            {"text": f"From {first} to {last}, {n_moose:,} crashes involved a moose. {spring:,} of them ({_pct(spring, n_moose)}) were in April, May, June "
                     f"or July, and {late:,} ({_pct(late, n_moose)}) between 8 pm and midnight.",
             "search": f"{search}&flags=moose_related", **VT_VIEW},
            {"text": f"{names[0]} had the most, then {names[1]} and {names[2]}.",
             "search": f"{search}&flags=moose_related", "center": [-71.95, 44.6], "zoom": 8.6},
            {"text": f"Crashes with a deer are more common: {n_deer:,} in the same years. {MONTHS[peak_deer - 1]} had {deer[peak_deer]:,} of them, the most of "
                     f"any month.",
             "search": f"{search}&flags=deer_related", **VT_VIEW},
        ],
    }


def winter_story(con, years: str, span: str, link: str) -> dict:
    share, weekend = _one(con, f"select avg(({WINTER})::int), avg(({WEEKEND})::int) filter (where {WINTER}) from crashes where {years}")
    towns = con.sql(f"""select municipality, count(*), count(*) filter (where {WINTER}) from crashes where {years} and municipality is not null
                        group by 1 having count(*) >= {LEAST} order by avg(({WINTER})::int) desc, 1 limit 3""").fetchall()
    names = [t[0] for t in towns]
    assert sorted(names) == ["Dover", "Ludlow", "Winhall"], f"The winter story names Ludlow, Dover and Winhall, but now it's {names}: read its words again"
    inside = f"municipality in ('Dover', 'Ludlow', 'Winhall') and {years}"
    n, n_winter, n_weekend = _one(con, f"select count(*), count(*) filter (where {WINTER}), count(*) filter (where {WINTER} and {WEEKEND}) from crashes where {inside}")
    by_year = con.sql(f"select avg(({WINTER})::int) from crashes where {inside} group by year").fetchall()
    assert all(one > 0.5 for (one,) in by_year) and n_weekend / n_winter > 1.3 * weekend, \
        "The winter story says most crashes in these towns are in winter, every year, and more on weekends than elsewhere: no longer true"
    return {
        "id": "winter", "title": "Ski season weekends",
        "summary": f"In Ludlow, Dover and Winhall, {_pct(n_winter, n)} of crashes were in December to March. In all of Vermont, {_pct(share, 1)}.",
        "steps": [
            {"text": f"From {span}, {_pct(share, 1)} of Vermont's crashes happened in December, January, February or March. Of the towns with at least {LEAST} "
                     f"crashes, three stand out: " + ", ".join(f"{t} ({_pct(w, c)} of {c:,})" for t, c, w in towns) +
                     ". Together, more than half of their crashes were in these four months in each of these years.",
             "search": link, "center": [-72.83, 43.15], "zoom": 9.3},
            {"text": f"{_pct(n_weekend, n_winter)} of their winter crashes were on a Saturday or Sunday. In all of Vermont it was {_pct(weekend, 1)}. "
                     f"These towns are near ski areas (Okemo is in Ludlow, Mount Snow in Dover), but the data doesn't say where anyone was going.",
             "search": link, "center": _busiest_spot(con, f"{years} and municipality = 'Ludlow'"), "zoom": 12},
        ],
    }


def night_story(con, years: str, span: str, link: str) -> dict:
    crashes, fatal, night, night_fatal, day, day_fatal, drinking = _one(con, f"""select count(*), sum(fatal_count), count(*) filter (where {NIGHT}),
        sum(fatal_count) filter (where {NIGHT}), count(*) filter (where illumination = 'Day'), sum(fatal_count) filter (where illumination = 'Day'),
        count(*) filter (where {NIGHT} and fatal_count = 1 and alcohol_related = 1) from crashes where {years}""")
    country, country_fatal, town, town_fatal = _one(con, f"""select count(*) filter (where county <> 'Chittenden'),
        sum(fatal_count) filter (where county <> 'Chittenden'), count(*) filter (where county = 'Chittenden'),
        sum(fatal_count) filter (where county = 'Chittenden') from crashes where {years} and {NIGHT}""")
    assert night_fatal / night > 1.5 * day_fatal / day and country_fatal / country > 1.5 * town_fatal / town, \
        "The night story says night crashes are fatal more often, most of all outside Chittenden County: no longer true"
    return {
        "id": "night", "title": "After dark",
        "summary": f"{_pct(night, crashes)} of crashes happened at night, but {_pct(night_fatal, fatal)} of the fatal crashes did.",
        "steps": [
            {"text": f"From {span}, {night:,} crashes happened at night: {_pct(night, crashes)} of all crashes. They include {night_fatal:,} of the {fatal:,} fatal "
                     f"crashes ({_pct(night_fatal, fatal)}). Vermont calls 6 pm to 7 am night from October to March, and 8 pm to 6 am from April to September.",
             "search": f"{link}&sev=killed&flags=night", **VT_VIEW},
            {"text": f"At night, {_per_1000(night_fatal, night)} of every 1,000 crashes were fatal. By day it was {_per_1000(day_fatal, day)}. In {drinking:,} of the "
                     f"{night_fatal:,} fatal night crashes, the data lists alcohol.",
             "search": f"{link}&sev=killed&flags=night,alcohol_related", **VT_VIEW},
            {"text": f"In Chittenden County, around Burlington, {_per_1000(town_fatal, town)} of every 1,000 night crashes were fatal. In the rest of Vermont it was "
                     f"{_per_1000(country_fatal, country)}. The data doesn't say why.",
             "search": f"{link}&flags=night", "center": [-73.1, 44.45], "zoom": 9.3},
        ],
    }


def tours(con, first: int, last: int) -> list[dict]:
    """`con` has a `crashes` table (data/processed/vt_crashes.parquet). Years first..last are complete years."""
    where = (f"year between {first} and {last}", f"{first} to {last}", f"?from={first}&to={last}")
    return [snow_story(con, *where), moose_story(con, *where), winter_story(con, *where), night_story(con, *where)]
