"""Stage 4: map tiles for the crash dots, one PMTiles file per year, in web/public/tiles/.

Run from the project folder:   python -m pipeline.tiles
(`python -m pipeline.build` also runs this at the end.)

Tippecanoe (the tool that cuts millions of points into map tiles) only runs on Linux/Mac,
so on Windows we run it inside WSL. The steps:
  1. Python writes one small CSV per year: crn, severity, lat, lon (crashes on the map only).
  2. Tippecanoe turns each CSV into web/public/tiles/<year>.pmtiles.

Each dot carries crn, severity (color/size, fatal on top) and what the crash card shows, so the card
appears instantly without loading anything else. Filters use the per-year crash files (Stage 3).
"""

import platform
import shlex
import shutil
import subprocess
from pathlib import Path

import duckdb

from pipeline.tours import story_ids_sql

PROCESSED = Path("data/processed/crashes.parquet")
POINTS = Path("data/processed/points")
TILES = Path("web/public/tiles")
# Dots appear from zoom 13 (a few neighborhoods on screen); hexagons cover the zooms below that.
# Above zoom 14 the map just enlarges zoom 14 tiles, which is how MapLibre normally works.
MIN_ZOOM, MAX_ZOOM = 13, 14
# What the crash card shows (decisions 20-22). Codes stay numbers; the website turns them into words.
CARD_COLUMNS = ["month", "day_of_week", "hour", "street", "county", "municipality", "fatal_count",
                "serious_injury_count", "vehicle_count", "collision_type", "weather1", "illumination", "road_condition"]


def export_points(parquet: Path = PROCESSED, out: Path = POINTS) -> list[Path]:
    out.mkdir(parents=True, exist_ok=True)
    con = duckdb.connect()
    years = [r[0] for r in con.sql(f"select distinct year from '{parquet.as_posix()}' order by year").fetchall()]
    files = []
    for year in years:
        path = out / f"{year}.csv"
        # Dots are drawn in file order, so the last ones end up on top: serious injuries near the end,
        # fatal (severity 1) at the very end (decision 19). Sorting on the code number wouldn't work:
        # 0 means "property damage only". (false sorts before true.)
        # stories: the safety stories this crash matches, like "motorcycles,dark", for the link on its card (Stage 10)
        con.sql(f"""copy (select crn, severity, lat, lon, {", ".join(CARD_COLUMNS)}, {story_ids_sql()} as stories
                          from '{parquet.as_posix()}'
                          where year = {year} and location_status = 'ok'
                          order by severity = 1, severity = 2, crn)
                    to '{path.as_posix()}' (header)""")
        files.append(path)
    return files


def tippecanoe_command() -> list[str] | None:
    """How to start tippecanoe here: directly on Mac/Linux, through WSL on Windows. None if it isn't installed."""
    if platform.system() != "Windows":
        return ["tippecanoe"] if shutil.which("tippecanoe") else None
    found = subprocess.run(["wsl", "-e", "which", "tippecanoe"], capture_output=True)
    return ["wsl", "-e", "tippecanoe"] if found.returncode == 0 else None


def linux_path(path: Path, via_wsl: bool) -> str:
    """WSL sees C:\\Users\\... as /mnt/c/Users/..."""
    p = path.resolve()
    if not via_wsl:
        return str(p)
    return f"/mnt/{p.drive[0].lower()}{p.as_posix()[2:]}"


TIPPECANOE_OPTIONS = [
    "--force", "--quiet", "-l", "crashes", "-z", str(MAX_ZOOM),
    "-r1",  # keep EVERY crash at every zoom (tippecanoe normally drops points to save space)
    "--no-feature-limit", "--no-tile-size-limit",  # never drop; measured Dec 2026: biggest tile 75 KB (2025, zoom 13)
    "-T", "crn:string", "-T", "street:string", "-T", "stories:string",  # crn stays text so it matches the crash files
]


def build_tiles(points: list[Path], tippecanoe: list[str], out: Path = TILES, first_zoom: int = MIN_ZOOM) -> list[Path]:
    options = [*TIPPECANOE_OPTIONS, "-Z", str(first_zoom)]
    out.mkdir(parents=True, exist_ok=True)
    via_wsl = tippecanoe[0] == "wsl"
    made = []
    for csv in points:
        target = out / f"{csv.stem}.pmtiles"
        if not via_wsl:
            subprocess.run(tippecanoe + ["-o", str(target), *options, str(csv)], check=True)
        else:
            # WSL is very slow with files on the Windows drive (3 minutes per year instead of 3 seconds),
            # so copy the CSV into Linux's own /tmp, make the tiles there, then move the result back.
            work = f"/tmp/pa-crash-{out.name}-{csv.stem}"  # the state too, so two states can be built at the same time
            steps = [["cp", linux_path(csv, True), f"{work}.csv"],
                     ["tippecanoe", "-o", f"{work}.pmtiles", *options, f"{work}.csv"],
                     ["mv", f"{work}.pmtiles", linux_path(target, True)],
                     ["rm", f"{work}.csv"]]
            subprocess.run(["wsl", "-e", "sh", "-c", " && ".join(shlex.join(s) for s in steps)], check=True)
        made.append(target)
    return made


def main() -> None:
    points = export_points()
    print(f"Wrote {len(points)} point files to {POINTS}")
    tippecanoe = tippecanoe_command()
    if tippecanoe is None:
        print("Tippecanoe isn't installed (see README, Stage 4), so the map tiles were NOT rebuilt.")
        return
    made = build_tiles(points, tippecanoe)
    total = sum(p.stat().st_size for p in made)
    print(f"Wrote {len(made)} tile files to {TILES} ({total / 1e6:.1f} MB in all)")


if __name__ == "__main__":
    main()
