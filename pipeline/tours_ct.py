"""The Connecticut safety stories, written to web/public/data/ct/tours.json by summaries_ct.py (decision 97).

Same rules as Pennsylvania's (pipeline/tours.py): every number is counted here from the crash data, and each story's
main claim is checked. If new data ever stops supporting a claim, the build stops instead of publishing a wrong story.

Connecticut says whether a crash was fatal, not how many people died, so these stories say "fatal crashes", never
"deaths". Deer and pedestrian crashes come from the FIRST harmful event only (docs/ct/DATA_NOTES.md), and they say so.
"""

from pipeline.tours import MONTHS, _busiest_spot, _by_month, _one, _pct, _per_1000

CT_VIEW = {"center": [-72.75, 41.5], "zoom": 8.2}
DARK = "illumination in ('Dark-Lighted', 'Dark-Not Lighted', 'Dark-Unknown Lighting')"  # same as `dark` in usStates.ts
WINTER = (12, 1, 2)


def _hour(hour: int) -> str:
    return f"{hour % 12 or 12} {'AM' if hour < 12 else 'PM'}"


def _top_towns(con, where: str) -> list[tuple[str, int]]:
    return con.sql(f"""select municipality, count(*) from crashes where {where} and municipality is not null
                       group by 1 order by 2 desc, 1 limit 2""").fetchall()


def deer_story(con, years: str, span: str, link: str) -> dict:
    deer = f"{years} and deer_related = 1"
    months = _by_month(con, deer)
    total, peak, low = sum(months.values()), max(months, key=months.get), min(months, key=months.get)
    hour, at_hour = _one(con, f"select hour, count(*) from crashes where {deer} and month = {peak} group by 1 order by 2 desc, 1 limit 1")
    (town, most), _ = _top_towns(con, deer)
    assert peak == 11, "The deer story says November has the most deer crashes: the data no longer shows that"
    return {
        "id": "deer", "title": "Deer season",
        "summary": f"{_pct(months[peak], total)} of the crashes with a deer happened in {MONTHS[peak - 1]}.",
        "steps": [
            {"text": f"From {span}, {total:,} crashes began with hitting a deer. {MONTHS[peak - 1]} had {months[peak]:,} of "
                     f"them, the most of any month. {MONTHS[low - 1]} had the fewest, {months[low]:,}.",
             "search": f"{link}&flags=deer_related", **CT_VIEW},
            {"text": f"In {MONTHS[peak - 1]}, the hour from {_hour(hour)} to {_hour(hour + 1)} had the most: {at_hour:,}. The map "
                     f"shows deer crashes in that hour, in every month.",
             "search": f"{link}&flags=deer_related&hour={hour}", **CT_VIEW},
            {"text": f"{town} had more of them than any other town: {most:,}. Zoom in and click a dot to read about it.",
             "search": f"{link}&flags=deer_related",
             "center": _busiest_spot(con, f"{deer} and municipality = '{town}'"), "zoom": 11.5},
        ],
    }


def dark_story(con, years: str, span: str, link: str) -> dict:
    crashes, fatal, dark, dark_fatal, day, day_fatal, walk, walk_dark = _one(con, f"""select count(*), sum(fatal_count),
        count(*) filter (where {DARK}), sum(fatal_count) filter (where {DARK}),
        count(*) filter (where illumination = 'Daylight'), sum(fatal_count) filter (where illumination = 'Daylight'),
        count(*) filter (where fatal_count = 1 and pedestrian = 1), count(*) filter (where fatal_count = 1 and pedestrian = 1 and {DARK})
        from crashes where {years}""")
    assert dark_fatal / dark > day_fatal / day and dark_fatal / fatal > dark / crashes, \
        "The dark story says crashes in the dark are fatal more often: the data no longer shows that"
    assert walk_dark > walk / 2, "The dark story says most fatal pedestrian crashes happen in the dark: no longer true"
    return {
        "id": "dark", "title": "After dark",
        "summary": f"{_pct(dark, crashes)} of crashes happened in the dark, but {_pct(dark_fatal, fatal)} of fatal crashes did.",
        "steps": [
            {"text": f"From {span}, {dark:,} crashes happened in the dark, with or without streetlights: {_pct(dark, crashes)} of "
                     f"all crashes. They include {dark_fatal:,} of the {fatal:,} fatal crashes ({_pct(dark_fatal, fatal)}).",
             "search": f"{link}&sev=killed&flags=dark", **CT_VIEW},
            {"text": f"In the dark, {_per_1000(dark_fatal, dark)} of every 1,000 crashes were fatal. In daylight it was "
                     f"{_per_1000(day_fatal, day)}. The data doesn't say why.",
             "search": f"{link}&flags=dark", **CT_VIEW},
            {"text": f"{walk_dark:,} of the {walk:,} fatal crashes that began with hitting a pedestrian happened in the dark "
                     f"({_pct(walk_dark, walk)}).",
             "search": f"{link}&sev=killed&flags=pedestrian,dark", **CT_VIEW},
        ],
    }


