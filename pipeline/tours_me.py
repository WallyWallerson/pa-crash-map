"""The Maine safety stories, written to web/public/data/me/tours.json by summaries_me.py.

Same rules as Pennsylvania's (pipeline/tours.py): every number is counted here from the crash data, and each story's
main claim is checked. If new data ever stops supporting a claim, the build stops instead of publishing a wrong story.

The years: the 5 newest complete ones. On October 25, 2023, Maine raised the damage a crash without injuries needs from $1,000
to $2,000 (docs/me/DATA_NOTES.md), so every claim must also hold in 2018 to 2022, the 5 years before that.
"""

from pipeline.tours import MONTHS, SNOW_OR_ICE, _busiest_spot, _by_month, _one, _pct, _per_1000
from pipeline.tours_ct import _hour

BEFORE_RULE_CHANGE = (2018, 2022)
ME_VIEW = {"center": [-69.1, 45.2], "zoom": 6.3}
HURT = "severity <> 'No Apparent Injury (O)'"
BEACH_TOWNS = ("Bar Harbor", "Ogunquit", "Old Orchard Beach")


def moose_story(con, years: str, span: str, link: str) -> dict:
    crashes, moose, deer = _one(con, f"select count(*), sum(moose_related), sum(deer_related) from crashes where {years}")
    moose_by, deer_by = _by_month(con, f"{years} and moose_related = 1"), _by_month(con, f"{years} and deer_related = 1")
    moose_peak, deer_peak = max(moose_by, key=moose_by.get), max(deer_by, key=deer_by.get)
    evening = _one(con, f"select count(*) from crashes where {years} and moose_related = 1 and hour between 20 and 22")[0]
    county, most = _one(con, f"select county, count(*) from crashes where {years} and moose_related = 1 group by 1 order by 2 desc, 1 limit 1")
    hurt = lambda animal: _one(con, f"select avg(({HURT})::int) from crashes where {years} and {animal}_related = 1")[0]  # noqa: E731
    assert (moose_peak, deer_peak) == (6, 11), "The moose story says June has the most moose crashes and November the most deer crashes: no longer true"
    assert evening / moose > 0.3 and county == "Aroostook", "The moose story says 8 to 11 PM and Aroostook County have the most: no longer true"
    assert hurt("moose") > 3 * hurt("deer"), "The moose story says a moose crash hurts someone far more often than a deer crash: no longer true"
    return {
        "id": "moose-deer", "title": "Moose in June, deer in November",
        "summary": f"Moose crashes peak in June. Someone was hurt in {_pct(hurt('moose'), 1)} of them, and in {_pct(hurt('deer'), 1)} of deer crashes.",
        "steps": [
            {"text": f"From {span}, {moose:,} crashes in Maine were with a moose. {MONTHS[moose_peak - 1]} had {moose_by[moose_peak]:,} of them, "
                     f"the most of any month, and {_pct(evening, moose)} happened from 8 to 11 PM.",
             "search": f"{link}&flags=moose_related", **ME_VIEW},
            {"text": f"{county} County, in the north, had {most:,} of them: {_pct(most, moose)}. Someone was hurt in {_pct(hurt('moose'), 1)} of "
                     f"moose crashes (possible injuries included).",
             "search": f"{link}&flags=moose_related", "center": [-68.4, 46.7], "zoom": 7.4},
            {"text": f"Deer crashes are far more common: {deer:,}, or {_pct(deer, crashes)} of all crashes. They peak in "
                     f"{MONTHS[deer_peak - 1]} ({deer_by[deer_peak]:,}). Someone was hurt in {_pct(hurt('deer'), 1)} of them.",
             "search": f"{link}&flags=deer_related", **ME_VIEW},
        ],
    }


