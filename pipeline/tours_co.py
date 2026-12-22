"""The Colorado safety stories, written to web/public/data/co/tours.json by summaries_co.py.

Same rules as Pennsylvania's (pipeline/tours.py): every number is counted here from the crash data, and each story's
main claim is checked. If new data ever stops supporting a claim, the build stops instead of publishing a wrong story.

The years: the 5 newest complete ones, and none before 2021, when CDOT's files changed layout and words (docs/co/DATA_NOTES.md). Only the
2020 story is older, and it compares two years of the same layout. There is no hail story: in early 2021 "Sleet or Hail" also
holds ordinary snow, and most crashes in the older files have one word for snow, sleet and hail together.
"""

from pipeline.build_co import NEW_FORM
from pipeline.tours import MONTHS, SNOW_OR_ICE, _busiest_spot, _by_month, _one, _pct, _per_1000
from pipeline.tours_ct import _hour

CO_VIEW = {"center": [-105.55, 39.0], "zoom": 6.2}
WEEKDAYS = ["Sunday", "Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday"]
MOUNTAINS = "road like 'I-70%' and county in ('Clear Creek', 'Summit', 'Eagle')"
WINTER = "month in (12, 1, 2, 3)"


def i70_story(con, years: str, span: str, link: str) -> dict:
    here = f"{years} and {MOUNTAINS}"
    total, winter, snowy, snowy_rest = _one(con, f"""select count(*), count(*) filter (where {WINTER}), avg({SNOW_OR_ICE}::int) filter (where {WINTER}),
        avg({SNOW_OR_ICE}::int) filter (where not ({WINTER})) from crashes where {here}""")
    days = dict(con.sql(f"select day_of_week, count(*) from crashes where {here} and {WINTER} group by 1").fetchall())
    first, second = sorted(days, key=days.get, reverse=True)[:2]
    weekend = days[6] + days[7] + days[1]
    statewide = _one(con, f"select avg({SNOW_OR_ICE}::int) from crashes where {years} and {WINTER}")[0]
    assert snowy > 0.45 and snowy > 2 * snowy_rest and snowy > 2 * statewide, "The I-70 story says about half its winter crashes are on snow or ice: no longer true"
    assert {first, second} == {6, 7} and weekend / winter > 3 / 7, "The I-70 story says Fridays and Saturdays have the most winter crashes: no longer true"
    return {
        "id": "i70-winter", "title": "I-70 in the mountains",
        "summary": f"In winter, {_pct(snowy, 1)} of the crashes on I-70 in three mountain counties were on snow or ice.",
        "steps": [
            {"text": f"From {span}, I-70 had {total:,} crashes in Clear Creek, Summit and Eagle counties, ramps included. {winter:,} of them happened from "
                     f"December to March. The map shows all crashes on interstates.",
             "search": f"{link}&flags=interstate", "center": [-106.1, 39.65], "zoom": 8.6},
            {"text": f"{_pct(snowy, 1)} of those winter crashes were on a road with snow, slush or ice. On all of Colorado's roads that was "
                     f"{_pct(statewide, 1)} in the same months. The map shows those with snow or slush.",
             "search": f"{link}&flags=interstate,snow_slush_road", "center": [-106.1, 39.65], "zoom": 8.6},
            {"text": f"{WEEKDAYS[first - 1]} had the most winter crashes there ({days[first]:,}), then {WEEKDAYS[second - 1]} ({days[second]:,}). Friday to Sunday had "
                     f"{_pct(weekend, winter)}, a little more than three days' share of a week ({_pct(3, 7)}). The data doesn't say how much traffic there was.",
             "search": f"{link}&flags=interstate", "center": [-106.1, 39.65], "zoom": 8.6},
        ],
    }


