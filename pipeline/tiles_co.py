"""Map tiles for the Colorado crash dots, one file per year, in web/public/tiles/co/ (same steps as pipeline/tiles.py).

Run from the project folder:   python -m pipeline.tiles_co          (or only some years: ... tiles_co 2024 2026)
"""

import sys
from pathlib import Path

import duckdb

from pipeline.build_co import FATAL, PROCESSED
from pipeline.tiles import build_tiles, tippecanoe_command

POINTS = Path("data/processed/points_co")
TILES = Path("web/public/tiles/co")
CARD_COLUMNS = ["fatal_count", "serious_injury_count", "vehicle_count", "month", "day_of_week", "hour", "street", "county", "municipality",
                "collision_type", "weather1", "illumination", "road_condition"]


def export_points(parquet: Path = PROCESSED, out: Path = POINTS, only: list[int] | None = None) -> list[Path]:
    out.mkdir(parents=True, exist_ok=True)
    src = f"'{parquet.as_posix()}'"
    files = []
    for (year,) in duckdb.sql(f"select distinct year from {src} order by year").fetchall():
        if only and year not in only:
            continue
        files.append(out / f"{year}.csv")
        # the last ones are drawn on top: crashes with a serious injury near the end, fatal crashes at the very end
        duckdb.sql(f"""copy (select crn, severity, lat, lon, {", ".join(CARD_COLUMNS)} from {src}
                             where year = {year} and location_status = 'ok'
                             order by severity = '{FATAL}', serious_injury_count > 0, crn) to '{files[-1].as_posix()}' (header)""")
    return files


def main() -> None:
    points = export_points(only=[int(y) for y in sys.argv[1:]])
    tippecanoe = tippecanoe_command()
    if tippecanoe is None:
        raise SystemExit("Tippecanoe isn't installed (see README, Stage 4), so the Colorado tiles were NOT rebuilt.")
    made = build_tiles(points, tippecanoe, TILES)
    print(f"Wrote {len(made)} Colorado tile files to {TILES} ({sum(p.stat().st_size for p in made) / 1e6:.1f} MB in all)")


if __name__ == "__main__":
    main()