def snow_story(con, years: str, span: str, link: str) -> dict:
    snowy = f"{years} and {SNOW_OR_ICE}"
    crashes, snow = _one(con, f"select count(*), count(*) filter (where {SNOW_OR_ICE}) from crashes where {years}")
    by_month = _by_month(con, snowy)
    winter = sum(by_month.get(m, 0) for m in (12, 1, 2, 3))
    peak = max(by_month, key=by_month.get)
    off_road = lambda where: _one(con, f"select avg((collision_type = 'Went Off Road')::int) from crashes where {years} and {where}")[0]  # noqa: E731
    icy, dry = off_road(SNOW_OR_ICE), off_road(f"not {SNOW_OR_ICE}")
    county, share, n = _one(con, f"select county, avg({SNOW_OR_ICE}::int) as share, count(*) filter (where {SNOW_OR_ICE}) from crashes where {years} group by 1 order by share desc limit 1")
    assert winter / snow > 0.8, "The snow story says most snowy and icy crashes are December to March: no longer true"
    assert icy > 0.5 and icy > 2 * dry, "The snow story says most crashes on snow or ice are one vehicle leaving the road: no longer true"
    assert county == "Aroostook", "The snow story says Aroostook County has the biggest share: no longer true"
    return {
        "id": "snow-ice", "title": "Snow and ice",
        "summary": f"On snow or ice, {_pct(icy, 1)} of crashes were a vehicle going off the road.",
        "steps": [
            {"text": f"From {span}, {snow:,} crashes happened on a road with snow, slush, ice or frost: {_pct(snow, crashes)} of all crashes. "
                     f"December to March had {_pct(winter, snow)} of them, and {MONTHS[peak - 1]} the most ({by_month[peak]:,}). "
                     f"The map shows those with snow or slush.",
             "search": f"{link}&flags=snow_slush_road", **ME_VIEW},
            {"text": f"In {_pct(icy, 1)} of them, a vehicle went off the road. On other roads that was {_pct(dry, 1)}. The map shows "
                     f"crashes on roads with ice or frost.",
             "search": f"{link}&flags=icy_road", "center": _busiest_spot(con, f"{years} and icy_road = 1"), "zoom": 9.5},
            {"text": f"{county} County, in the north, has the biggest share: {_pct(share, 1)} of its crashes were on snow or ice ({n:,}).",
             "search": f"{link}&flags=snow_slush_road", "center": [-68.4, 46.7], "zoom": 7.4},
        ],
    }


def summer_story(con, years: str, span: str, link: str) -> dict:
    share = lambda where: _one(con, f"select count(*) filter (where month in (7, 8)), count(*) from crashes where {years} and {where}")  # noqa: E731
    everywhere, towns = share("true"), {t: share(f"municipality = '{t}'") for t in BEACH_TOWNS}
    assert all(s / n > 1.4 * everywhere[0] / everywhere[1] for s, n in towns.values()), \
        "The summer story says July and August have a much bigger share in these three towns: no longer true"
    walk = lambda months: _one(con, f"""select count(*) from crashes where {years} and pedestrian = 1 and month in {months}
        and municipality in {BEACH_TOWNS}""")[0]  # noqa: E731
    line = lambda t: f"{_pct(*towns[t])} in {t}"  # noqa: E731
    return {
        "id": "summer-coast", "title": "Summer on the coast",
        "summary": f"July and August had {_pct(*towns['Ogunquit'])} of Ogunquit's crashes, and {_pct(*everywhere)} of Maine's.",
        "steps": [
            {"text": f"From {span}, July and August had {_pct(*everywhere)} of Maine's crashes. In some towns on the coast the share was "
                     f"bigger: {line('Ogunquit')}, {line('Old Orchard Beach')} and {line('Bar Harbor')}.",
             "search": link, "center": [-70.5, 43.4], "zoom": 9.6},
            {"text": f"Bar Harbor, next to Acadia National Park, had {towns['Bar Harbor'][1]:,} crashes in those years, {towns['Bar Harbor'][0]:,} of "
                     f"them in July and August. The data doesn't say who lives there and who was visiting.",
             "search": link, "center": [-68.25, 44.37], "zoom": 10.8},
            {"text": f"In the three towns together, {walk((7, 8))} crashes with a pedestrian happened in July and August, and "
                     f"{walk((9, 10, 11, 12, 1, 2, 3, 4, 5, 6))} in the other ten months.",
             "search": f"{link}&flags=pedestrian", "center": [-70.5, 43.4], "zoom": 9.6},
        ],
    }


def rural_story(con, years: str, span: str, link: str) -> dict:
    dark = "illumination like 'Dark%'"
    crashes, deaths, rural, rural_deaths = _one(con, f"""select count(*), sum(fatal_count), count(*) filter (where urban = 0),
        sum(fatal_count) filter (where urban = 0) from crashes where {years}""")
    count = lambda where: _one(con, f"select sum(fatal_count), count(*) from crashes where {years} and urban = 0 and animal_related = 0 and {where}")  # noqa: E731
    night, day = count(dark), count("illumination = 'Daylight'")
    animals, animal_all = _one(con, f"select count(*) filter (where animal_related = 1), count(*) from crashes where {years} and urban = 0 and {dark}")
    assert rural_deaths / deaths > 0.7 and rural / crashes < 0.6, "The rural story says rural roads have far more than their share of deaths: no longer true"
    assert night[0] / night[1] > 1.3 * day[0] / day[1], "The rural story says crashes there are deadlier in the dark: no longer true"
    assert animals / animal_all > 0.45, "The rural story says about half of the crashes in the dark there are with an animal: no longer true"
    return {
        "id": "rural-dark", "title": "Dark rural roads",
        "summary": f"Rural roads had {_pct(rural, crashes)} of the crashes and {_pct(rural_deaths, deaths)} of the deaths.",
        "steps": [
            {"text": f"From {span}, {_pct(rural, crashes)} of Maine's crashes were on roads MaineDOT calls rural. {rural_deaths:,} of the {deaths:,} "
                     f"people killed died there: {_pct(rural_deaths, deaths)}.",
             "search": f"{link}&flags=rural&show=deaths", **ME_VIEW},
            {"text": f"After dark, {_pct(animals, animal_all)} of the crashes on those roads were with an animal, mostly deer, and very few of those are deadly.",
             "search": f"{link}&flags=animal_related,rural,dark", **ME_VIEW},
            {"text": f"Without the animal crashes, rural roads had {_per_1000(*night)} deaths per 1,000 crashes in the dark, and {_per_1000(*day)} in "
                     f"daylight. The map shows the crashes in the dark where someone was killed.",
             "search": f"{link}&flags=rural,dark&sev=killed", **ME_VIEW},
        ],
    }


