"""The Vermont intersections with the most crashes ("hot spots"), written to web/public/data/vt/hotspots.json by summaries_vt.py.

What counts as ONE intersection (decision 121). Vermont has no number for its intersections, and police write one street in many ways
("US-2 Williston Road", "Williston Rd"), so matching names would miss crashes. Distance doesn't: a hot spot is a point and the crashes
police marked as at an intersection within RADIUS_M of it. The busiest point comes first, its crashes are taken out, then the next.
- The name is the two streets police wrote most often there.
- What is left around a busy intersection can look like another one: a spot with the same two streets as a busier one is skipped.
- Vermont is small, so the list is short, and every spot has at least LEAST crashes in the 5 years.
"""

import re
from collections import Counter
from math import cos, radians

import numpy as np

from pipeline.hotspots import TOP_TYPES
from pipeline.hotspots_va import clean_street

TOP_N = 25
LEAST = 20
RADIUS_M = 76  # 250 feet, like Virginia's hot spots and "Before/after" (decision 86)
# "US-2 WILLISTON RD" -> "WILLISTON RD": the route number comes off when a street name follows it
ROUTE_FIRST = re.compile(r"^(?:ALT[. ]*)?(?:US|VT|RTE?|ROUTE)[ .-]*(?:RTE?|ROUTE)?[ .-]*\d+[A-Z]?[ ,]+(?=[A-Z]{3}|[NSEW] [A-Z]{3}|ST )(?!(NORTH|SOUTH|EAST|WEST)$)")


def spot_name(streets: list[str]) -> str:
    """Every street written at the spot -> "WILLISTON RD & DORSET ST": the two written most often."""
    names = Counter(clean_street(ROUTE_FIRST.sub("", s)) for s in streets if "ROUNDABOUT" not in s and "/" not in s)
    found: list[str] = []
    for name in sorted(names, key=lambda n: (-names[n], n)):
        # "SHELBURNE RD" after "SHELBURNE ST" is the same road under another name, not the street that meets it
        if not any(re.sub(r" \w+$", "", a) in b for a, b in [(name, f) for f in found] + [(f, name) for f in found]):
            found.append(name)
    return " & ".join(found[:2]) or "Unnamed intersection"


def hotspots(con, first: int, last: int, least: int = LEAST, top_n: int = TOP_N, latitude: float = 44, hurt: str = "nonfatal_injury_count",
             name_of=spot_name, method: str = "distance") -> dict:
    """`con` has a `crashes` table (data/processed/vt_crashes.parquet). Ranks by crashes in years first..last. Utah's list is made here
    too (hotspots_ut.py): `latitude` is the middle of the state, `hurt` its column with the injured, `name_of` makes a spot's name."""
    all_years = con.sql(f"""select year, lat, lon, street, cross_street, county, municipality, fatal_count, {hurt} as hurt, collision_type
                           from crashes where intersection = 1 and location_status = 'ok' order by crn""").df()
    y, x = all_years.lat.to_numpy() * 111_320, all_years.lon.to_numpy() * 111_320 * cos(radians(latitude))  # flat ground: fine this close
    recent = np.flatnonzero(all_years.year.between(first, last))
    squares: dict[tuple[int, int], list[int]] = {}  # crashes by RADIUS_M square, so only the 9 squares around a point are searched
    for i in recent:
        squares.setdefault((int(y[i] // RADIUS_M), int(x[i] // RADIUS_M)), []).append(i)

    def near(i: int) -> np.ndarray:
        row, col = int(y[i] // RADIUS_M), int(x[i] // RADIUS_M)
        there = np.array([j for r in (-1, 0, 1) for c in (-1, 0, 1) for j in squares.get((row + r, col + c), [])])
        return there[np.hypot(y[there] - y[i], x[there] - x[i]) <= RADIUS_M]

    around, free, spots = {i: near(i) for i in recent}, np.ones(len(all_years), bool), []
    while len(spots) <= top_n:
        count, middle = max(((int(free[js].sum()), -i) for i, js in around.items() if free[i]), default=(0, 0))
        if count < least:
            break
        middle = -middle
        here = all_years.iloc[around[middle][free[around[middle]]]]
        free[here.index] = False
        name = name_of([*here.street.dropna(), *here.cross_street.dropna()])
        if any(set(name.split(" & ")) == set(s["name"].split(" & ")) for s in spots):
            continue
        types = Counter(t if isinstance(t, str) else None for t in here.collision_type)  # pandas writes an empty one as nan
        spots.append({
            "rank": len(spots) + 1, "name": name, "county": here.county.mode()[0], "municipality": here.municipality.mode()[0],
            "lon": round(all_years.lon[middle], 5), "lat": round(all_years.lat[middle], 5),
            "crashes": count, "deaths": int(here.fatal_count.sum()), "serious_injuries" if hurt == "serious_injury_count" else "injuries": int(here.hurt.sum()),
            "crashes_all_years": int((np.hypot(y - y[middle], x - x[middle]) <= RADIUS_M).sum()),
            "types": sorted(([k, n] for k, n in types.items()), key=lambda t: (-t[1], str(t[0])))[:TOP_TYPES], "stories": [],
        })
    if len(spots) > top_n:  # never split a tie at the cut-off (same rule as Pennsylvania)
        spots = [s for s in spots[:top_n] if s["crashes"] > spots[top_n]["crashes"]]
    return {"from": first, "to": last, "all_from": int(all_years.year.min()), "radius_m": RADIUS_M, "method": method, "spots": spots}
