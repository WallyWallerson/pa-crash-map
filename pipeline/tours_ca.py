"""The California safety stories, written to web/public/data/ca/tours.json by summaries_ca.py.

Same rules as Pennsylvania's (pipeline/tours.py): every number is counted here from the crash data, and each story's
main claim is checked. If new data ever stops supporting a claim, the build stops instead of publishing a wrong story.

The years: the 5 newest finished ones. Some city police departments report few crashes without injuries (docs/ca/DATA_NOTES.md), so no
story compares one city with another. There is no motorcycle story: the crash file doesn't say which vehicles were in a crash.
"""

from pipeline.tours import MONTHS, _by_month, _one, _pct, _per_1000
from pipeline.tours_ct import _hour

CA_VIEW = {"center": [-119.6, 37.3], "zoom": 5.4}
VALLEY = ("Fresno", "Kern", "Kings", "Madera", "Merced", "San Joaquin", "Stanislaus", "Tulare")  # the San Joaquin Valley's 8 counties
VALLEY_VIEW = {"center": [-119.9, 36.6], "zoom": 7}
LA_VIEW = {"center": [-118.25, 34.02], "zoom": 9.3}


def fog_story(con, years: str, span: str, link: str) -> dict:
    inside = f"county in {VALLEY}"
    fog, valley_fog, crashes, valley, deaths = _one(con, f"""select count(*) filter (where fog = 1), count(*) filter (where fog = 1 and {inside}), count(*),
        count(*) filter (where {inside}), sum(fatal_count) filter (where fog = 1 and {inside}) from crashes where {years}""")
    months = _by_month(con, f"{years} and fog = 1 and {inside}")
    winter = sum(months.get(m, 0) for m in (11, 12, 1))
    peak = max(months, key=months.get)
    hour, at_hour = _one(con, f"select hour, count(*) from crashes where {years} and fog = 1 and {inside} and hour is not null group by 1 order by 2 desc, 1 limit 1")
    assert winter / valley_fog > 0.85 and 5 <= hour <= 9 and valley_fog / fog > 2 * valley / crashes, \
        "The fog story says the valley has far more than its share, nearly all in winter and most in the morning: no longer true"
    return {
        "id": "fog", "title": "Winter fog in the Central Valley",
        "summary": f"{_pct(winter, valley_fog)} of the valley's crashes in fog happened from November to January.",
        "steps": [
            {"text": f"From {span}, police wrote down fog or low visibility in {fog:,} crashes in California. {valley_fog:,} of them ({_pct(valley_fog, fog)}) were in "
                     f"the 8 counties of the San Joaquin Valley, the southern part of the Central Valley. Those counties had {_pct(valley, crashes)} of all crashes.",
             "search": f"{link}&flags=fog", **CA_VIEW},
            {"text": f"{_pct(winter, valley_fog)} of the valley's crashes in fog happened from November to January, and {MONTHS[peak - 1]} had the most "
                     f"({months[peak]:,}). {deaths:,} people died in the valley's crashes in fog.",
             "search": f"{link}&flags=fog", **VALLEY_VIEW},
            {"text": f"The hour with the most is {_hour(hour)} to {_hour(hour + 1)}, with {at_hour:,}. The map shows crashes in fog at that hour.",
             "search": f"{link}&flags=fog&hour={hour}", **VALLEY_VIEW},
        ],
    }


def freeway_story(con, years: str, span: str, link: str) -> dict:
    where = f"{years} and county = 'Los Angeles' and highway = 1"
    by_hour = {h: (n, d) for h, n, d in con.sql(f"select hour, count(*), sum(fatal_count) from crashes where {where} and hour is not null group by 1").fetchall()}
    crashes, deaths, freeway = _one(con, f"select count(*), sum(fatal_count), count(*) filter (where freeway = 1) from crashes where {where}")
    busy, deadly = max(by_hour, key=lambda h: by_hour[h][0]), max(by_hour, key=lambda h: by_hour[h][1])
    night = [by_hour[h] for h in (0, 1, 2, 3, 4)]
    n, d = sum(x for x, _ in night), sum(y for _, y in night)
    assert 15 <= busy <= 18 and deadly in (0, 1, 2, 3) and d / deaths > 2 * n / crashes and freeway / crashes > 0.9, \
        "The freeway story says 9 in 10 were on a freeway, most crashes are in the evening rush, but deaths come after midnight: no longer true"
    return {
        "id": "la-freeways", "title": "Los Angeles freeways by the hour",
        "summary": f"Most crashes happen in the evening rush. The deadliest hour is {_hour(deadly)}.",
        "steps": [
            {"text": f"From {span}, Los Angeles County had {crashes:,} crashes that police marked as on a state highway. "
                     f"The Highway Patrol placed {_pct(freeway, crashes)} of them on a freeway. {deaths:,} people died in them.",
             "search": f"{link}&flags=highway", **LA_VIEW},
            {"text": f"The hour with the most crashes is {_hour(busy)} to {_hour(busy + 1)}: {by_hour[busy][0]:,} crashes, and {by_hour[busy][1]:,} people killed.",
             "search": f"{link}&flags=highway&hour={busy}", **LA_VIEW},
            {"text": f"From {_hour(deadly)} to {_hour(deadly + 1)} there were {by_hour[deadly][0]:,} crashes, but {by_hour[deadly][1]:,} people killed: the most of any hour. "
                     f"Midnight to 5 AM had {_pct(n, crashes)} of the crashes and {_pct(d, deaths)} of the deaths. The data doesn't say how many cars were on the road.",
             "search": f"{link}&flags=highway&hour={deadly}&show=deaths", **LA_VIEW},
        ],
    }


