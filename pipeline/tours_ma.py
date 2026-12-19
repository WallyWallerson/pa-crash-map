"""Stage MA-5: the Massachusetts guided tours, written to web/public/data/ma/tours.json by summaries_ma.py.

Same rules as Pennsylvania's tours (pipeline/tours.py): every number is counted here from the crash data, and each
story's main claim is checked. If new data ever stops supporting a claim, the build stops with an error instead of
publishing a wrong story. Tours use the 5 newest years MassDOT has CLOSED (its "open" years are still changing).

The 4 tours cover the whole state: the Cape and Islands (Martha's Vineyard), Boston, the western counties, and
all of Massachusetts in 2020. MassDOT's words (county names, "Fatal injury") are used as they are in the data.
"""

from pipeline.tours import _busiest_spot, _one, _pct

MA_VIEW = {"center": [-71.8, 42.2], "zoom": 7.3}
SUMMER = (6, 7, 8)
WEST = ("BERKSHIRE", "FRANKLIN", "HAMPSHIRE", "HAMPDEN")  # the 4 westernmost counties
MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October",
          "November", "December"]


def _by_month(con, where: str) -> dict[int, int]:
    return dict(con.sql(f"select month, count(*) from crashes where {where} group by 1").fetchall())


def tours(con, first: int, last: int) -> list[dict]:
    """`con` has a `crashes` table (data/processed/ma_crashes.parquet). Years first..last are closed years."""
    years = f"year between {first} and {last}"
    span = f"{first} to {last}"
    link = f"?from={first}&to={last}"

    # 1. Summer on the Cape and Islands
    vineyard = _by_month(con, f"{years} and county = 'DUKES'")
    cape = _by_month(con, f"{years} and county = 'BARNSTABLE'")
    state = _by_month(con, years)
    v_peak, c_peak, s_peak = (max(m, key=m.get) for m in (vineyard, cape, state))
    v_low = min(vineyard, key=vineyard.get)
    assert v_peak in SUMMER and c_peak in SUMMER, \
        "Tour 1 says crashes on the Cape and Islands peak in summer: the data no longer shows that"
    assert s_peak not in SUMMER, "Tour 1 says the whole state does NOT peak in summer: the data no longer shows that"
    v_summer = sum(vineyard.get(m, 0) for m in SUMMER)
    islands_tour = {
        "title": "Summer on the Cape and Islands",
        "summary": "Martha's Vineyard and Cape Cod have the most crashes in summer. The state as a whole doesn't.",
        "steps": [
            {"text": f"From {span}, Dukes County (Martha's Vineyard) had {sum(vineyard.values()):,} crashes. "
                     f"{MONTHS[v_peak - 1]} had the most, {vineyard[v_peak]:,}; {MONTHS[v_low - 1]} had the fewest, "
                     f"{vineyard[v_low]:,}. June to August had {_pct(v_summer, sum(vineyard.values()))} of the "
                     f"year's crashes in 3 months.",
             "search": link, "center": [-70.62, 41.41], "zoom": 10.3},
            {"text": f"Cape Cod (Barnstable County) shows the same pattern: {MONTHS[c_peak - 1]} had "
                     f"{cape[c_peak]:,} crashes, the most of any month, against {cape[min(cape, key=cape.get)]:,} "
                     f"in {MONTHS[min(cape, key=cape.get) - 1]}.",
             "search": link, "center": [-70.3, 41.72], "zoom": 9.2},
            {"text": f"All of Massachusetts is different: its busiest month was {MONTHS[s_peak - 1]}, with "
                     f"{state[s_peak]:,} crashes, and no summer month was on top. Open the Charts tab to see "
                     f"crashes by month.",
             "search": link, **MA_VIEW},
        ],
    }

    # 2. Boston on foot
    killed = "severity = 'Fatal injury'"
    s_fatal, s_walk, s_deaths = _one(con, f"""select count(*), count(*) filter (where pedestrian = 1),
        coalesce(sum(fatal_count) filter (where pedestrian = 1), 0) from crashes where {years} and {killed}""")
    b_fatal, b_walk = _one(con, f"""select count(*), count(*) filter (where pedestrian = 1) from crashes
        where {years} and {killed} and municipality = 'BOSTON'""")
    assert b_walk / b_fatal > s_walk / s_fatal, \
        "Tour 2 says Boston's deadly crashes involve people on foot more often than the state's: no longer true"
    walk_link = f"{link}&sev=killed&flags=pedestrian"
    boston_tour = {
        "title": "Boston on foot",
        "summary": f"{_pct(b_walk, b_fatal)} of Boston's deadly crashes involved someone on foot. "
                   f"Statewide: {_pct(s_walk, s_fatal)}.",
        "steps": [
            {"text": f"From {span}, {s_walk:,} of Massachusetts' {s_fatal:,} deadly crashes involved a pedestrian "
                     f"({_pct(s_walk, s_fatal)}). {s_deaths:,} people died in them.",
             "search": walk_link, **MA_VIEW},
            {"text": f"In Boston it was {b_walk:,} of {b_fatal:,} deadly crashes: {_pct(b_walk, b_fatal)}. "
                     f"Each red-orange dot is one of them.",
             "search": walk_link, "center": [-71.08, 42.32], "zoom": 11.3},
            {"text": "Here is the part of Boston with the most crashes involving a pedestrian, of any kind. "
                     "Click a dot to read about it.",
             "search": f"{link}&flags=pedestrian",
             "center": _busiest_spot(con, f"{years} and pedestrian = 1 and municipality = 'BOSTON'"), "zoom": 14},
        ],
    }

    # 3. Icy roads out west
    shares = con.sql(f"""select county, count(*) filter (where icy_road = 1), count(*) from crashes
        where {years} and county is not null group by 1""").fetchall()
    share = {c: icy / n for c, icy, n in shares}
    top = max(share, key=share.get)
    low = min(share, key=share.get)
    icy, total = _one(con, f"select count(*) filter (where icy_road = 1), count(*) from crashes where {years}")
    ice_months = _by_month(con, f"{years} and icy_road = 1")
    winter = sum(ice_months.get(m, 0) for m in (12, 1, 2))
    assert top in WEST, "Tour 3 says a western county has the biggest share of icy-road crashes: no longer true"
    ice_tour = {
        "title": "Icy roads out west",
        "summary": "Where in Massachusetts the biggest share of crashes happened on icy roads.",
        "steps": [
            {"text": f"From {span}, {icy:,} crashes happened on an icy road: {100 * icy / total:.1f}% of all "
                     f"crashes. {_pct(winter, icy)} of them were in December, January or February.",
             "search": f"{link}&flags=icy_road", **MA_VIEW},
            {"text": f"The biggest share was in {top.title()} County, in the west: {100 * share[top]:.1f}% of its "
                     f"crashes were on ice. The smallest was {low.title()} County, {100 * share[low]:.1f}%.",
             "search": f"{link}&flags=icy_road", "center": [-72.9, 42.45], "zoom": 8.6},
        ],
    }

    # 4. 2020: fewer crashes, more deaths
    (c19, d19), (c20, d20) = con.sql("""select count(*), sum(fatal_count) from crashes where year in (2019, 2020)
                                        group by year order by year""").fetchall()
    assert c20 < c19 and d20 > d19, "Tour 4 says 2020 had fewer crashes but more deaths: the data no longer shows that"
    covid_tour = {
        "title": "2020: fewer crashes, more deaths",
        "summary": f"Crashes fell {_pct(c19 - c20, c19)} in 2020. Deaths went up.",
        "steps": [
            {"text": f"In 2019, MassDOT counted {c19:,} crashes and {d19:,} deaths. The map shows where people died.",
             "search": "?from=2019&to=2019&show=deaths", **MA_VIEW},
            {"text": f"In 2020 there were {c19 - c20:,} fewer crashes ({_pct(c19 - c20, c19)} fewer), but deaths "
                     f"went up to {d20:,}. That's {1000 * d19 / c19:.1f} deaths per 1,000 crashes in 2019 and "
                     f"{1000 * d20 / c20:.1f} in 2020.",
             "search": "?from=2020&to=2020&show=deaths", **MA_VIEW},
            {"text": "Try Compare → Two years with 2019 and 2020 to see when in the week the difference was.",
             "search": "?from=2019&to=2020&show=deaths", **MA_VIEW},
        ],
    }
    return [islands_tour, boston_tour, ice_tour, covid_tour]
