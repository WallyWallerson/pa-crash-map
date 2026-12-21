"""The Virginia safety stories, written to web/public/data/va/tours.json by summaries_va.py.

Same rules as Pennsylvania's (pipeline/tours.py): every number is counted here from the crash data, and each story's
main claim is checked. If new data ever stops supporting a claim, the build stops instead of publishing a wrong story.

The years: 2020 to 2024. From July 1, 2025, Virginia only reports a crash without injuries when the damage is $3,000 or more
(before: $1,500), so that year has fewer of them and shares can't be compared (docs/va/DATA_NOTES.md).
"""

from collections import Counter

from pipeline.tours import MONTHS, _busiest_spot, _by_month, _one, _pct, _per_1000
from pipeline.tours_ct import _hour

FIRST, LAST = 2020, 2024  # shortcut: fixed until there are 5 complete years under the new rule (2026-2030)
VA_VIEW = {"center": [-79.4, 38.0], "zoom": 6.7}


def deer_story(con, years: str, span: str, link: str) -> dict:
    deer = f"{years} and deer_related = 1"
    crashes, total = _one(con, f"select count(*), count(*) filter (where deer_related = 1) from crashes where {years}")
    months = _by_month(con, deer)
    peak = max(months, key=months.get)
    fall = sum(months.get(m, 0) for m in (10, 11, 12))
    hour, at_hour = _one(con, f"select hour, count(*) from crashes where {deer} and month = {peak} and hour is not null group by 1 order by 2 desc, 1 limit 1")
    county, most = _one(con, f"select county, count(*) from crashes where {deer} group by 1 order by 2 desc, 1 limit 1")
    assert peak == 11 and fall / total > 0.5, "The deer story says November has the most deer crashes, and the fall more than half: no longer true"
    return {
        "id": "deer", "title": "Deer season",
        "summary": f"{_pct(fall, total)} of the crashes with a deer happened from October to December.",
        "steps": [
            {"text": f"From {span}, VDOT's data has {total:,} crashes where a deer was hit: {_pct(total, crashes)} of all crashes. "
                     f"{MONTHS[peak - 1]} had {months[peak]:,} of them, the most of any month. October to December together had "
                     f"{_pct(fall, total)}.",
             "search": f"{link}&flags=deer_related", **VA_VIEW},
            {"text": f"In {MONTHS[peak - 1]}, the hour from {_hour(hour)} to {_hour(hour + 1)} had the most: {at_hour:,}. The map shows "
                     f"deer crashes in that hour, in every month.",
             "search": f"{link}&flags=deer_related&hour={hour}", **VA_VIEW},
            {"text": f"{county} had the most of any county: {most:,}. Zoom in and click a dot to read about it.",
             "search": f"{link}&flags=deer_related", "center": _busiest_spot(con, f"{deer} and county = '{county}'"), "zoom": 10.5},
        ],
    }


def drowsy_story(con, years: str, span: str, link: str) -> dict:
    crashes, total, deaths = _one(con, f"""select count(*), count(*) filter (where drowsy = 1), sum(fatal_count) filter (where drowsy = 1)
        from crashes where {years}""")
    hours = {h: (n, all_) for h, n, all_ in con.sql(f"""select hour, count(*) filter (where drowsy = 1), count(*) from crashes
        where {years} and hour is not null group by 1""").fetchall()}
    top = max(hours, key=lambda h: hours[h][0] / hours[h][1])
    off_road, other_off_road = (_one(con, f"""select count(*) filter (where collision_type = 'Fixed Object - Off Road') / count(*)
        from crashes where {years} and drowsy = {d}""")[0] for d in (1, 0))
    share = lambda h: 100 * hours[h][0] / hours[h][1]  # noqa: E731
    assert top in (2, 3, 4) and share(top) > 3 * 100 * total / crashes, \
        "The drowsy story says its share is highest in the early morning: the data no longer shows that"
    assert off_road > 0.5 > 2 * other_off_road, "The drowsy story says most of its crashes hit something off the road: no longer true"
    return {
        "id": "drowsy", "title": "Asleep at the wheel",
        "summary": f"From {_hour(top)} to {_hour(top + 1)}, {share(top):.0f}% of crashes involved a drowsy driver.",
        "steps": [
            {"text": f"From {span}, {total:,} crashes involved a driver (or bicyclist) recorded as tired or asleep: "
                     f"{100 * total / crashes:.1f}% of all crashes. {deaths:,} people died in them. A police officer can't always tell, "
                     f"so the real number can be higher.",
             "search": f"{link}&flags=drowsy", **VA_VIEW},
            {"text": f"The share changes with the hour: {share(top):.0f}% of the crashes from {_hour(top)} to {_hour(top + 1)}, and "
                     f"{share(12):.1f}% of those from noon to 1 PM. The map shows drowsy-driving crashes from {_hour(top)} to {_hour(top + 1)}.",
             "search": f"{link}&flags=drowsy&hour={top}", **VA_VIEW},
            {"text": f"In {100 * off_road:.0f}% of them, the main collision was with a fixed object off the road, like a tree or a pole. In other crashes "
                     f"it was {100 * other_off_road:.0f}%.",
             "search": f"{link}&flags=drowsy", "center": _busiest_spot(con, f"{years} and drowsy = 1"), "zoom": 11},
        ],
    }


