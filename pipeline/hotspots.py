"""Stage 9: the intersections with the most crashes ("hot spots"), written to web/public/data/hotspots.json
by summaries.py.

What counts as ONE intersection. PennDOT's data has no intersection ID, so we build one from what the data
dictionary does give us (decision 68):
1. The crash "took place at an intersection": PennDOT's INTERSECTION flag is 1. (Checked in our 2006-2025 data:
   it is 1 for every crash whose INTERSECT_TYPE isn't "00 mid-block", and 0 for every mid-block one.)
2. PennDOT wrote down two different street names for it (ROADWAY table, "Name of the Roadway"); the build keeps
   the first two, like "ROOSEVELT BL & COTTMAN AV". The order doesn't matter: A & B is the same as B & A.
3. It has a usable map location.
The same two streets can meet more than once (in Pittsburgh, Fifth Av and Penn Av cross in two places), so
crashes with the same two names are only one intersection when they are close together: within RADIUS_M of
the spot where most of them were mapped. Crashes with only one street name can't be matched to an
intersection, so they are left out (22,739 of 915,129 mapped intersection crashes in 2006-2025, 2.5%).

Run on its own:   python -m pipeline.hotspots

Hot spots are ranked by ALL crashes there (any severity) in the newest 5 years, the same years the map shows
when it opens. The all-years total is kept too, for the hot spot card.
"""

from math import cos, hypot, radians

TOP_N = 50  # at most this many hot spots on the site (decision 68); fewer if there's a tie at the cut-off
RADIUS_M = 150  # about 500 feet: crashes with the same two street names closer than this are one intersection
CELL_LAT, CELL_LON = 0.00045, 0.0006  # a grid of ~50 m squares in Pennsylvania, to group crashes mapped together
TOP_TYPES = 3  # the most common kinds of crash shown on each hot spot's card


def _meters(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Distance between two nearby points. Treating the ground as flat is fine over a few hundred meters."""
    return hypot((lat2 - lat1) * 111_320, (lon2 - lon1) * 111_320 * cos(radians(lat1)))


def _group(cells: list[tuple[str, int, int, int]]) -> dict[tuple[str, int, int], int]:
    """cells: (street pair, grid row, grid column, crashes). Returns each cell's intersection number.

    Busiest cell first: it becomes an intersection. Every quieter cell with the same street pair within
    RADIUS_M of an intersection joins it; one that's farther away from all of them starts a new one."""
    centers: dict[str, list[tuple[int, float, float]]] = {}  # street pair -> [(intersection number, lat, lon)]
    found: dict[tuple[str, int, int], int] = {}
    for pair, gy, gx, _n in sorted(cells, key=lambda c: (-c[3], c[0], c[1], c[2])):
        lat, lon = gy * CELL_LAT, gx * CELL_LON
        near = [(_meters(lat, lon, clat, clon), i) for i, clat, clon in centers.get(pair, [])]
        near = [x for x in near if x[0] <= RADIUS_M]
        if near:
            found[(pair, gy, gx)] = min(near)[1]  # the closest one
        else:
            number = len(found)  # unique: each cell is added once, so the count only grows
            centers.setdefault(pair, []).append((number, lat, lon))
            found[(pair, gy, gx)] = number
    return found


def hotspots(con, first: int, last: int, stories: dict[str, str] | None = None) -> dict:
    """`con` has a `crashes` table. Ranks by crashes in years first..last.
    stories: story id -> which crashes it's about (pipeline/tours.py MATCH). A hot spot links to a story when
    more than half of its crashes in those years match it (decision 70)."""
    stories = stories or {}
    story_cols = "".join(f"({where})::int as story_{i}, " for i, where in enumerate(stories.values()))
    crashes = con.sql(f"""
        select {story_cols}year, lat, lon, county, municipality, fatal_count, serious_injury_count, collision_type,
               array_to_string(list_sort(string_split(street, ' & ')), ' & ') as pair,
               round(lat / {CELL_LAT})::int as gy, round(lon / {CELL_LON})::int as gx
        from crashes
        where intersection = 1 and location_status = 'ok' and len(string_split(street, ' & ')) = 2""").df()
    cells = crashes.groupby(["pair", "gy", "gx"]).size().reset_index().itertuples(index=False)
    found = _group([tuple(c) for c in cells])
    crashes["spot"] = [found[k] for k in zip(crashes.pair, crashes.gy, crashes.gx)]
    con.register("spot_crashes", crashes)

    window = f"year between {first} and {last}"
    top = con.sql(f"""
        select spot, any_value(pair) as name, mode(county) as county, mode(municipality) as municipality,
               median(lon) filter (where {window}) as lon, median(lat) filter (where {window}) as lat,
               count(*) filter (where {window}) as crashes,
               coalesce(sum(fatal_count) filter (where {window}), 0) as deaths,
               coalesce(sum(serious_injury_count) filter (where {window}), 0) as serious_injuries,
               count(*) as crashes_all_years,
               [{", ".join(f"avg(story_{i}) filter (where {window})" for i in range(len(stories)))}] as story_shares
        from spot_crashes group by spot
        order by crashes desc, deaths desc, serious_injuries desc, name
        limit {TOP_N + 1}""").fetchall()
    # Never split a tie: if the next one has as many crashes as the last one, leave that whole tied group out,
    # so it's never a coin flip which of two equal intersections makes the list.
    if len(top) > TOP_N and top[TOP_N][6] == top[TOP_N - 1][6]:
        top = [t for t in top if t[6] > top[TOP_N][6]]
    top = top[:TOP_N]
    # The most common kinds of crash at each hot spot, busiest first.
    types: dict[int, list[list[int]]] = {}
    for spot, code, n in con.sql(f"""select spot, collision_type, count(*) as n from spot_crashes
            where {window} and spot in ({", ".join(str(t[0]) for t in top) or "null"})
            group by all order by spot, n desc, collision_type""").fetchall():
        if len(types.setdefault(spot, [])) < TOP_TYPES:
            types[spot].append([code, n])
    con.unregister("spot_crashes")

    spots = [{
        "rank": rank, "name": name, "county": county, "municipality": town,
        "lon": round(lon, 5), "lat": round(lat, 5),  # ~1 m: more than enough to find an intersection
        "crashes": n, "deaths": int(deaths), "serious_injuries": int(serious),
        "crashes_all_years": n_all, "types": types.get(spot, []),
        "stories": [story for story, share in zip(stories, shares) if share is not None and share > 0.5],
    } for rank, (spot, name, county, town, lon, lat, n, deaths, serious, n_all, shares) in enumerate(top, start=1)]
    first_year = con.sql("select min(year) from crashes").fetchall()[0][0]
    return {"from": first, "to": last, "all_from": first_year, "radius_m": RADIUS_M, "spots": spots}


def main() -> None:
    """Rebuild only hotspots.json (python -m pipeline.summaries rebuilds it along with everything else)."""
    import duckdb

    from pipeline import summaries, tours

    con = duckdb.connect()
    con.sql(f"create view crashes as select * from '{summaries.PROCESSED.as_posix()}'")
    years = [y for (y,) in con.sql("select distinct year from crashes order by year").fetchall()]
    result = hotspots(con, years[-5], years[-1], tours.MATCH)
    summaries._write(summaries.WEB_DATA / "hotspots.json", result)
    print(f"Wrote {len(result['spots'])} hot spots ({result['from']}-{result['to']}) to {summaries.WEB_DATA / 'hotspots.json'}")


if __name__ == "__main__":
    main()
