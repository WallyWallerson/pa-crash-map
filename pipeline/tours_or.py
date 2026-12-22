"""The Oregon safety stories, written to web/public/data/or/tours.json by summaries_or.py.

Same rules as Pennsylvania's (pipeline/tours.py): every number is counted here from the crash data, and each story's
main claim is checked. If new data ever stops supporting a claim, the build stops instead of publishing a wrong story.

The years: the 5 newest complete ones. No story compares years across 2011, 2016 or 2018, when Oregon changed what it counts, and none
compares serious injuries between years (docs/or/DATA_NOTES.md).
"""

from pipeline.tours import MONTHS, _busiest_spot, _by_month, _one, _pct, _per_1000
from pipeline.tours_ct import _hour

OR_VIEW = {"center": [-120.6, 44.1], "zoom": 6}
VALLEY = ("Benton", "Clackamas", "Lane", "Linn", "Marion", "Multnomah", "Polk", "Washington", "Yamhill")
I84 = "highway in ('COLUMBIA RIVER', 'OLD OREGON TRAIL')"  # ODOT's names for the two halves of Interstate 84


def deer_story(con, years: str, span: str, link: str) -> dict:
    deer = f"{years} and deer_related = 1"
    months = _by_month(con, deer)
    total, peak = sum(months.values()), max(months, key=months.get)
    hour, at_hour = _one(con, f"select hour, count(*) from crashes where {deer} and month in (10, 11) and hour is not null group by 1 order by 2 desc, 1 limit 1")
    county, most = _one(con, f"select county, count(*) from crashes where {deer} group by 1 order by 2 desc, 1 limit 1")
    top_share, n, of = _one(con, f"select county, sum(deer_related), count(*) from crashes where {years} group by 1 order by avg(deer_related) desc limit 1")
    fall = months[10] + months[11]
    assert peak in (10, 11) and fall / total > 1.5 * 2 / 12, "The deer story says October and November have the most deer and elk crashes: no longer true"
    assert n / of > 0.2, "The deer story names the county with the biggest share, over a fifth: no longer true"
    return {
        "id": "deer", "title": "Deer and elk",
        "summary": f"{_pct(fall, total)} of the crashes with a deer or an elk happened in October and November.",
        "steps": [
            {"text": f"From {span}, ODOT's data has {total:,} crashes with a deer or an elk. {MONTHS[peak - 1]} had {months[peak]:,} of them, the most "
                     f"of any month. ODOT says crashes with animals are under-reported, so the real number is higher.",
             "search": f"{link}&flags=deer_related", **OR_VIEW},
            {"text": f"In October and November, the hour from {_hour(hour)} to {_hour(hour + 1)} had the most: {at_hour:,}. The map shows deer and elk "
                     f"crashes in that hour, in every month.",
             "search": f"{link}&flags=deer_related&hour={hour}", **OR_VIEW},
            {"text": f"{county} County had the most: {most:,}. The biggest share was in {top_share} County, where {n:,} of {of:,} crashes "
                     f"({_pct(n, of)}) involved a deer or an elk.",
             "search": f"{link}&flags=deer_related", "center": _busiest_spot(con, f"{deer} and county = '{county}'"), "zoom": 9.5},
        ],
    }


def rain_story(con, years: str, span: str, link: str) -> dict:
    valley = f"{years} and county in {VALLEY}"
    share = lambda where: _one(con, f"select count(*), sum(wet_road) from crashes where {where}")  # noqa: E731
    (n, wet), (rest, rest_wet) = share(valley), share(f"{years} and county not in {VALLEY}")
    winter, winter_wet = share(f"{valley} and month in (11, 12, 1)")
    july, july_wet = share(f"{valley} and month = 7")
    assert winter_wet / winter > 0.4 and july_wet / july < 0.05 and wet / n > 1.3 * rest_wet / rest, \
        "The rain story says the valley's winter crashes are often on wet roads, July's almost never: no longer true"
    view = {"center": [-122.9, 44.85], "zoom": 7.6}
    return {
        "id": "rain", "title": "Rain in the Willamette Valley",
        "summary": f"From November to January, {_pct(winter_wet, winter)} of the valley's crashes were on a wet road. In July, {_pct(july_wet, july)}.",
        "steps": [
            {"text": f"This story counts the nine counties in and around the valley: {', '.join(VALLEY[:-1])} and {VALLEY[-1]}. From {span} they had {n:,} "
                     f"crashes, {wet:,} of them ({_pct(wet, n)}) on a wet road. In the rest of Oregon it was {_pct(rest_wet, rest)}.",
             "search": f"{link}&flags=wet_road", **view},
            {"text": f"From November to January, {winter_wet:,} of {winter:,} crashes there were on a wet road ({_pct(winter_wet, winter)}).",
             "search": f"{link}&flags=wet_road", "center": _busiest_spot(con, f"{valley} and wet_road = 1"), "zoom": 10.5},
            {"text": f"In July it was {july_wet:,} of {july:,} ({_pct(july_wet, july)}). The data doesn't say how often the roads were wet, so these "
                     f"numbers don't show how much rain adds to the risk.",
             "search": f"{link}&flags=wet_road", **view},
        ],
    }