def walking_story(con, years: str, span: str, link: str) -> dict:
    crashes, fatal, walk, walk_fatal = _one(con, f"""select count(*), sum(fatal_count), count(*) filter (where pedestrian = 1),
        count(*) filter (where pedestrian = 1 and fatal_count = 1) from crashes where {years}""")
    (first, most), (second, next_most) = _top_towns(con, f"{years} and pedestrian = 1")
    assert walk_fatal / fatal > walk / crashes, "The walking story says pedestrian crashes are fatal more often: no longer true"
    return {
        "id": "walking", "title": "On foot",
        "summary": f"Crashes with a pedestrian are {100 * walk / crashes:.1f}% of all crashes, but {_pct(walk_fatal, fatal)} of fatal ones.",
        "steps": [
            {"text": f"From {span}, {walk:,} crashes began with hitting a pedestrian: {100 * walk / crashes:.1f}% of all crashes. "
                     f"Of the {fatal:,} fatal crashes, {walk_fatal:,} did ({_pct(walk_fatal, fatal)}). The data only names the first "
                     f"thing hit, so the real numbers can be higher.",
             "search": f"{link}&sev=killed&flags=pedestrian", **CT_VIEW},
            {"text": f"{first} had the most of any town, {most:,}, then {second} with {next_most:,}. Here is the part of {first} "
                     f"that had the most. Click a dot to read about it.",
             "search": f"{link}&flags=pedestrian",
             "center": _busiest_spot(con, f"{years} and pedestrian = 1 and municipality = '{first}'"), "zoom": 14},
        ],
    }


def snow_story(con, years: str, span: str, link: str) -> dict:
    snow = f"{years} and snow_slush_road = 1"
    months = _by_month(con, snow)
    total, winter = sum(months.values()), sum(months.get(m, 0) for m in WINTER)
    crashes, = _one(con, f"select count(*) from crashes where {years}")
    share = dict(con.sql(f"""select county, count(*) filter (where snow_slush_road = 1) / count(*) from crashes
                             where {years} and county is not null group by 1""").fetchall())
    top, low = max(share, key=share.get), min(share, key=share.get)
    assert top == "Litchfield", "The snow story says Litchfield County has the biggest share of snowy-road crashes: no longer true"
    return {
        "id": "snow", "title": "Snowy roads in the northwest",
        "summary": "Where in Connecticut the biggest share of crashes happened on snow or slush.",
        "steps": [
            {"text": f"From {span}, {total:,} crashes happened on a road with snow or slush: {100 * total / crashes:.1f}% of all "
                     f"crashes. {_pct(winter, total)} of them were in December, January or February.",
             "search": f"{link}&flags=snow_slush_road", **CT_VIEW},
            {"text": f"The biggest share was in {top} County, in the northwest: {100 * share[top]:.1f}% of its crashes. The "
                     f"smallest was in {low} County, {100 * share[low]:.1f}%.",
             "search": f"{link}&flags=snow_slush_road", "center": [-73.2, 41.8], "zoom": 9.3},
        ],
    }


def covid_story(con) -> dict:
    (c19, f19), (c20, f20) = con.sql("""select count(*), sum(fatal_count) from crashes where year in (2019, 2020)
                                        group by year order by year""").fetchall()
    assert c20 < c19 and f20 > f19, "The 2020 story says fewer crashes but more fatal ones: the data no longer shows that"
    return {
        "id": "2020", "title": "2020: fewer crashes, more fatal ones",
        "summary": f"Crashes fell {_pct(c19 - c20, c19)} in 2020. Fatal crashes went up.",
        "steps": [
            {"text": f"In 2019, Connecticut had {c19:,} crashes, and {f19:,} of them were fatal. The map shows the fatal ones.",
             "search": "?from=2019&to=2019&show=deaths", **CT_VIEW},
            {"text": f"In 2020 there were {c19 - c20:,} fewer crashes ({_pct(c19 - c20, c19)} fewer), but {f20:,} fatal ones. "
                     f"That's {_per_1000(f19, c19)} fatal crashes per 1,000 crashes in 2019 and {_per_1000(f20, c20)} in 2020.",
             "search": "?from=2020&to=2020&show=deaths", **CT_VIEW},
            {"text": "Try Compare → Two years with 2019 and 2020 to see when in the week the difference was.",
             "search": "?from=2019&to=2020&show=deaths", **CT_VIEW},
        ],
    }


def tours(con, first: int, last: int) -> list[dict]:
    """`con` has a `crashes` table (data/processed/ct_crashes.parquet). Years first..last are complete years."""
    where = (f"year between {first} and {last}", f"{first} to {last}", f"?from={first}&to={last}")
    return [deer_story(con, *where), dark_story(con, *where), walking_story(con, *where), snow_story(con, *where), covid_story(con)]
