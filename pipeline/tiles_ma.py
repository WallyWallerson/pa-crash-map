"""Stage MA-3: map tiles for the Massachusetts crash dots, one PMTiles file per year, in web/public/tiles/ma/.

Run from the project folder:   python -m pipeline.tiles_ma
(`python -m pipeline.build` also runs this.)

Same steps and tippecanoe settings as Pennsylvania (pipeline/tiles.py): Python writes one CSV per year,
tippecanoe turns it into tiles. Only the columns differ, because the MA crash card shows MA's fields.
"""

from pathlib import Path

import duckdb

from pipeline.tiles import build_tiles, tippecanoe_command

PROCESSED = Path("data/processed/ma_crashes.parquet")
POINTS = Path("data/processed/points_ma")
TILES = Path("web/public/tiles/ma")
# What the MA crash card shows: like PA's, but injuries are one number (MassDOT doesn't split them by level).
CARD_COLUMNS = ["month", "day_of_week", "hour", "street", "county", "municipality", "fatal_count",
                "nonfatal_injury_count", "vehicle_count", "collision_type", "weather1", "illumination", "road_condition",
                "max_injury"]  # max_injury: the map colors a crash with a serious worst injury as a serious dot


def export_points(parquet: Path = PROCESSED, out: Path = POINTS) -> list[Path]:
    out.mkdir(parents=True, exist_ok=True)
    con = duckdb.connect()
    src = f"'{parquet.as_posix()}'"
    years = [r[0] for r in con.sql(f"select distinct year from {src} order by year").fetchall()]
    files = []
    for year in years:
        path = out / f"{year}.csv"
        # Dots are drawn in file order, so the last ones end up on top: injury crashes near the end,
        # fatal crashes at the very end (like PA, decision 19). (false sorts before true.)
        con.sql(f"""copy (select crn, severity, lat, lon, {", ".join(CARD_COLUMNS)} from {src}
                          where year = {year} and location_status = 'ok'
                          order by severity = 'Fatal injury', severity = 'Non-fatal injury', crn)
                    to '{path.as_posix()}' (header)""")
        files.append(path)
    return files


def main() -> None:
    points = export_points()
    print(f"Wrote {len(points)} Massachusetts point files to {POINTS}")
    tippecanoe = tippecanoe_command()
    if tippecanoe is None:
        print("Tippecanoe isn't installed (see README, Stage 4), so the Massachusetts map tiles were NOT rebuilt.")
        return
    made = build_tiles(points, tippecanoe, TILES)
    total = sum(p.stat().st_size for p in made)
    print(f"Wrote {len(made)} Massachusetts tile files to {TILES} ({total / 1e6:.1f} MB in all)")


if __name__ == "__main__":
    main()
