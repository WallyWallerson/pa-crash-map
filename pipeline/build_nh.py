"""New Hampshire's files for the all-states map: a dot for each fatal crash. Not all crashes (docs/nh/DATA_NOTES.md).

Run from the project folder:   python -m pipeline.build_nh        (after python -m pipeline.download_nh)

- data/processed/nh_crashes.parquet: one row per fatal crash, with the same column names as the other states.
- web/public/data/nh/: by_year.json has no column for all crashes, so the site can only say "not published", never 0.
- web/public/tiles/nh/<year>.pmtiles: the dots. Unlike the other states' they start zoomed out, because New Hampshire has no
  hexagons: a few pale ones would make it look like a safe state.
If the state gives us all its crashes, replace this with a build like the other states' and take `fatalOnly` out of usStates.ts.
"""

import csv
from datetime import date
from pathlib import Path

import duckdb

from pipeline.build_ny import fars_sql
from pipeline.summaries import _table, _write
from pipeline.tiles import build_tiles, tippecanoe_command

RAW = Path("data/raw/nh")
PROCESSED = Path("data/processed/nh_crashes.parquet")
POINTS = Path("data/processed/points_nh")
WEB_DATA = Path("web/public/data/nh")
BOX = (42.69, 45.31, -72.56, -70.60)  # south, north, west, east
FIRST_ZOOM = 0  # phones open the map below zoom 5
CARD_COLUMNS = "month, day_of_week, hour, street, county, fatal_count, vehicle_count, collision_type, weather1, illumination"


def build(raw: Path = RAW, out: Path = PROCESSED, key: str = "nh", name: str = "New Hampshire", box: tuple = BOX) -> int:
    """`key`, `name` and `box` say which state: Rhode Island uses this too (build_ri.py)."""
    values = Path(__file__).with_name(f"{key}_values.csv")
    if not list(raw.glob("fars_*.csv.gz")):
        raise SystemExit(f"No {name} files in {raw}. Run: python -m pipeline.download_{key}")
    con = duckdb.connect()
    con.execute(f"create table words as select * from read_csv('{(raw / 'fars_*.csv.gz').as_posix()}', all_varchar = true, header = true)")
    with values.open(encoding="utf-8") as f:
        allowed = {(r["fars_column"], r["fars_value"]) for r in csv.DictReader(f)}
    for column in sorted({c for c, _ in allowed}):
        found = {(column, v) for (v,) in con.execute(f"select distinct {column} from words").fetchall()}
        if new := found - allowed:
            raise SystemExit(f"New words in the data for {name}: {sorted(new, key=str)}. Check what they mean, then add them to {values}.")
    # MU- and TS- only say who looks after a road (city or town), so they aren't part of its name. House numbers go too: "412 METACOM AVE",
    # but not the number of a numbered street ("35 ST")
    street = "regexp_replace(regexp_replace(street, '\\b(MU|TS)-', '', 'g'), '(^| & )\\d+ (\\w+ \\w)', '\\1\\2', 'g')"
    con.execute(f"""create table crashes as select '{key.upper()}' as state, 'killed' as severity,
            * exclude (source, municipality, nonfatal_injury_count) replace ({street} as street),
            case when lat is null or lon is null or lat > 77 then 'missing'  -- 77.7777, 88.8888 and 99.9999 = no location
                 when lat between {box[0]} and {box[1]} and lon between {box[2]} and {box[3]} then 'ok' else 'outside_{key}' end as location_status
        from ({fars_sql(raw)})""")
    if dupes := con.execute("select year, crn from crashes group by all having count(*) > 1 limit 5").fetchall():  # the numbers start again each year
        raise SystemExit(f"The same {name} crash is in the data more than once, e.g. {dupes}. Download all years again.")
    if con.execute("select count(*) from crashes where fatal_count < 1").fetchall()[0][0]:
        raise SystemExit(f"{name} has a crash without a death in a file of fatal crashes. Check the download.")
    out.parent.mkdir(parents=True, exist_ok=True)
    con.execute(f"copy (select * from crashes order by year, crn) to '{out.as_posix()}' (format parquet)")
    return con.execute("select count(*) from crashes").fetchall()[0][0]


def write_all(parquet: Path = PROCESSED, web: Path = WEB_DATA, points: Path = POINTS, key: str = "nh") -> list[Path]:
    """The site's small files, and one CSV per year with the crashes that have a map point."""
    con = duckdb.connect()
    con.sql(f"create view crashes as select * from '{parquet.as_posix()}'")
    years = [y for (y,) in con.sql("select distinct year from crashes order by year").fetchall()]
    _write(web / "by_year.json", _table(con, """select year, count(*) as fatal_crashes,
        count(*) filter (where location_status <> 'ok') as not_on_map from crashes group by year order by year"""))
    # NHTSA calls a year's first file its "Annual Report File" and finishes it a year later, so the newest year is preliminary
    _write(web / "meta.json", {"state": key.upper(), "years": years, "preliminary_year": years[-1], "built": date.today().isoformat()})
    words = lambda c: [w for (w,) in con.sql(f"select distinct {c} from crashes where {c} is not null order by 1").fetchall()]  # noqa: E731
    _write(web / "labels.json", {"collision_type": words("collision_type"), "weather": words("weather1"),
                                 "illumination": words("illumination"), "county": words("county")})
    points.mkdir(parents=True, exist_ok=True)
    for year in years:
        con.sql(f"""copy (select crn, severity, lat, lon, {CARD_COLUMNS} from crashes where year = {year} and location_status = 'ok' order by crn)
                    to '{(points / f"{year}.csv").as_posix()}' (header)""")
    return [points / f"{year}.csv" for year in years]


def run(key: str, name: str, box: tuple) -> None:
    parquet, tiles = Path(f"data/processed/{key}_crashes.parquet"), Path(f"web/public/tiles/{key}")
    print(f"Wrote {build(Path(f'data/raw/{key}'), parquet, key, name, box):,} fatal crashes to {parquet}")
    points = write_all(parquet, Path(f"web/public/data/{key}"), Path(f"data/processed/points_{key}"), key)
    tippecanoe = tippecanoe_command()
    if tippecanoe is None:
        raise SystemExit(f"Tippecanoe isn't installed (see README, Stage 4), so the dots of {name} were NOT rebuilt.")
    made = build_tiles(points, tippecanoe, tiles, FIRST_ZOOM)
    print(f"Wrote {len(made)} tile files to {tiles} ({sum(p.stat().st_size for p in made) / 1e3:.0f} KB in all)")


if __name__ == "__main__":
    run("nh", "New Hampshire", BOX)