def lockdown_story(con) -> dict:
    (a19, d19), (a20, d20) = con.sql("""select count(*), sum(fatal_count) from crashes where year in (2019, 2020) and month = 4 group by year order by year""").fetchall()
    (c19, k19), (c20, k20) = con.sql("""select count(*), sum(fatal_count) from crashes where year in (2019, 2020) group by year order by year""").fetchall()
    assert a20 < 0.65 * a19 and c20 < c19 and k20 > k19, "The 2020 story says April's crashes fell by over a third, and the year had fewer crashes but more deaths: no longer true"
    return {
        "id": "2020", "title": "April 2020: stay at home",
        "summary": f"{_pct(a19 - a20, a19)} fewer crashes than the April before. But the year had more deaths.",
        "steps": [
            {"text": f"California's stay-at-home order started on March 19, 2020. In April 2019 there were {a19:,} crashes. In April 2020: {a20:,}, or {_pct(a19 - a20, a19)} fewer.",
             "search": "?from=2019&to=2019", **CA_VIEW},
            {"text": f"Deaths fell much less that month: from {d19:,} to {d20:,}. That's {_per_1000(d19, a19)} deaths per 1,000 crashes in April 2019, and {_per_1000(d20, a20)} in April 2020.",
             "search": "?from=2020&to=2020", **CA_VIEW},
            {"text": f"Over the whole year, crashes fell from {c19:,} to {c20:,}, and deaths rose from {k19:,} to {k20:,}. Try Compare, then Years, to see when in the week the difference was.",
             "search": "?from=2020&to=2020&show=deaths", **CA_VIEW},
        ],
    }


def drinking_story(con, years: str, span: str, link: str) -> dict:
    crashes, drunk, deaths, drunk_deaths = _one(con, f"""select count(*), count(*) filter (where alcohol_related = 1), sum(fatal_count),
        sum(fatal_count) filter (where alcohol_related = 1) from crashes where {years}""")
    share = dict(con.sql(f"select hour, avg(alcohol_related) from crashes where {years} and hour is not null group by 1").fetchall())
    top = max(share, key=share.get)
    assert top in (0, 1, 2) and share[top] > 0.25 and drunk_deaths / deaths > 2 * drunk / crashes, \
        "The drinking story says its share peaks after midnight, over a quarter, and deaths have more than double the share: no longer true"
    return {
        "id": "drunk-driving", "title": "After midnight",
        "summary": f"From {_hour(top)} to {_hour(top + 1)}, police named drunk or drugged driving as the main cause of {_pct(share[top], 1)} of crashes.",
        "steps": [
            {"text": f"From {span}, police named driving under the influence of alcohol or drugs as the main cause of {drunk:,} crashes: {_pct(drunk, crashes)} of all crashes. "
                     f"{drunk_deaths:,} people died in them, {_pct(drunk_deaths, deaths)} of all deaths. The data has one main cause per crash, so crashes where drinking was a smaller part are missed.",
             "search": f"{link}&flags=alcohol_related", **CA_VIEW},
            {"text": f"The share changes with the hour: {_pct(share[top], 1)} of the crashes from {_hour(top)} to {_hour(top + 1)}, and {_pct(share[8], 1)} of those from 8 to 9 AM.",
             "search": f"{link}&flags=alcohol_related&hour={top}", **CA_VIEW},
        ],
    }


def hit_run_story(con, years: str, span: str, link: str) -> dict:
    crashes, hits, deaths = _one(con, f"select count(*), count(*) filter (where hit_run = 1), sum(fatal_count) filter (where hit_run = 1) from crashes where {years}")
    on_foot, on_foot_hit, foot_deaths = _one(con, f"""select count(*) filter (where pedestrian = 1), count(*) filter (where pedestrian = 1 and hit_run = 1),
        sum(fatal_count) filter (where pedestrian = 1 and hit_run = 1) from crashes where {years}""")
    night = lambda flag: _one(con, f"select avg((hour >= 20 or hour < 5)::int) from crashes where {years} and hit_run = {flag} and hour is not null")[0]  # noqa: E731
    left, stayed = night(1), night(0)
    assert 0.2 < hits / crashes < 0.3 and left > 1.3 * stayed and foot_deaths > deaths / 2, \
        "The hit-and-run story says about 1 in 4 crashes, more at night, and over half of the deaths with someone on foot: no longer true"
    return {
        "id": "hit-and-run", "title": "Hit and run",
        "summary": f"{_pct(hits, crashes)} of the crashes were a hit and run.",
        "steps": [
            {"text": f"From {span}, police marked {hits:,} crashes as a hit and run: {_pct(hits, crashes)} of all crashes. {deaths:,} people died in them.",
             "search": f"{link}&flags=hit_run", **CA_VIEW},
            {"text": f"They happen later in the day: {_pct(left, 1)} were between 8 PM and 5 AM. For all other crashes, it was {_pct(stayed, 1)}.",
             "search": f"{link}&flags=hit_run", **CA_VIEW},
            {"text": f"Of the {on_foot:,} crashes with someone on foot, {on_foot_hit:,} were a hit and run ({_pct(on_foot_hit, on_foot)}). {foot_deaths:,} people died in those: "
                     f"{_pct(foot_deaths, deaths)} of all hit-and-run deaths.",
             "search": f"{link}&flags=pedestrian,hit_run&show=deaths", **CA_VIEW},
        ],
    }


def tours(con, first: int, last: int) -> list[dict]:
    """`con` has a `crashes` table (data/processed/ca_crashes.parquet). first..last: the 5 newest finished years."""
    where = (f"year between {first} and {last}", f"{first} to {last}", f"?from={first}&to={last}")
    return [fog_story(con, *where), freeway_story(con, *where), drinking_story(con, *where), hit_run_story(con, *where), lockdown_story(con)]
