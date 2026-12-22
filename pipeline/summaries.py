"""Stage 3: small summary files for the website, written to web/public/data/.

Run from the project folder:   python -m pipeline.summaries
(`python -m pipeline.build` also runs this at the end.)

Every chart file uses the same compact "table" shape, so the website needs one way to read them all:
    {"columns": ["year", "county", "crashes", ...], "rows": [[2024, 2, 10269, ...], ...]}
Codes stay as numbers; codes.json turns them into words. Every file keeps a "year" column,
so the year slider works on these files alone. Other filters use the per-year crash files (decision 25).

Files:
  meta.json             years, which year is preliminary, build date
  codes.json            code -> label lookups (from pipeline/codes.py)
  by_year.json          crashes, deaths, serious injuries, fatal crashes, missing locations per year
  by_county.json        per year and county
  by_hour_day.json      per year, day of week and hour (crash clock)
  by_month.json         per year and month
  by_conditions.json    per year for weather, lighting, road surface, collision type
  hex/r5|r6|r7/<year>.json   hexagon totals (located crashes only), one file per year
  crashes/<year>.parquet     every crash of that year, for filtering in the browser, plus its hexagon
                             ids (r5, r6, r7) so filtered hexagons can be counted in the browser
  places.json           every county and town: population by year and the box around its border, for search and rates
  miles.json            miles driven a day in each county, by year (PennDOT), for rates per mile driven
  towns.geojson         each town's outline, for the town report card (from pipeline/places.py)
  tours.json            the 3 guided tours, with numbers counted from the data (pipeline/tours.py)
  hotspots.json         the intersections with the most crashes in the newest 5 years (pipeline/hotspots.py)
"""

import csv
import gzip
import json
from datetime import date
from pathlib import Path

import duckdb

from pipeline import codes, hexgrid, hotspots, miles, places, tours

PROCESSED = Path("data/processed/crashes.parquet")
WEB_DATA = Path("web/public/data")
# Hexagon sizes (pipeline/hexgrid.py): r5 ~250 km² (whole state), r6 ~36 km² (region), r7 ~5 km² (town).
HEX_RESOLUTIONS = list(hexgrid.HEX_SIZES)

# What every summary counts: crashes (one per CRN), people killed, people seriously injured.
MEASURES = "count(*) as crashes, sum(fatal_count) as deaths, sum(serious_injury_count) as serious_injuries"
CONDITIONS = {"weather": "weather1", "lighting": "illumination", "road_surface": "road_condition",
              "collision_type": "collision_type"}


def _write(path: Path, obj) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, separators=(",", ":")), encoding="utf-8")  # no spaces = smaller file


def _table(con, sql: str) -> dict:
    """Run a query and return it in our compact {"columns": [...], "rows": [[...], ...]} shape."""
    rel = con.sql(sql)
    return {"columns": rel.columns, "rows": [list(row) for row in rel.fetchall()]}


def _grouped(con, *cols: str) -> dict:
    by = ", ".join(("year",) + cols)
    return _table(con, f"select {by}, {MEASURES} from crashes group by {by} order by {by}")


def write_all(parquet: Path = PROCESSED, out: Path = WEB_DATA, census: Path | None = places.CENSUS) -> None:
    """census=None skips the Census borders and population (the tests use that, so they need no downloads)."""
    con = duckdb.connect()
    con.sql(f"create view crashes as select * from '{parquet.as_posix()}'")
    years = [r[0] for r in con.sql("select distinct year from crashes order by year").fetchall()]

    _write(out / "meta.json", {
        "years": years,
        "preliminary_year": years[-1],  # PennDOT's newest year is still getting late reports (decision 9)
        "built": date.today().isoformat(),
    })
    _write(out / "codes.json", {
        "day_of_week": codes.DAY_OF_WEEK, "severity": codes.SEVERITY, "severity_plain": codes.SEVERITY_PLAIN,
        "illumination": codes.ILLUMINATION, "weather": codes.WEATHER, "road_condition": codes.ROAD_CONDITION,
        "collision_type": codes.COLLISION_TYPE, "intersect_type": codes.INTERSECT_TYPE,
        "urban_rural": codes.URBAN_RURAL, "county": codes.COUNTY, "municipality": codes.MUNICIPALITY,
        "flags": {name.lower(): text for name, text in codes.FLAGS.items()},
    })

    _write(out / "by_year.json", _table(con, f"""
        select year, {MEASURES}, count(*) filter (where severity = 1) as fatal_crashes,
               count(*) filter (where location_status <> 'ok') as not_on_map
        from crashes group by year order by year"""))
    _write(out / "by_county.json", _grouped(con, "county"))
    _write(out / "by_hour_day.json", _grouped(con, "day_of_week", "hour"))  # hour null = unknown hour
    _write(out / "by_month.json", _grouped(con, "month"))
    _write(out / "by_conditions.json", {
        name: _table(con, f"select year, {col} as code, {MEASURES} from crashes group by all order by all")
        for name, col in CONDITIONS.items()
    })

    _write_hexes(con, out, years)
    # miles driven in each county (Stage 11), read from PennDOT's PDFs once by pipeline/miles.py
    with miles.CSV.open() as f:
        _write(out / "miles.json", {"columns": ["year", "county", "daily_miles"],
                                    "rows": [[int(v) for v in r.values()] for r in csv.DictReader(f)]})
    # the same 5 years the map opens with (web/src/state.ts), so the hot spots match what you see first
    _write(out / "hotspots.json", hotspots.hotspots(con, years[-5] if len(years) >= 5 else years[0], years[-1], tours.MATCH))
    if census:
        rows, towns = places.town_places(census)
        used = {c for (c,) in con.sql("select distinct municipality from crashes").fetchall()}
        rows = [r for r in rows if r[0] == "county" or r[1] in used]  # search only towns that have crashes
        if no_people := [r[2] for r in rows if not r[3]]:  # the report card divides by it, so it can't be missing
            raise SystemExit(f"No 2020 population for {no_people}: fix the match in pipeline/places.py, then rebuild.")
        towns["features"] = [f for f in towns["features"] if f["properties"]["code"] in used]
        _write(out / "places.json", {"columns": ["kind", "code", "name", "population", "west", "south", "east", "north",
                                                 "population_by_year"],
                                     "population_years": list(places.POP_YEARS), "rows": rows})
        _write(out / "towns.geojson", towns)
        population = {r[1]: r[3] for r in rows if r[0] == "county"}
        last_complete = years[-2]  # the newest year is preliminary
        _write(out / "tours.json", tours.tours(con, last_complete - 4, last_complete, codes.COUNTY, population))

    write_crash_files(con, out, years)