def ice_story(con, years: str, span: str, link: str) -> dict:
    road = {c: (n, ice) for c, n, ice in con.sql(f"select county, count(*), sum(icy_road) from crashes where {years} and {I84} group by 1").fetchall()}
    part = lambda c: road[c][1] / road[c][0]  # noqa: E731
    pct = lambda c: _pct(road[c][1], road[c][0])  # noqa: E731
    total, ice = (sum(v[i] for v in road.values()) for i in (0, 1))
    crashes, icy = _one(con, f"select count(*), sum(icy_road) from crashes where {years}")
    winter, = _one(con, f"select count(*) from crashes where {years} and {I84} and icy_road = 1 and month in (12, 1, 2)")
    assert part("Multnomah") < part("Hood River") < part("Wasco") < part("Baker") and ice / total > 1.5 * icy / crashes and winter / ice > 0.6, \
        "The ice story says the icy share of Interstate 84's crashes grows from Portland to Baker County: no longer true"
    flags = f"{link}&flags=interstate,icy_road"
    return {
        "id": "ice", "title": "Ice on Interstate 84",
        "summary": f"In the Columbia Gorge, up to {pct('Wasco')} of I-84's crashes were on ice. Farther east, in Baker County, {pct('Baker')}.",
        "steps": [
            {"text": f"Interstate 84 runs from Portland through the Columbia Gorge to Idaho. From {span}, {ice:,} of its {total:,} crashes happened on ice "
                     f"({_pct(ice, total)}). For all roads in Oregon it was {_pct(icy, crashes)}. The map shows crashes on ice, on every interstate.",
             "search": flags, "center": [-119.9, 45.3], "zoom": 6.7},
            {"text": f"In the Gorge, the share grows to the east: {pct('Multnomah')} in Multnomah County (with Portland), {pct('Hood River')} in Hood River "
                     f"County and {pct('Wasco')} in Wasco County.",
             "search": flags, "center": [-121.6, 45.66], "zoom": 9},
            {"text": f"In Baker County, in the mountains of the east, {road['Baker'][1]:,} of {road['Baker'][0]:,} crashes on I-84 were on ice ({pct('Baker')}). "
                     f"On the whole highway, {_pct(winter, ice)} of the crashes on ice came from December to February.",
             "search": flags, "center": _busiest_spot(con, f"{years} and {I84} and icy_road = 1 and county = 'Baker'"), "zoom": 9.3},
        ],
    }


