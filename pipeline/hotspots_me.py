"""The Maine intersections with the most crashes ("hot spots"), written to web/public/data/me/hotspots.json by summaries_me.py.

What counts as ONE intersection: MaineDOT gives every intersection a number, and codes a crash there to it. A big intersection
made of several smaller ones (a traffic circle, or two sides of a divided road) has one main number, which MaineDOT calls the
primary node. So one intersection = one primary node (build_me.py: `node`), with no distance of our own.

- The point on the map is the average of its crashes' points: in a traffic circle that's inside the circle.
- The name is the two street names its crashes have most often.
"""

from pipeline.hotspots import TOP_N, TOP_TYPES


def hotspots(con, first: int, last: int) -> dict:
    """`con` has a `crashes` table (data/processed/me_crashes.parquet). Ranks by crashes in years first..last."""
    window = f"year between {first} and {last}"
    con.sql("create or replace temp view spot_crashes as select * from crashes where node is not null and location_status = 'ok'")
    top = con.sql(f"""
        select node, avg(lat) filter (where {window}) as lat, avg(lon) filter (where {window}) as lon,
               mode(county) filter (where {window}), mode(municipality) filter (where {window}),
               count(*) filter (where {window}) as crashes, coalesce(sum(fatal_count) filter (where {window}), 0) as deaths,
               coalesce(sum(serious_injury_count) filter (where {window}), 0) as serious, count(*)
        from spot_crashes group by node having count(*) filter (where {window}) > 0
        order by crashes desc, deaths desc, serious desc, node limit {TOP_N + 1}""").fetchall()
    # Never split a tie at the cut-off (same rule as Pennsylvania).
    if len(top) > TOP_N and top[TOP_N][5] == top[TOP_N - 1][5]:
        top = [t for t in top if t[5] > top[TOP_N][5]]
    top = top[:TOP_N]

    nodes = f"node in ({', '.join(str(t[0]) for t in top) or 'null'}) and {window}"
    streets: dict[int, list] = {}
    for node, name in con.sql(f"""select node, name from (select node, unnest(string_split(street, ' & ')) as name from spot_crashes where {nodes})
                                  group by node, name order by node, name = 'RAMP', count(*) desc, name""").fetchall():
        streets.setdefault(node, []).append(name)
    types: dict[int, list] = {}
    for node, kind, n in con.sql(f"""select node, collision_type, count(*) as n from spot_crashes where {nodes}
                                     group by all order by node, n desc, collision_type""").fetchall():
        types.setdefault(node, []).append([kind, n])
    spots = [{
        "rank": rank, "name": " & ".join(streets.get(node, [])[:2]) or "Unnamed intersection", "county": county, "municipality": town,
        "lon": round(lon, 5), "lat": round(lat, 5),
        "crashes": n, "deaths": int(deaths), "serious_injuries": int(serious), "crashes_all_years": n_all,
        "types": types.get(node, [])[:TOP_TYPES], "stories": [],
    } for rank, (node, lat, lon, county, town, n, deaths, serious, n_all) in enumerate(top, start=1)]
    return {"from": first, "to": last, "all_from": con.sql("select min(year) from crashes").fetchall()[0][0], "radius_m": 0, "method": "primary", "spots": spots}