def circles_story(con, spots: dict) -> dict:
    """The one story about other years: it describes the hot spot list, so it uses that list's years."""
    first, second, third = spots["spots"][:3]
    span, total = f"{spots['from']} to {spots['to']}", len(spots["spots"])
    assert "CONY CIR" in first["name"] and "MEMORIAL CIR" in second["name"] and first["municipality"] == second["municipality"] == "Augusta", \
        "The traffic circle story says Augusta's two circles are the first two hot spots: no longer true"
    both, serious, deaths = (first[k] + second[k] for k in ("crashes", "serious_injuries", "deaths"))
    hurt = lambda where: _one(con, f"select avg(({HURT})::int) from crashes where year between {spots['from']} and {spots['to']} and {where}")[0]  # noqa: E731
    circles, crossings = hurt("place = 'Traffic Circle/Roundabout'"), hurt("place in ('Three Leg Intersection', 'Four Leg Intersection')")
    assert circles < 0.6 * crossings, "The traffic circle story says fewer crashes there hurt someone: no longer true"
    link = f"?from={spots['from']}&to={spots['to']}"
    return {
        "id": "augusta-circles", "title": "Augusta's two traffic circles",
        "summary": "Maine's two intersections with the most crashes are both traffic circles in Augusta.",
        "steps": [
            {"text": f"Cony Circle had {first['crashes']:,} crashes from {span}, the most of any intersection in Maine. Busy intersections have more "
                     f"crashes, and the data doesn't say how many cars pass each one.",
             "search": link, "center": [first["lon"], first["lat"]], "zoom": 15.5},
            {"text": f"Memorial Circle, on the other side of the Kennebec River, is second with {second['crashes']:,}. No other intersection has more than "
                     f"{third['crashes']:,}.",
             "search": link, "center": [second["lon"], second["lat"]], "zoom": 15.5},
            {"text": f"In those {both:,} crashes, {deaths or 'nobody'} {'people were' if deaths > 1 else 'was'} killed and {serious} "
                     f"{'person was' if serious == 1 else 'people were'} seriously injured. In all of Maine, someone was hurt in {_pct(circles, 1)} of crashes at "
                     f"traffic circles and roundabouts, and in {_pct(crossings, 1)} of those where three or four roads meet (possible injuries included).",
             "search": link, "center": [-69.777, 44.314], "zoom": 14.2},
        ],
    }


def covid_story(con) -> dict:
    (c19, d19), (c20, d20) = con.sql("select count(*), sum(fatal_count) from crashes where year in (2019, 2020) group by year order by year").fetchall()
    assert c20 < c19 and d20 > d19, "The 2020 story says fewer crashes but more deaths: the data no longer shows that"
    return {
        "id": "2020", "title": "2020: fewer crashes, more deaths",
        "summary": f"Crashes fell {_pct(c19 - c20, c19)} in 2020. Deaths went from {d19:,} to {d20:,}.",
        "steps": [
            {"text": f"In 2019, Maine had {c19:,} crashes and {d19:,} people died in them. The map shows where.",
             "search": "?from=2019&to=2019&show=deaths", **ME_VIEW},
            {"text": f"In 2020 there were {c19 - c20:,} fewer crashes ({_pct(c19 - c20, c19)} fewer), but {d20:,} deaths. That's "
                     f"{_per_1000(d19, c19)} deaths per 1,000 crashes in 2019 and {_per_1000(d20, c20)} in 2020.",
             "search": "?from=2020&to=2020&show=deaths", **ME_VIEW},
            {"text": "Try Compare → Years with 2019 and 2020 to see when in the week the difference was.",
             "search": "?from=2019&to=2020&show=deaths", **ME_VIEW},
        ],
    }


def tours(con, spots: dict) -> list[dict]:
    """`con` has a `crashes` table (data/processed/me_crashes.parquet). `spots`: hotspots_me.hotspots()."""
    newest, = con.sql("select max(year) from crashes").fetchall()[0]  # still preliminary, so the stories stop the year before
    made = []
    for first, last in (BEFORE_RULE_CHANGE, (newest - 5, newest - 1)):
        where = (f"year between {first} and {last}", f"{first} to {last}", f"?from={first}&to={last}")
        made = [story(con, *where) for story in (moose_story, snow_story, summer_story, rural_story)]
    return [*made, circles_story(con, spots), covid_story(con)]
