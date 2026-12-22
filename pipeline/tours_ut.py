"""The Utah safety stories, written to web/public/data/ut/tours.json by summaries_ut.py.

Same rules as Pennsylvania's (pipeline/tours.py): every number is counted here from the crash data, and each story's
main claim is checked. If new data ever stops supporting a claim, the build stops instead of publishing a wrong story.

The years: the 5 newest complete ones, 2020 to 2024. What "teenage driver" and "wild animal" mean is in docs/ut/DATA_NOTES.md. UDOT doesn't
say which animal was hit, so the first story never says "deer".
"""

from pipeline.tours import MONTHS, SNOW_OR_ICE, _busiest_spot, _by_month, _one, _pct

UT_VIEW = {"center": [-111.6, 39.5], "zoom": 6}
FRONT = ("Weber", "Davis", "Salt Lake", "Utah")
FRONT_VIEW = {"center": [-111.9, 40.7], "zoom": 8.2}
CANYONS = {"190": "Big Cottonwood Canyon", "210": "Little Cottonwood Canyon"}


def animal_story(con, years: str, span: str, link: str) -> dict:
    animal = f"{years} and wild_animal = 1"
    crashes, wild = _one(con, f"select count(*), sum(wild_animal) from crashes where {years}")
    months = _by_month(con, animal)
    peak = max(months, key=months.get)
    dawn, evening = (_one(con, f"select count(*) from crashes where {animal} and hour in {hours}")[0] for hours in ((5, 6, 7), (18, 19, 20, 21)))
    county, share, n = _one(con, f"select county, avg(wild_animal), sum(wild_animal) from crashes where {years} group by 1 having count(*) >= 500 order by 2 desc limit 1")
    assert peak == 11 and months[11] > 1.4 * wild / 12, "The animal story says November has the most: no longer true"
    assert (dawn + evening) / wild > 0.5, "The animal story says most happen from 5 to 8 AM or 6 to 10 PM: no longer true"
    assert county == "Kane" and share > 0.5, "The animal story says half of Kane County's crashes are with a wild animal: no longer true"
    return {
        "id": "wild-animals", "title": "Wild animals in November",
        "summary": f"November has the most crashes with a wild animal. In {county} County they are {_pct(share, 1)} of all crashes.",
        "steps": [
            {"text": f"From {span}, a vehicle hit a wild animal in {wild:,} crashes, {_pct(wild, crashes)} of all crashes in Utah. {MONTHS[peak - 1]} had "
                     f"{months[peak]:,} of them, the most of any month. The data doesn't say which animal it was.",
             "search": f"{link}&flags=wild_animal", **UT_VIEW},
            {"text": f"{_pct(dawn + evening, wild)} of them happened in seven hours of the day: {dawn:,} from 5 to 8 AM and {evening:,} from 6 to 10 PM.",
             "search": f"{link}&flags=wild_animal", "center": _busiest_spot(con, animal), "zoom": 9.5},
            {"text": f"In {county} County, in the south, {n:,} crashes were with a wild animal: {_pct(share, 1)} of the county's crashes, the biggest share "
                     f"of any county with at least 500 crashes.",
             "search": f"{link}&flags=wild_animal", "center": [-112.3, 37.3], "zoom": 8.2},
        ],
    }


