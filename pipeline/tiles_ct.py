"""Map tiles for the Connecticut crash dots, one file per year, in web/public/tiles/ct/ (same steps as pipeline/tiles.py).

Run from the project folder:   python -m pipeline.tiles_ct
"""

from pathlib import Path

import duckdb

from pipeline.build_ct import FATAL, PROCESSED
from pipeline.tiles import build_tiles, tippecanoe_command

POINTS = Path("data/processed/points_ct")
TILES = Path("web/public/tiles/ct")
# No counts of people: Connecticut only gives the worst injury, which is `severity` (pipeline/build_ct.py)
CARD_COLUMNS = ["month", "day_of_week", "hour", "street", "county", "municipality", "collision_type", "weather1",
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
        raise SystemExit("Tippecanoe isn't installed (see README, Stage 4), so the Connecticut tiles were NOT rebuilt.")
    made = build_tiles(points, tippecanoe, TILES)
    print(f"Wrote {len(made)} Connecticut tile files to {TILES} ({sum(p.stat().st_size for p in made) / 1e6:.1f} MB in all)")


if __name__ == "__main__":
    main()
