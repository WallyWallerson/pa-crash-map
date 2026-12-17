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
  by_municipality.json  per year and municipality
  by_hour_day.json      per year, day of week and hour (crash clock)
  by_month.json         per year and month
  by_conditions.json    per year for weather, lighting, road surface, collision type
  by_flag.json          per year, how many crashes had each flag
  hex/r5|r6|r7/<year>.json   hexagon totals (located crashes only), one file per year
  crashes/<year>.parquet     every crash of that year, for filtering in the browser, plus its hexagon
                             ids (r5, r6, r7) so filtered hexagons can be counted in the browser
  places.json           every county and town with the area its crashes cover, for search
"""

import gzip
import json
from datetime import date
from pathlib import Path

import duckdb
import h3

from pipeline import codes

PROCESSED = Path("data/processed/crashes.parquet")
WEB_DATA = Path("web/public/data")
# H3 hexagon sizes (average area): r5 ~253 km² (whole state), r6 ~36 km² (region), r7 ~5 km² (town).
HEX_RESOLUTIONS = [5, 6, 7]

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


def write_all(parquet: Path = PROCESSED, out: Path = WEB_DATA) -> None:
    con = duckdb.connect()
    con.sql(f"create view crashes as select * from '{parquet.as_posix()}'")
    years = [r[0] for r in con.sql("select distinct year from crashes order by year").fetchall()]

    _write(out / "meta.json", {
        "years": years,
        "preliminary_year": years[-1],  # PennDOT's newest year is still getting late reports (decision 9)
        "built": date.today().isoformat(),
        "source": "Pennsylvania Department of Transportation (PennDOT) public crash data",
        "hex_resolutions": HEX_RESOLUTIONS,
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
    _write(out / "by_municipality.json", _grouped(con, "municipality"))
    _write(out / "by_hour_day.json", _grouped(con, "day_of_week", "hour"))  # hour null = unknown hour
    _write(out / "by_month.json", _grouped(con, "month"))
    _write(out / "by_conditions.json", {
        name: _table(con, f"select year, {col} as code, {MEASURES} from crashes group by all order by all")
        for name, col in CONDITIONS.items()
    })
    # UNPIVOT turns the 39 flag columns into rows (year, flag, value), so one GROUP BY counts them all.
    flag_cols = ", ".join(f.lower() for f in codes.FLAGS)
    _write(out / "by_flag.json", _table(con, f"""
        select year, flag, {MEASURES} from (
            unpivot (select year, fatal_count, serious_injury_count, {flag_cols} from crashes)
            on {flag_cols} into name flag value is_set
        ) where is_set = 1 group by all order by all"""))

    _write_hexes(con, out, years)
    _write(out / "places.json", _places(con))

    # One parquet file per year with every crash, for filters, charts and CSV download in the browser.
    (out / "crashes").mkdir(parents=True, exist_ok=True)
    for year in years:
        con.sql(f"""copy (select c.* exclude (year), l.r5, l.r6, l.r7
                          from crashes c left join located l using (crn) where c.year = {year} order by crn)
                    to '{(out / "crashes" / f"{year}.parquet").as_posix()}' (format parquet, compression zstd)""")


def _write_hexes(con, out: Path, years: list[int]) -> None:
    located = con.sql("""select crn, year, lat, lon, fatal_count, serious_injury_count
                         from crashes where location_status = 'ok'""").df()
    # Each resolution is computed straight from the point: a small hexagon isn't always fully inside
    # its "parent" big hexagon, so deriving big ones from small ones could put edge crashes in the wrong cell.
    for res in HEX_RESOLUTIONS:
        located[f"r{res}"] = [h3.latlng_to_cell(la, lo, res) for la, lo in zip(located.lat, located.lon)]
    con.register("located", located)
    for res in HEX_RESOLUTIONS:
        for year in years:
            _write(out / "hex" / f"r{res}" / f"{year}.json", _table(con, f"""
                select r{res} as h3, {MEASURES} from located where year = {year}
                group by r{res} order by r{res}"""))


def _places(con) -> dict:
    """Counties and towns for the search box, each with a box around (almost all of) its crashes."""
    # shortcut: the box comes from crash locations (2nd-98th percentile, to skip stray points), not real
    # boundaries; switch to PennDOT/PASDA boundaries (decision 11) when the town report card needs outlines.
    box = """round(quantile_cont(lon, 0.02), 4) as west, round(quantile_cont(lat, 0.02), 4) as south,
             round(quantile_cont(lon, 0.98), 4) as east, round(quantile_cont(lat, 0.98), 4) as north"""
    rows = []
    for kind, col in [("county", "county"), ("town", "municipality")]:
        for code, *bounds in con.sql(f"""select {col}, {box} from crashes
                                         where location_status = 'ok' and {col} is not null group by 1 order by 1""").fetchall():
            name = codes.COUNTY.get(code) if kind == "county" else codes.MUNICIPALITY.get(code)
            if name:  # codes not in the dictionary have no name to search for
                rows.append([kind, code, name, *bounds])
    return {"columns": ["kind", "code", "name", "west", "south", "east", "north"], "rows": rows}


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