def canyon_story(con, years: str, span: str, link: str) -> dict:
    count = lambda where: _one(con, f"select count(*) filter (where {SNOW_OR_ICE}), count(*) from crashes where {years} and {where}")  # noqa: E731
    state, roads = count("true"), {r: count(f"route = '{r}'") for r in CANYONS}
    months = _by_month(con, f"{years} and {SNOW_OR_ICE}")
    winter = sum(months.get(m, 0) for m in (12, 1, 2, 3))
    assert winter / state[0] > 0.8, "The canyon story says most crashes on snow or ice are December to March: no longer true"
    assert all(s / n > 3 * state[0] / state[1] for s, n in roads.values()), "The canyon story says these roads have over 3 times the state's share: no longer true"
    return {
        "id": "snow-canyons", "title": "Snow in the canyons",
        "summary": f"In Big Cottonwood Canyon, {_pct(*roads['190'])} of crashes were on snow or ice. In all of Utah it was {_pct(*state)}.",
        "steps": [
            {"text": f"From {span}, {state[0]:,} crashes in Utah were on a road with snow, slush or ice: {_pct(*state)} of all crashes. December to March had "
                     f"{_pct(winter, state[0])} of them. The map shows those with snow or slush.",
             "search": f"{link}&flags=snow_slush_road", **UT_VIEW},
            {"text": f"On State Route 190, the {CANYONS['190']} road, it was {roads['190'][0]:,} of {roads['190'][1]:,} crashes: {_pct(*roads['190'])}.",
             "search": f"{link}&flags=snow_slush_road", "center": [-111.69, 40.63], "zoom": 11},
            {"text": f"On State Route 210, the {CANYONS['210']} road, it was {roads['210'][0]:,} of {roads['210'][1]:,}: {_pct(*roads['210'])}. Some crashes have no "
                     f"route number in the data, and those aren't counted for either road.",
             "search": f"{link}&flags=snow_slush_road", "center": [-111.73, 40.575], "zoom": 11.3},
        ],
    }


def freeway_story(con, years: str, span: str, link: str) -> dict:
    count = lambda where: _one(con, f"select count(*) from crashes where {years} and {where}")[0]  # noqa: E731
    everything, i15, front = count("true"), count("route = '15'"), count(f"route = '15' and county in {FRONT}")
    salt_lake = count("route = '15' and county = 'Salt Lake'")
    rear = lambda where: _one(con, f"select avg((collision_type = 'Front to Rear')::int) from crashes where {years} and {where}")[0]  # noqa: E731
    on, off = rear(f"route = '15' and county in {FRONT}"), rear("interstate = 0")
    assert front / i15 > 0.75, "The I-15 story says most of its crashes are in the four Wasatch Front counties: no longer true"
    assert on > 1.2 * off, "The I-15 story says rear-end crashes are more common there: no longer true"
    return {
        "id": "i15-wasatch", "title": "I-15 along the Wasatch Front",
        "summary": f"{_pct(front, i15)} of the crashes on I-15 were in four counties: Weber, Davis, Salt Lake and Utah.",
        "steps": [
            {"text": f"From {span}, at least {i15:,} crashes were on I-15: {_pct(i15, everything)} of all crashes in Utah. Some crashes have no route number in "
                     f"the data. The map shows all interstates.",
             "search": f"{link}&flags=interstate", **UT_VIEW},
            {"text": f"{front:,} of them ({_pct(front, i15)}) were in Weber, Davis, Salt Lake and Utah counties, where I-15 runs along the Wasatch Front. Salt Lake "
                     f"County alone had {salt_lake:,}. More cars drive there, too.",
             "search": f"{link}&flags=interstate", **FRONT_VIEW},
            {"text": f"In {_pct(on, 1)} of those crashes, one vehicle hit the back of another. Away from interstates, it was {_pct(off, 1)}.",
             "search": f"{link}&flags=interstate", "center": [-111.9, 40.6], "zoom": 10.5},
        ],
    }