def interstate_story(con, years: str, span: str, link: str) -> dict:
    road = lambda n: _one(con, f"""select count(*), count(*) filter (where hvy_truck_related = 1), sum(fatal_count) from crashes
        where {years} and interstate = 1 and route like '%IS000{n}%'""")  # noqa: E731
    (n95, truck95, dead95), (n81, truck81, dead81) = road(95), road(81)
    crashes, trucks = _one(con, f"select count(*), count(*) filter (where hvy_truck_related = 1) from crashes where {years}")
    assert n95 > n81 and truck81 / n81 > 1.5 * truck95 / n95 > 1.5 * trucks / crashes, \
        "The interstate story says I-95 has more crashes, and I-81 a bigger share with heavy vehicles: no longer true"
    return {
        "id": "interstates", "title": "I-95 and I-81",
        "summary": f"I-95 had twice as many crashes. On I-81, {_pct(truck81, n81)} involved a truck or bus." if 1.8 < n95 / n81 < 2.2
                   else f"On I-81, {_pct(truck81, n81)} of crashes involved a truck or bus.",
        "steps": [
            {"text": f"From {span}, VDOT placed {n95:,} crashes on Interstate 95, ramps included. {dead95:,} people died in them. "
                     f"The map shows crashes on every interstate.",
             "search": f"{link}&flags=interstate", "center": [-77.4, 38.2], "zoom": 8},
            {"text": f"Interstate 81, in the west, had {n81:,} crashes, with {dead81:,} people killed. The data doesn't say how many cars "
                     f"use each road, so these numbers don't show which one is safer.",
             "search": f"{link}&flags=interstate", "center": [-79.6, 37.8], "zoom": 7.4},
            {"text": f"A heavy vehicle (a large truck or a bus, as VDOT counts them) was in {_pct(truck81, n81)} of the crashes on I-81, "
                     f"{_pct(truck95, n95)} of those on I-95, and {_pct(trucks, crashes)} of all crashes in Virginia.",
             "search": f"{link}&flags=hvy_truck_related,interstate", "center": [-79.6, 37.8], "zoom": 7.4},
        ],
    }


def curves_story(con, years: str, span: str, link: str) -> dict:
    crashes, curve, deaths, curve_deaths = _one(con, f"""select count(*), count(*) filter (where curved_road = 1), sum(fatal_count),
        sum(fatal_count) filter (where curved_road = 1) from crashes where {years}""")
    county, n, share = _one(con, f"""select county, count(*) filter (where curved_road = 1), avg(curved_road) as share from crashes
        where {years} and county is not null group by 1 order by share desc limit 1""")
    assert county == "Buchanan County" and share > 0.5, "The curves story says Buchanan County has the biggest share, over half: no longer true"
    assert curve_deaths / deaths > 1.5 * curve / crashes, "The curves story says curves have far more than their share of deaths: no longer true"
    return {
        "id": "curves", "title": "Mountain curves",
        "summary": f"{_pct(curve, crashes)} of crashes happened on a curve, but {_pct(curve_deaths, deaths)} of deaths did.",
        "steps": [
            {"text": f"From {span}, {curve:,} crashes happened on a curve: {_pct(curve, crashes)} of all crashes. {curve_deaths:,} of the "
                     f"{deaths:,} people killed died in them ({_pct(curve_deaths, deaths)}).",
             "search": f"{link}&flags=curved_road&show=deaths", **VA_VIEW},
            {"text": f"That's {_per_1000(curve_deaths, curve)} deaths per 1,000 crashes on a curve, and "
                     f"{_per_1000(deaths - curve_deaths, crashes - curve)} per 1,000 everywhere else.",
             "search": f"{link}&flags=curved_road&sev=killed", **VA_VIEW},
            {"text": f"{county}, in the mountains of the far southwest, has the biggest share: {_pct(100 * share, 100)} of its crashes "
                     f"happened on a curve ({n:,}).",
             "search": f"{link}&flags=curved_road", "center": [-82.03, 37.27], "zoom": 9.8},
        ],
    }