def elk_deer_story(con, years: str, span: str, link: str) -> dict:
    crashes, deer, elk, moose = _one(con, f"select count(*), sum(deer_related), sum(elk_related), sum(moose_related) from crashes where {years}")
    deer_by, elk_by = _by_month(con, f"{years} and deer_related = 1"), _by_month(con, f"{years} and elk_related = 1")
    deer_peak, elk_peak = max(deer_by, key=deer_by.get), max(elk_by, key=elk_by.get)
    late = lambda animal: _one(con, f"""select count(*) filter (where hour >= 20 or hour < 5), count(hour) from crashes
        where {years} and {animal}_related = 1""")  # noqa: E731
    elk_late, deer_late = late("elk"), late("deer")
    top = lambda animal: _one(con, f"select county, count(*) from crashes where {years} and {animal}_related = 1 group by 1 order by 2 desc, 1 limit 1")  # noqa: E731
    (elk_county, elk_most), (deer_county, deer_most) = top("elk"), top("deer")
    assert (deer_peak, elk_peak) == (11, 10), "The elk story says deer crashes peak in November and elk crashes in October: no longer true"
    assert elk_late[0] / elk_late[1] > 0.55 > 0.5 > deer_late[0] / deer_late[1], "The elk story says most elk crashes are from 8 PM to 5 AM: no longer true"
    assert (elk_county, deer_county) == ("Park", "La Plata"), "The elk story names Park and La Plata counties: no longer true"
    return {
        "id": "elk-deer", "title": "Elk and deer",
        "summary": f"Deer crashes peak in {MONTHS[deer_peak - 1]}, elk crashes in {MONTHS[elk_peak - 1]}.",
        "steps": [
            {"text": f"From {span}, {deer:,} crashes in Colorado were with a deer: {_pct(deer, crashes)} of all crashes. {MONTHS[deer_peak - 1]} had "
                     f"{deer_by[deer_peak]:,} of them, the most of any month. {deer_county} County, in the southwest, had the most of any county ({deer_most:,}).",
             "search": f"{link}&flags=deer_related", "center": [-107.8, 37.4], "zoom": 7.8},
            {"text": f"{elk:,} crashes were with an elk, and {moose:,} with a moose. Elk crashes peak in {MONTHS[elk_peak - 1]} ({elk_by[elk_peak]:,}). "
                     f"{elk_county} County, southwest of Denver, had the most ({elk_most:,}).",
             "search": f"{link}&flags=elk_related", "center": [-105.65, 39.2], "zoom": 8},
            {"text": f"Of the elk crashes with a known time, {_pct(*elk_late)} happened from 8 PM to 5 AM. For deer it was {_pct(*deer_late)}.",
             "search": f"{link}&flags=elk_related", **CO_VIEW},
        ],
    }


def snow_story(con, years: str, span: str, link: str) -> dict:
    crashes, snow = _one(con, f"select count(*), count(*) filter (where {SNOW_OR_ICE}) from crashes where {years}")
    by_month = _by_month(con, f"{years} and {SNOW_OR_ICE}")
    peak = max(by_month, key=by_month.get)
    month_all = _by_month(con, years)[peak]
    rolled = lambda where: _one(con, f"select avg(overturned) from crashes where {years} and {where}")[0]  # noqa: E731
    icy, dry = rolled(SNOW_OR_ICE), rolled(f"not {SNOW_OR_ICE}")
    # counties with only a few crashes would win by chance
    county, share, n = _one(con, f"""select county, avg({SNOW_OR_ICE}::int) as share, count(*) filter (where {SNOW_OR_ICE}) from crashes
        where {years} group by 1 having count(*) >= 1000 order by share desc limit 1""")
    assert peak == 1 and by_month[peak] / month_all > 0.25, "The snow story says over a quarter of January's crashes are on snow or ice: no longer true"
    assert icy > 1.5 * dry, "The snow story says vehicles overturn more often on snow and ice: no longer true"
    assert county == "Grand", "The snow story says Grand County has the biggest share: no longer true"
    return {
        "id": "snow-ice", "title": "Snow and ice",
        "summary": f"{_pct(by_month[peak], month_all)} of January's crashes were on a road with snow, slush or ice.",
        "steps": [
            {"text": f"From {span}, {snow:,} crashes happened on a road with snow, slush or ice: {_pct(snow, crashes)} of all crashes. {MONTHS[peak - 1]} had the most "
                     f"({by_month[peak]:,}), {_pct(by_month[peak], month_all)} of that month's crashes. The map shows those with snow or slush.",
             "search": f"{link}&flags=snow_slush_road", **CO_VIEW},
            {"text": f"A vehicle overturned in {_pct(icy, 1)} of them. On other roads that was {_pct(dry, 1)}. The map shows crashes on icy roads.",
             "search": f"{link}&flags=icy_road", "center": _busiest_spot(con, f"{years} and icy_road = 1"), "zoom": 9.5},
            {"text": f"{county} County has the biggest share of the counties with at least 1,000 crashes in those years: {_pct(share, 1)} of its crashes were on snow, slush or ice ({n:,}).",
             "search": f"{link}&flags=snow_slush_road", "center": [-106.1, 40.05], "zoom": 8.4},
        ],
    }