def teen_story(con, years: str, span: str, link: str) -> dict:
    teen = f"{years} and young_driver = 1"
    crashes, teens = _one(con, f"select count(*), sum(young_driver) from crashes where {years}")
    weekday = "day_of_week between 2 and 6"
    hour, share = _one(con, f"select hour, avg(young_driver) from crashes where {years} and {weekday} and hour between 5 and 20 group by 1 order by 2 desc limit 1")
    afternoon = _one(con, f"select count(*) from crashes where {teen} and {weekday} and hour in (14, 15, 16, 17)")[0]
    months = _by_month(con, teen)
    peak, low = max(months, key=months.get), min(months, key=months.get)
    county, most, its = _one(con, f"select county, avg(young_driver), sum(young_driver) from crashes where {years} group by 1 having count(*) >= 1000 order by 2 desc limit 1")
    assert hour == 14, "The teenage driver story says 2 to 3 PM has the biggest share of the day: no longer true"
    assert (peak, low, county) == (10, 7, "Cache"), "The teenage driver story says October has the most, July the fewest, Cache County the biggest share: no longer true"
    return {
        "id": "teen-drivers", "title": "Teenage drivers after school",
        "summary": f"On weekdays from 2 to 3 PM, a driver aged 15 to 19 was in {_pct(share, 1)} of crashes.",
        "steps": [
            {"text": f"From {span}, {teens:,} crashes had a driver aged 15 to 19: {_pct(teens, crashes)} of all crashes. That doesn't say who caused them.",
             "search": f"{link}&flags=young_driver", **UT_VIEW},
            {"text": f"On weekdays from 2 to 3 PM it was {_pct(share, 1)}, the biggest share of any hour between 5 AM and 9 PM. {afternoon:,} of these crashes happened on a "
                     f"weekday from 2 to 6 PM.",
             "search": f"{link}&flags=young_driver", **FRONT_VIEW},
            {"text": f"{MONTHS[peak - 1]} had the most ({months[peak]:,}) and {MONTHS[low - 1]} the fewest ({months[low]:,}). Of the counties with at least 1,000 crashes, "
                     f"{county} County had the biggest share: {_pct(most, 1)} of its crashes ({its:,}).",
             "search": f"{link}&flags=young_driver", "center": [-111.83, 41.74], "zoom": 10},
        ],
    }


def parks_story(con, years: str, span: str, link: str) -> dict:
    def about(where: str):
        return _one(con, f"select count(*), avg((month between 3 and 10)::int), avg(overturned), sum(overturned) from crashes where {years} and {where}")
    state, grand, garfield = about("true"), about("county = 'Grand'"), about("county = 'Garfield'")
    zion, zion_season = _one(con, f"select count(*), count(*) filter (where month between 3 and 10) from crashes where {years} and municipality = 'Springdale'")
    assert min(grand[1], garfield[1]) > state[1] + 0.08, "The parks story says a bigger share is from March to October there: no longer true"
    assert grand[2] > 4 * state[2], "The parks story says vehicles roll over far more often in Grand County's crashes: no longer true"
    return {
        "id": "national-parks", "title": "Roads near the national parks",
        "summary": "Around Arches and Bryce Canyon, about three in four crashes happen from March to October.",
        "steps": [
            {"text": f"Grand County, with Arches National Park, had {grand[0]:,} crashes from {span}. {_pct(grand[1], 1)} were from March to October. In all of Utah it was "
                     f"{_pct(state[1], 1)}.",
             "search": link, "center": [-109.55, 38.65], "zoom": 9},
            {"text": f"A vehicle rolled over in {grand[3]:,} of Grand County's crashes: {_pct(grand[2], 1)}. In all of Utah it was {_pct(state[2], 1)}.",
             "search": f"{link}&flags=overturned", "center": [-109.55, 38.65], "zoom": 9},
            {"text": f"Garfield County, with most of Bryce Canyon National Park, had {garfield[0]:,} crashes, {_pct(garfield[1], 1)} of them from March to October. Springdale, "
                     f"the town at the entrance of Zion National Park, had {zion:,}, and {zion_season:,} of those were in the same months. The data doesn't say "
                     f"who was visiting.",
             "search": link, "center": [-112.5, 37.45], "zoom": 8.6},
        ],
    }


def tours(con) -> list[dict]:
    """`con` has a `crashes` table (data/processed/ut_crashes.parquet)."""
    newest, = con.sql("select max(year) from crashes").fetchall()[0]  # not a complete year, so the stories stop the year before
    first, last = newest - 5, newest - 1
    where = (f"year between {first} and {last}", f"{first} to {last}", f"?from={first}&to={last}")
    return [story(con, *where) for story in (animal_story, canyon_story, freeway_story, teen_story, parks_story)]