def hampton_roads_story(con, spots: dict) -> dict:
    """The one story about other years: it describes the hot spot list, so it uses that list's years."""
    counts = Counter(s["county"] for s in spots["spots"])
    (first, a), (second, b) = counts.most_common(2)
    top, total = spots["spots"][0], len(spots["spots"])
    span = f"{spots['from']} to {spots['to']}"
    assert {first, second} == {"Hampton City", "Newport News City"} and a + b > total / 4 and top["county"] == "Hampton City", \
        "The Hampton Roads story says Hampton and Newport News have the most hot spots, and Hampton the first: no longer true"
    names = {"Hampton City": "Hampton", "Newport News City": "Newport News"}
    link = f"?from={spots['from']}&to={spots['to']}&flags=intersection"
    title = lambda name: " ".join(w.capitalize() for w in name.split())  # noqa: E731
    return {
        "id": "hampton-roads", "title": "Hampton Roads: two cities, many hot spots",
        "summary": f"{a + b} of the {total} intersections with the most crashes are in Hampton and Newport News.",
        "steps": [
            {"text": f"Of the {total} intersections in Virginia with the most crashes from {span}, {a} are in {names[first]} and {b} in "
                     f"{names[second]}, two cities next to each other. No other city or county has more than "
                     f"{counts.most_common(3)[2][1]}.",
             "search": link, "center": [-76.43, 37.06], "zoom": 10.8},
            {"text": f"The first on the list is {title(top['name'])} in {names[top['county']]}, with {top['crashes']:,} crashes and "
                     f"{top['serious_injuries']:,} people seriously injured. Busy intersections have more crashes, and the data "
                     f"doesn't say how many cars pass each one.",
             "search": link, "center": [top["lon"], top["lat"]], "zoom": 15},
        ],
    }


def covid_story(con) -> dict:
    (c19, d19), (c20, d20) = con.sql("""select count(*), sum(fatal_count) from crashes where year in (2019, 2020)
                                        group by year order by year""").fetchall()
    assert c20 < c19 and d20 > d19, "The 2020 story says fewer crashes but more deaths: the data no longer shows that"
    return {
        "id": "2020", "title": "2020: fewer crashes, more deaths",
        "summary": f"Crashes fell {_pct(c19 - c20, c19)} in 2020. Deaths went up.",
        "steps": [
            {"text": f"In 2019, Virginia had {c19:,} crashes and {d19:,} people died in them. The map shows where.",
             "search": "?from=2019&to=2019&show=deaths", **VA_VIEW},
            {"text": f"In 2020 there were {c19 - c20:,} fewer crashes ({_pct(c19 - c20, c19)} fewer), but {d20:,} deaths. That's "
                     f"{_per_1000(d19, c19)} deaths per 1,000 crashes in 2019 and {_per_1000(d20, c20)} in 2020.",
             "search": "?from=2020&to=2020&show=deaths", **VA_VIEW},
            {"text": "Try Compare → Years with 2019 and 2020 to see when in the week the difference was.",
             "search": "?from=2019&to=2020&show=deaths", **VA_VIEW},
        ],
    }


def tours(con, spots: dict) -> list[dict]:
    """`con` has a `crashes` table (data/processed/va_crashes.parquet). `spots`: hotspots_va.hotspots()."""
    where = (f"year between {FIRST} and {LAST}", f"{FIRST} to {LAST}", f"?from={FIRST}&to={LAST}")
    return [deer_story(con, *where), interstate_story(con, *where), drowsy_story(con, *where), curves_story(con, *where),
            hampton_roads_story(con, spots), covid_story(con)]
