"""The Utah intersections with the most crashes ("hot spots"), written to web/public/data/ut/hotspots.json by summaries_ut.py.

UDOT gives an intersection no number, police write one street in many ways ("3500 S", "3500 SOUTH", "W 3500 S"), and the newest crashes
often have no route and milepoint yet. Distance works for all of them, so Utah uses Vermont's way (pipeline/hotspots_vt.py): a hot spot is a
point and the intersection crashes within 250 feet of it. The busiest point comes first, its crashes are taken out, then the next.
Ranked by all crashes, at most 50 places like in the bigger states. The name is the two streets written most often there.
"""

import re
from collections import Counter

from pipeline import hotspots_vt
from pipeline.hotspots import TOP_N
from pipeline.hotspots_va import SHORT


def spot_name(streets: list[str]) -> str:
    """Every street written at the spot -> "3500 S & 5600 W". One street in several spellings counts as one: "W 3500 S", "3500 SOUTH ST"."""
    names = Counter()
    for street in streets:
        for part in re.split(r" *[&/,] *| AND ", re.sub(r"\s*\(.*?\)", "", street.upper().replace(".", ""))):  # some fields hold both streets
            if highway := re.search(r"\bI ?- ?(\d+)", part):  # its ramps: "I-15S X ON", "I-15 SB OFF RAMP"
                part = f"I-{highway[1]}"
            elif "RAMP" in part:
                continue
            elif grid := re.search(r"\b(\d+) ?(NORTH|SOUTH|EAST|WEST|[NSEW])\b", part):  # Utah's numbered grid
                part = f"{grid[1]} {grid[2][0]}"
            else:
                words = re.sub(r"^([NSEW]|NORTH|SOUTH|EAST|WEST) (?!TEMPLE)(?=\w{2})|\b[NSEW]B\b", "", part).split()
                part = " ".join(SHORT.get(w, w) if i else w for i, w in enumerate(words))
            if re.search(r"[A-Z]", part):
                names[part] += 1

    def road(name: str) -> str:  # "REDWOOD RD" and "REDWOOD" are one road
        return f" {re.sub(r'(?<=[A-Z]{3}) [A-Z]+$', '', name)} "

    found: list[str] = []
    for name in sorted(names, key=lambda n: (-names[n], n)):
        if not any(road(name) in f" {f} " or road(f) in f" {name} " for f in found):
            found.append(name)
    return " & ".join(found[:2]) or "Unnamed intersection"


def hotspots(con, first: int, last: int, least: int = hotspots_vt.LEAST) -> dict:
    """`con` has a `crashes` table (data/processed/ut_crashes.parquet). Ranks by crashes in years first..last."""
    return hotspots_vt.hotspots(con, first, last, least, TOP_N, 40, "serious_injury_count", spot_name, "junction")
