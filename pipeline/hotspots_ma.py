"""Stage 9 for Massachusetts: the intersections with the most crashes ("hot spots"), written to
web/public/data/ma/hotspots.json by summaries_ma.py.

What counts as ONE intersection. MassDOT's data has no intersection ID either, but it says HOW each crash was
put on the map (GEOCODING_METHOD_NAME, "Geocoding Method"). "At Intersection" means MassDOT placed the crash on
the intersection's own point, so every crash it placed at the same intersection has the same map location
(in 2022-2026, 175,130 such crashes sit on only 44,729 points). So here (decision 78):
1. One intersection = one map point (rounded to 5 decimals, about 1 m) where MassDOT placed crashes
   "At Intersection".
2. Only those crashes count. Crashes MassDOT placed by a street address nearby, or by another method, are left
   out, so a hot spot's real number of crashes can be higher. The site says so.
Pennsylvania's way (pipeline/hotspots.py: two street names within 150 m) doesn't work well here: only about 70% of
Massachusetts intersection crashes list two streets, and the same street is often spelled two ways
("MAIN STREET" and "MAIN ST Rte"), which would split one intersection into several.

The name is the street pair MassDOT wrote most often for that point (its "Roadway" field, e.g.
"BRIDGE ST Rte / DAMON RD Rte"), shown as "BRIDGE ST & DAMON RD": an empty route (" Rte" with no number) is
dropped; route numbers like "Rte 90 E" stay.

Run on its own:   python -m pipeline.hotspots_ma
"""

import re

from pipeline.hotspots import TOP_N, TOP_TYPES

# " Rte" with no route number after it (sometimes a direction letter), right before " / " or the end
EMPTY_ROUTE = re.compile(r"\s+Rte(\s+[NSEW]B?)?(?=\s*/|$)")


def clean_name(street: str | None) -> str:
    """MassDOT's Roadway words as an intersection name: "BRIDGE ST Rte / DAMON RD Rte" -> "BRIDGE ST & DAMON RD"."""
    if not street:
        return "Unnamed intersection"
    parts = [re.sub(r"\s+", " ", EMPTY_ROUTE.sub("", p.strip())).strip() for p in street.split("/")]
    return " & ".join(p for p in parts if p) or "Unnamed intersection"


def hotspots(con, first: int, last: int) -> dict:
    """`con` has a `crashes` table (data/processed/ma_crashes.parquet). Ranks by crashes in years first..last."""
    window = f"year between {first} and {last}"
    con.sql("""create or replace temp view spot_crashes as
        select *, round(lat, 5) as spot_lat, round(lon, 5) as spot_lon from crashes
        where geocode_method = 'At Intersection' and location_status = 'ok'""")
    top = con.sql(f"""
        select spot_lat, spot_lon,
               -- the street pair written most often here; any street name if no crash lists two
               coalesce(mode(street) filter (where {window} and street like '%/%'), mode(street) filter (where {window})) as name,
               mode(county) filter (where {window}) as county, mode(municipality) filter (where {window}) as municipality,
               count(*) filter (where {window}) as crashes,
               coalesce(sum(fatal_count) filter (where {window}), 0) as deaths,
               coalesce(sum(nonfatal_injury_count) filter (where {window}), 0) as injuries,
               count(*) as crashes_all_years
        from spot_crashes group by spot_lat, spot_lon
        order by crashes desc, deaths desc, injuries desc, spot_lat, spot_lon
        limit {TOP_N + 1}""").fetchall()
    # Never split a tie at the cut-off (same rule as Pennsylvania).
    if len(top) > TOP_N and top[TOP_N][5] == top[TOP_N - 1][5]:
        top = [t for t in top if t[5] > top[TOP_N][5]]
    top = top[:TOP_N]

    wanted = {(t[0], t[1]) for t in top}
    types: dict[tuple[float, float], list[list]] = {}
    for la, lo, kind, n in con.sql(f"""select spot_lat, spot_lon, collision_type, count(*) as n from spot_crashes
            where {window} group by all order by spot_lat, spot_lon, n desc, collision_type""").fetchall():
        if (la, lo) in wanted and len(types.setdefault((la, lo), [])) < TOP_TYPES:
            types[(la, lo)].append([kind, n])
    first_year = con.sql("select min(year) from crashes").fetchall()[0][0]
    spots = [{
        "rank": rank, "name": clean_name(name), "county": county, "municipality": town,
        "lon": float(lo), "lat": float(la), "crashes": n, "deaths": int(deaths), "injuries": int(injuries),
        "crashes_all_years": n_all, "types": types.get((la, lo), []), "stories": [],
    } for rank, (la, lo, name, county, town, n, deaths, injuries, n_all) in enumerate(top, start=1)]
    return {"from": first, "to": last, "all_from": first_year, "radius_m": 0, "method": "point", "spots": spots}


def main() -> None:
    """Rebuild only hotspots.json (python -m pipeline.summaries_ma rebuilds it along with everything else)."""
    import duckdb

    from pipeline import summaries, summaries_ma

    con = duckdb.connect()
    con.sql(f"create view crashes as select * from '{summaries_ma.PROCESSED.as_posix()}'")
    years = [y for (y,) in con.sql("select distinct year from crashes order by year").fetchall()]
    result = hotspots(con, years[-5], years[-1])
    summaries._write(summaries_ma.WEB_DATA / "hotspots.json", result)
    print(f"Wrote {len(result['spots'])} hot spots ({result['from']}-{result['to']}) to {summaries_ma.WEB_DATA / 'hotspots.json'}")


if __name__ == "__main__":
    main()