def coast_story(con, years: str, span: str, link: str) -> dict:
    coast = f"{years} and highway = 'OREGON COAST'"
    months, all_months = _by_month(con, coast), _by_month(con, years)
    total, crashes = sum(months.values()), sum(all_months.values())
    top, all_top = max(months, key=months.get), max(all_months, key=all_months.get)
    summer, all_summer = months[7] + months[8], all_months[7] + all_months[8]
    town, n = _one(con, f"select municipality, count(*) from crashes where {coast} and municipality is not null group by 1 order by 2 desc, 1 limit 1")
    assert top == 7 and all_top not in (6, 7, 8) and summer / total > 1.15 * all_summer / crashes, \
        "The coast story says July is the coast highway's top month, and summer isn't Oregon's: no longer true"
    return {
        "id": "coast", "title": "Summer on the coast highway",
        "summary": f"On US 101, {MONTHS[top - 1]} had the most crashes. In all of Oregon, {MONTHS[all_top - 1]} did.",
        "steps": [
            {"text": f"US 101, the Oregon Coast Highway, had {total:,} crashes from {span}. {MONTHS[top - 1]} had {months[top]:,}, more than any other month.",
             "search": link, "center": [-124.0, 44.4], "zoom": 6.7},
            {"text": f"July and August together had {_pct(summer, total)} of the highway's crashes. In all of Oregon those two months had "
                     f"{_pct(all_summer, crashes)}, and {MONTHS[all_top - 1]} had the most. The data doesn't say how many cars were on the road.",
             "search": link, "center": [-124.05, 44.8], "zoom": 8.6},
            {"text": f"{town} had more of them than any other city: {n:,}. Zoom in and click a dot to read about it.",
             "search": link, "center": _busiest_spot(con, f"{coast} and municipality = '{town}'"), "zoom": 12},
        ],
    }


def portland_story(con, years: str, span: str, link: str) -> dict:
    city = f"{years} and municipality = 'Portland'"
    hours = {h: (n, d) for h, n, d in con.sql(f"select hour, count(*), sum(fatal_count) from crashes where {city} and hour is not null group by 1").fetchall()}
    total, deaths = _one(con, f"select count(*), sum(fatal_count) from crashes where {city}")
    top = max(hours, key=lambda h: hours[h][0])
    night, night_dead = (sum(hours[h][i] for h in range(5)) for i in (0, 1))
    rush, rush_dead = (sum(hours[h][i] for h in (15, 16, 17)) for i in (0, 1))
    assert top in (15, 16, 17) and night_dead / night > 4 * rush_dead / rush, \
        "The Portland story says most crashes come in the afternoon, but the deadliest ones after midnight: no longer true"
    view = {"center": [-122.65, 45.53], "zoom": 10.6}
    return {
        "id": "portland", "title": "Portland by the hour",
        "summary": f"From midnight to 5 AM, Portland had fewer crashes, but {_per_1000(night_dead, night)} deaths per 1,000 of them.",
        "steps": [
            {"text": f"Portland had {total:,} crashes from {span}, and {deaths:,} people died in them. The hour from {_hour(top)} to {_hour(top + 1)} had the "
                     f"most crashes: {hours[top][0]:,}. The map shows that hour.",
             "search": f"{link}&hour={top}", **view},
            {"text": f"From 3 PM to 6 PM there were {rush:,} crashes and {rush_dead:,} deaths: {_per_1000(rush_dead, rush)} deaths per 1,000 crashes.",
             "search": f"{link}&hour=16", **view},
            {"text": f"From midnight to 5 AM there were {night:,} crashes and {night_dead:,} deaths: {_per_1000(night_dead, night)} per 1,000. The map shows "
                     f"where people died in the hour from 2 AM to 3 AM.",
             "search": f"{link}&hour=2&show=deaths", **view},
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
            {"text": f"In 2019, Oregon had {c19:,} crashes and {d19:,} people died in them. The map shows where.",
             "search": "?from=2019&to=2019&show=deaths", **OR_VIEW},
            {"text": f"In 2020 there were {c19 - c20:,} fewer crashes ({_pct(c19 - c20, c19)} fewer), but {d20:,} deaths. That's "
                     f"{_per_1000(d19, c19)} deaths per 1,000 crashes in 2019 and {_per_1000(d20, c20)} in 2020.",
             "search": "?from=2020&to=2020&show=deaths", **OR_VIEW},
            {"text": "Try Compare → Years with 2019 and 2020 to see when in the week the difference was.",
             "search": "?from=2019&to=2020&show=deaths", **OR_VIEW},
        ],
    }


def tours(con, newest: int) -> list[dict]:
    """`con` has a `crashes` table (data/processed/or_crashes.parquet). `newest`: the newest complete year."""
    first = newest - 4
    where = (f"year between {first} and {newest}", f"{first} to {newest}", f"?from={first}&to={newest}")
    return [deer_story(con, *where), rain_story(con, *where), ice_story(con, *where), coast_story(con, *where), portland_story(con, *where),
            covid_story(con)]