def write_crash_files(con, out: Path, years: list[int], hexes: bool = True) -> None:
    """One parquet file per year with every crash, for filters, charts and CSV download in the browser.
    Needs the `crashes` view and the `located` table from _write_hexes. Massachusetts uses it too.
    hexes=False: a state without hexagons, whose towns are shaded instead (California)."""
    (out / "crashes").mkdir(parents=True, exist_ok=True)
    for year in years:
        con.sql(f"""copy (select c.* exclude (year){", l.r5, l.r6, l.r7" if hexes else ""}
                          from crashes c {"left join located l using (crn)" if hexes else ""} where c.year = {year} order by crn)
                    to '{(out / "crashes" / f"{year}.parquet").as_posix()}' (format parquet, compression zstd,
                                                                         row_group_size 1000000)""")
    # Privacy (Stage 12, "Near me"): with ONE row group per file, DuckDB in the browser downloads the same parts
    # of the file wherever the person is, so the file requests can't give away their location.
    groups = con.sql(f"""select file_name, max(row_group_id) + 1 from parquet_metadata('{(out / "crashes").as_posix()}/*.parquet')
                         group by file_name having max(row_group_id) > 0""").fetchall()
    if groups:
        raise SystemExit(f"Every crash file must be one row group (Near me privacy), but these aren't: {groups}")


def _write_hexes(con, out: Path, years: list[int], measures: str = MEASURES, injury: str = "serious_injury_count",
                 fatal: str = "severity = 1") -> None:
    """Hexagon totals per size and year. `measures` and `injury`: what the state counts (summaries_ma.py passes its own).
    `fatal`: SQL for "someone died in this crash", which every state has (the all-states map counts it)."""
    located = con.sql(f"""select crn, year, lat, lon, fatal_count, {injury}, ({fatal})::int as fatal
                          from crashes where location_status = 'ok'""").df()
    # Each size is computed straight from the point: a small hexagon isn't fully inside one big hexagon,
    # so adding up small ones into big ones would put edge crashes in the wrong cell.
    for res in HEX_RESOLUTIONS:
        located[f"r{res}"] = [hexgrid.cell(la, lo, res) for la, lo in zip(located.lat, located.lon)]
    con.register("located", located)
    for res in HEX_RESOLUTIONS:
        for year in years:
            _write(out / "hex" / f"r{res}" / f"{year}.json", _table(con, f"""
                select r{res} as hex, {measures}, sum(fatal) as fatal_crashes from located where year = {year}
                group by r{res} order by r{res}"""))


def size_report(out: Path = WEB_DATA) -> list[tuple[str, int, int, int]]:
    """(group, files, bytes, gzipped bytes) per folder. Web servers send files gzipped, so that's the download size."""
    groups: dict[str, list[int]] = {}
    for f in sorted(p for p in out.rglob("*") if p.is_file()):
        rel = f.relative_to(out)
        key = rel.parent.as_posix() if rel.parent != Path(".") else rel.name
        data = f.read_bytes()
        g = groups.setdefault(key, [0, 0, 0])
        g[0] += 1
        g[1] += len(data)
        g[2] += len(gzip.compress(data))
    return [(k, *v) for k, v in groups.items()]


def main() -> None:
    write_all()
    print(f"Wrote summaries to {WEB_DATA}")
    print(f"{'file or folder':<28}{'files':>6}{'size':>12}{'gzipped':>12}")
    for name, n, size, gz in size_report():
        print(f"{name:<28}{n:>6}{size / 1e3:>10.0f}KB{gz / 1e3:>10.0f}KB")


if __name__ == "__main__":
    main()