def denver_story(con, years: str, span: str, link: str) -> dict:
    hours = {h: (n, a) for h, n, a in con.sql(f"""select hour, count(*), sum(alcohol_related) from crashes where {years} and county = 'Denver'
        and hour is not null group by 1""").fetchall()}
    total = _one(con, f"select count(*) from crashes where {years} and county = 'Denver'")[0]
    peak, quiet = max(hours, key=lambda h: hours[h][0]), min(hours, key=lambda h: hours[h][0])
    share = lambda hs: (sum(hours[h][1] for h in hs), sum(hours[h][0] for h in hs))  # noqa: E731
    night, day = share((23, 0, 1, 2)), share(range(6, 16))
    assert 14 <= peak <= 17 and quiet == 4, "The Denver story says the most crashes are in the afternoon and the fewest at 4 AM: no longer true"
    assert night[0] / night[1] > 8 * day[0] / day[1], "The Denver story says alcohol is far more common late at night: no longer true"
    return {
        "id": "denver-hours", "title": "Denver by the hour",
        "summary": f"Police suspected alcohol in {_pct(*night)} of Denver's crashes from 11 PM to 3 AM, and in {_pct(*day)} from 6 AM to 4 PM.",
        "steps": [
            {"text": f"From {span}, Denver had {total:,} crashes. The hour from {_hour(peak)} had the most ({hours[peak][0]:,}), and the hour from {_hour(quiet)} "
                     f"the fewest ({hours[quiet][0]:,}). To see a day go by, open \"More: time-lapse and download\" and play a day.",
             "search": link, "center": [-104.95, 39.73], "zoom": 10.4},
            {"text": f"From 11 PM to 3 AM, police suspected alcohol in {night[0]:,} of {night[1]:,} crashes: {_pct(*night)}. From 6 AM to 4 PM it was {_pct(*day)}.",
             "search": f"{link}&flags=alcohol_related", "center": [-104.95, 39.73], "zoom": 10.4},
        ],
    }


def covid_story(con) -> dict:
    (c19, d19, a19), (c20, d20, a20) = con.sql("""select count(*), sum(fatal_count), count(*) filter (where month = 4) from crashes
        where year in (2019, 2020) group by year order by year""").fetchall()
    assert c20 < c19 and d20 > d19 and a20 < 0.5 * a19, "The 2020 story says fewer crashes (April: under half) but more deaths: no longer true"
    return {
        "id": "2020", "title": "2020: fewer crashes, more deaths",
        "summary": f"Crashes fell {_pct(c19 - c20, c19)} in 2020. Deaths went from {d19:,} to {d20:,}.",
        "steps": [
            {"text": f"In April 2020, during the COVID-19 stay-at-home orders, Colorado had {a20:,} crashes. In April 2019 it had {a19:,}.",
             "search": "?from=2020&to=2020", **CO_VIEW},
            {"text": f"All of 2020 had {c19 - c20:,} fewer crashes than 2019 ({_pct(c19 - c20, c19)} fewer), but {d20:,} people died, and {d19:,} in 2019. That's "
                     f"{_per_1000(d19, c19)} deaths per 1,000 crashes in 2019 and {_per_1000(d20, c20)} in 2020.",
             "search": "?from=2020&to=2020&show=deaths", **CO_VIEW},
            {"text": "Try Compare → Years with 2019 and 2020 to see when in the week the difference was.",
             "search": "?from=2019&to=2020&show=deaths", **CO_VIEW},
        ],
    }


def tours(con) -> list[dict]:
    """`con` has a `crashes` table (data/processed/co_crashes.parquet)."""
    newest, = con.sql("select max(year) from crashes").fetchall()[0]  # still preliminary, so the stories stop the year before
    first, last = max(newest - 5, NEW_FORM), newest - 1
    where = (f"year between {first} and {last}", f"{first} to {last}", f"?from={first}&to={last}")
    return [*(story(con, *where) for story in (i70_story, elk_deer_story, snow_story, denver_story)), covid_story(con)]
