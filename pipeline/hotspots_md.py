"""The Maryland intersections with the most crashes ("hot spots"), written to web/public/data/md/hotspots.json by summaries_md.py.

Maryland gives intersections no number, and police write the same corner in many ways ("ORLEANS ST & GAY ST", "ENSOR ST GAY ST" on
Orleans St). Matching names alone missed up to half of a corner's crashes. So one hot spot = every crash police marked as
"Intersection or Related" and placed within RADIUS_M (250 feet, Virginia's limit) of the corner's middle. The names only say where
the corners are: the middle is where crashes with the same street names were mapped (hotspots._group), and no crash counts twice.

Only from 2024 on. The older report used the word "intersection" for about twice as many crashes and named the nearest cross road
for nearly every crash, so the two can't be added up (docs/md/DATA_NOTES.md).
"""

from collections import Counter, defaultdict
from heapq import heapify, heappop, heappush
from statistics import median

from pipeline.build_md import DIRECTION
from pipeline.hotspots import CELL_LAT, CELL_LON, TOP_N, TOP_TYPES, _group, _meters

FIRST_YEAR = 2024
RADIUS_M = 76  # 250 feet
KINDS = {"RD", "ST", "AVE", "BLVD", "HWY", "PKWY", "DR", "LA", "PIKE", "WAY", "CT", "PL", "CIR", "TER", "N", "S", "E", "W"}


def words(street: str | None, cross: str) -> str:
    """Every word of both roads once, in A-Z order: the same whichever road police wrote first."""
    return " ".join(sorted(set(f"{street or ''} {DIRECTION.sub('', cross.upper())}".split()) - {"NO", "NAME"}))


def once(cross: str) -> str:
    """"ORLEANS ST ORLEANS ST (WB/L)" -> "ORLEANS ST": a divided road is listed once for each direction."""
    w = DIRECTION.sub("", cross.upper()).split()
    half = len(w) // 2
    return " ".join(w[:half] if half and w[:half] == w[half:] else w)


def spot_name(crashes: list[tuple[str | None, str]]) -> str:
    """[(street, cross road), ...] -> "ORLEANS ST & GAY ST": the two roads named most often. A ramp only when there's nothing else."""
    count = Counter(s for s, _ in crashes if s)
    for s, cross in crashes:  # the cross road counts less: it can hold several roads' names in one text
        name = once(cross)
        if name and name != "NO NAME" and name != s:
            count[name.removeprefix(f"{s} ").removesuffix(f" {s}") if s else name] += 0.5
    ranked = sorted(count, key=lambda s: ("RAMP" in s, -count[s], s))
    core = lambda s: set(s.split()) - KINDS or set(s.split())  # noqa: E731
    names: list[str] = []
    for s in ranked:
        if not any(core(s) <= core(n) or core(n) <= core(s) for n in names):  # "CRAIN HWY" and "ROBERT CRAIN HWY" are one road
            names.append(s)
    return " & ".join(names[:2]) or "Unnamed intersection"


def hotspots(con, last: int, table: str = "crashes", first_year: int = FIRST_YEAR, injury: str = "injuries", method: str = "near",
             plain=lambda road: road) -> dict:
    """`con` has a `crashes` table (data/processed/md_crashes.parquet), or another state's `table` with these columns (hotspots_co.py).
    Ranks by crashes in the 5 newest years, none before first_year. injury: what the site calls the people or crashes in that column.
    plain: tidies a road's name for the spot's name only."""
    first = max(first_year, last - 4)
    rows = con.sql(f"""select lat, lon, street, cross_road, county, municipality, fatal_count, nonfatal_injury_count, collision_type from {table}
                       where cross_road is not null and location_status = 'ok' and year between {first} and {last} order by crn""").fetchall()
    at = lambda lat, lon: (round(lat / CELL_LAT), round(lon / CELL_LON))  # noqa: E731
    cells = [(words(r[2], r[3]), *at(r[0], r[1])) for r in rows]
    corner = _group([(*cell, n) for cell, n in Counter(cells).items()])
    corners, by_cell = defaultdict(list), defaultdict(list)
    for i, (r, cell) in enumerate(zip(rows, cells)):
        corners[corner[cell]].append(r)
        by_cell[cell[1:]].append(i)

    def near(lat: float, lon: float) -> list[int]:
        y, x = at(lat, lon)
        return [i for dy in range(-3, 4) for dx in range(-3, 4) for i in by_cell.get((y + dy, x + dx), ()) if _meters(lat, lon, *rows[i][:2]) <= RADIUS_M]

    heap = []
    for crashes in corners.values():
        lat, lon = median(r[0] for r in crashes), median(r[1] for r in crashes)
        heap.append((-len(near(lat, lon)), lat, lon))
    heapify(heap)
    # The corner with the most crashes first; its crashes are used up, and a corner that shared some of them is counted again
    taken: set[int] = set()
    top = []
    while heap and len(top) <= TOP_N:
        n, lat, lon = heappop(heap)
        left = [i for i in near(lat, lon) if i not in taken]
        if len(left) < -n:
            if left:
                heappush(heap, (-len(left), lat, lon))
            continue
        taken.update(left)
        top.append((lat, lon, [rows[i] for i in left]))
    # Never split a tie at the cut-off (same rule as Pennsylvania)
    if len(top) > TOP_N:
        top = [t for t in top[:TOP_N] if len(t[2]) > len(top[TOP_N][2])]
    most = lambda values: Counter(values).most_common(1)[0][0]  # noqa: E731
    fatal = lambda c: sum(r[6] for r in c)  # noqa: E731
    top.sort(key=lambda t: (-len(t[2]), -fatal(t[2]), t[0], t[1]))
    spots = [{
        "rank": rank, "name": spot_name([(plain(r[2]), plain(r[3])) for r in c]), "county": most(r[4] for r in c), "municipality": most(r[5] for r in c),
        "lon": round(lon, 5), "lat": round(lat, 5), "crashes": len(c), "deaths": fatal(c), injury: sum(r[7] for r in c),
        "crashes_all_years": len(c), "types": [list(t) for t in Counter(r[8] for r in c if r[8]).most_common(TOP_TYPES)], "stories": [],
    } for rank, (lat, lon, c) in enumerate(top, start=1)]
    return {"from": first, "to": last, "all_from": first, "radius_m": RADIUS_M, "method": method, "spots": spots}
