"""The Virginia intersections with the most crashes ("hot spots"), written to web/public/data/va/hotspots.json by summaries_va.py.

What counts as ONE intersection: VDOT gives every intersection a number. In its own words, a crash's NODE is "The Node ID of the
nearest intersection in the LRS", VDOT's list of all roads. So one intersection = one node. Its crashes are the ones VDOT calls
an intersection crash (INTERSECTION_ANALYSIS) that are at most 250 feet from it, VDOT's own limit (build_va.py: `node`).

- The point on the map is where its crash closest to the middle was.
- The name is the two streets police wrote most often there. One road can be written in many ways ("PATRIOT HWY", "PATRIOT
  HIGHWAY"), so streets are first put together by VDOT's own route name, which has one spelling.
- "All years" starts in 2017: the older data comes from another file, with fewer nodes filled in (docs/va/DATA_NOTES.md).
"""

import re

from pipeline.hotspots import TOP_N, TOP_TYPES

FIRST_NODE_YEAR = 2017
SHORT = {"ROAD": "RD", "STREET": "ST", "AVENUE": "AVE", "BOULEVARD": "BLVD", "HIGHWAY": "HWY", "PARKWAY": "PKWY", "DRIVE": "DR", "LANE": "LN",
         "TRAIL": "TRL", "TURNPIKE": "TPKE", "PIKE": "PIKE", "CIRCLE": "CIR", "COURT": "CT", "ROUTE": "RTE", "NORTH": "N", "SOUTH": "S", "EAST": "E", "WEST": "W"}
# A road's two directions are two routes ("US00258EB" and "US00258WB", "S-VA114PR TODDS LN" and "...NP TODDS LN"): both ends come off
ROAD = "regexp_replace(regexp_replace(route, '^S-VA([0-9]{3})(PR|NP) ', '\\1 '), '(NB|SB|EB|WB)(ALT|BUS)?[0-9]*$', '')"


def clean_street(street: str) -> str:
    """"0234 SUDLEY ROAD" -> "SUDLEY RD": some reports put the road's route number in front."""
    words = re.sub(r"^\d+ (?=.*[A-Z]{3})", "", street.upper()).replace(".", "").split()
    return " ".join(SHORT.get(w, w) if i else w for i, w in enumerate(words))


def spot_name(streets: list[tuple[str, str]]) -> str:
    """[(road, street), ...], most crashes first -> "W MERCURY BLVD & TODDS LN": the first two different roads."""
    names, roads = [], []
    for road, street in streets:
        name = clean_street(street)
        if road not in roads and name and name not in names:
            names.append(name)
            roads.append(road)
    return " & ".join(names[:2]) or "Unnamed intersection"


def hotspots(con, first: int, last: int) -> dict:
    """`con` has a `crashes` table (data/processed/va_crashes.parquet). Ranks by crashes in years first..last."""
    window = f"year between {first} and {last}"
    con.sql(f"create or replace temp view spot_crashes as select * from crashes where node is not null and location_status = 'ok' and year >= {FIRST_NODE_YEAR}")
    top = con.sql(f"""
        select node, arg_min(lat, node_feet) filter (where {window}) as lat, arg_min(lon, node_feet) filter (where {window}) as lon,
               mode(county) filter (where {window}), mode(municipality) filter (where {window}),
               count(*) filter (where {window}) as crashes, coalesce(sum(fatal_count) filter (where {window}), 0) as deaths,
               coalesce(sum(serious_injury_count) filter (where {window}), 0) as serious, count(*)
        from spot_crashes group by node order by crashes desc, deaths desc, serious desc, node limit {TOP_N + 1}""").fetchall()
    # Never split a tie at the cut-off (same rule as Pennsylvania).
    if len(top) > TOP_N and top[TOP_N][5] == top[TOP_N - 1][5]:
        top = [t for t in top if t[5] > top[TOP_N][5]]
    top = top[:TOP_N]

    nodes = f"node in ({', '.join(str(t[0]) for t in top) or 'null'}) and {window}"
    streets: dict[int, list] = {}
    # ramps ("...RMP142.00B") carry the highway's name, not a street that meets here
    for node, road, street in con.sql(f"""select node, {ROAD} as road, mode(street) from spot_crashes
            where {nodes} and street is not null and route not like '%RMP%' group by all order by node, count(*) desc, road""").fetchall():
        streets.setdefault(node, []).append((road, street))
    types: dict[int, list] = {}
    for node, kind, n in con.sql(f"""select node, collision_type, count(*) as n from spot_crashes where {nodes}
                                     group by all order by node, n desc, collision_type""").fetchall():
        types.setdefault(node, []).append([kind, n])
    spots = [{
        "rank": rank, "name": spot_name(streets.get(node, [])), "county": county, "municipality": town, "lon": round(lon, 5), "lat": round(lat, 5),
        "crashes": n, "deaths": int(deaths), "serious_injuries": int(serious), "crashes_all_years": n_all,
        "types": types.get(node, [])[:TOP_TYPES], "stories": [],
    } for rank, (node, lat, lon, county, town, n, deaths, serious, n_all) in enumerate(top, start=1)]
    return {"from": first, "to": last, "all_from": FIRST_NODE_YEAR, "radius_m": 76, "method": "node", "spots": spots}
