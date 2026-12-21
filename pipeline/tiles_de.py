"""Map tiles for the Delaware crash dots, one file per year, in web/public/tiles/de/ (same steps as pipeline/tiles.py).

Run from the project folder:   python -m pipeline.tiles_de
"""

from pathlib import Path

import duckdb

from pipeline.build_de import FATAL, PROCESSED
from pipeline.tiles import build_tiles, tippecanoe_command

POINTS = Path("data/processed/points_de")
TILES = Path("web/public/tiles/de")
# No counts of people: Delaware only says how bad the crash was, which is `severity` (pipeline/build_de.py). No street: the data has none.
CARD_COLUMNS = ["month", "day_of_week", "hour", "county", "municipality", "collision_type", "weather1",
                "illumination", "road_condition"]


def export_points(parquet: Path = PROCESSED, out: Path = POINTS) -> list[Path]:
    out.mkdir(parents=True, exist_ok=True)
    src = f"'{parquet.as_posix()}'"
    files = []
    for (year,) in duckdb.sql(f"select distinct year from {src} order by year").fetchall():
        files.append(out / f"{year}.csv")
        # the last ones are drawn on top: crashes with an injury near the end, fatal crashes at the very end
        duckdb.sql(f"""copy (select crn, severity, lat, lon, {", ".join(CARD_COLUMNS)} from {src}
                             where year = {year} and location_status = 'ok'
                             order by severity = '{FATAL}', nonfatal_injury_count, crn) to '{files[-1].as_posix()}' (header)""")
    return files


def main() -> None:
    points = export_points()
    tippecanoe = tippecanoe_command()
    if tippecanoe is None:
        raise SystemExit("Tippecanoe isn't installed (see README, Stage 4), so the Delaware tiles were NOT rebuilt.")
    made = build_tiles(points, tippecanoe, TILES)
    print(f"Wrote {len(made)} Delaware tile files to {TILES} ({sum(p.stat().st_size for p in made) / 1e6:.1f} MB in all)")


if __name__ == "__main__":
    main()
