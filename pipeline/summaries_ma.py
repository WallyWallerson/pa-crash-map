"""Stage MA-3: the Massachusetts summary files for the website, in web/public/data/ma/.

Run from the project folder:   python -m pipeline.summaries_ma
(`python -m pipeline.build` also runs this.)

Same file names and the same compact {"columns": [...], "rows": [[...]]} shape as Pennsylvania's
(pipeline/summaries.py), so the website reads both states the same way. Pennsylvania's files stay where they
were (web/public/data/), so nothing on the PA side moves.

What's different for Massachusetts (see docs/ma/DATA_NOTES.md):
- Values are MassDOT's words, not number codes. labels.json lists every word we accept (pipeline/ma_values.csv).
- MassDOT has no count of seriously injured people, so the measures are crashes, deaths and
  injuries (all non-fatal injured people together). There is no "serious_injuries" column.
- "Municipality" = MassDOT's city or town name (CITY_TOWN_NAME).
- Open years: MassDOT is still updating 2024 onward, so meta.json lists every open year, not just one.

Files: meta.json, labels.json, by_year.json, by_county.json, by_hour_day.json, by_month.json,
by_conditions.json, hex/r5|r6|r7/<year>.json, crashes/<year>.parquet, places.json and towns.geojson,
tours.json (pipeline/tours_ma.py), like Pennsylvania. A town's "code" is MassDOT's town name (pipeline/places_ma.py).
"""

from datetime import date
from pathlib import Path

import duckdb

from pipeline import build_ma, hexgrid, hotspots_ma, places_ma, tours_ma
from pipeline.summaries import CONDITIONS, _table, _write, size_report

PROCESSED = Path("data/processed/ma_crashes.parquet")
WEB_DATA = Path("web/public/data/ma")
HEX_RESOLUTIONS = list(hexgrid.HEX_SIZES)
# shortcut: the hexagon sizes are tuned for Pennsylvania's latitude. Massachusetts is ~1.3° further north,
# so its hexagons cover about 5% less ground. Same grid = same website code; fine unless we compare hexagon
# counts across states.

# What every MA summary counts: crashes, people killed, people injured (not killed).
MEASURES = "count(*) as crashes, sum(fatal_count) as deaths, sum(nonfatal_injury_count) as injuries"


def _grouped(con, *cols: str) -> dict:
    by = ", ".join(("year",) + cols)
    return _table(con, f"select {by}, {MEASURES} from crashes group by {by} order by {by}")


def write_all(parquet: Path = PROCESSED, out: Path = WEB_DATA, census: Path | None = places_ma.CENSUS) -> None:
    """census=None skips the Census borders and population (the tests use that, so they need no downloads)."""
    con = duckdb.connect()
    con.sql(f"create view crashes as select * from '{parquet.as_posix()}'")
    years = [r[0] for r in con.sql("select distinct year from crashes order by year").fetchall()]
    # A year is "open" when most of its crashes are still open (a few old crashes stay open for years).
    open_years = [r[0] for r in con.sql("""select year from crashes group by year
        having count(*) filter (where crash_status like 'Open%') > count(*) / 2 order by year""").fetchall()]

    _write(out / "meta.json", {
        "state": "MA",
        "years": years,
        "preliminary_year": years[-1],
        "open_years": open_years,  # MassDOT: still being updated, not final
        "built": date.today().isoformat(),
    })
    allowed = build_ma.allowed_values()
    _write(out / "labels.json", {field: sorted(words) for field, words in sorted(allowed.items())})

    _write(out / "by_year.json", _table(con, f"""
        select year, {MEASURES}, count(*) filter (where severity = 'Fatal injury') as fatal_crashes,
               count(*) filter (where location_status <> 'ok') as not_on_map
        from crashes group by year order by year"""))
    _write(out / "by_county.json", _grouped(con, "county"))
    _write(out / "by_hour_day.json", _grouped(con, "day_of_week", "hour"))  # hour null = unknown hour
    _write(out / "by_month.json", _grouped(con, "month"))
    _write(out / "by_conditions.json", {
        name: _table(con, f"select year, {col} as code, {MEASURES} from crashes group by all order by all")
        for name, col in CONDITIONS.items()
    })

    # Hexagons: each size computed straight from the point (see summaries.py for why).
    located = con.sql("select crn, year, lat, lon, fatal_count, nonfatal_injury_count from crashes "
                      "where location_status = 'ok'").df()
    for res in HEX_RESOLUTIONS:
        located[f"r{res}"] = [hexgrid.cell(la, lo, res) for la, lo in zip(located.lat, located.lon)]
    con.register("located", located)
    for res in HEX_RESOLUTIONS:
        for year in years:
            _write(out / "hex" / f"r{res}" / f"{year}.json", _table(con, f"""
                select r{res} as hex, {MEASURES} from located where year = {year} group by r{res} order by r{res}"""))

    if census:
        used = {t for (t,) in con.sql("select distinct municipality from crashes").fetchall()}
        rows, towns, unmatched = places_ma.town_places(used, census)
        if unmatched:  # a new MassDOT spelling: add it to places_ma.ALIASES
            raise SystemExit(f"MassDOT towns with no Census match: {unmatched}")
        _write(out / "places.json", {"columns": ["kind", "code", "name", "population", "west", "south", "east", "north", "county"],
                                     "rows": rows})
        _write(out / "towns.geojson", towns)
        closed = [y for y in years if y not in open_years]  # the tours only talk about years MassDOT has closed
        _write(out / "tours.json", tours_ma.tours(con, closed[-5], closed[-1]))

    # the intersections with the most crashes in the years the map opens with (pipeline/hotspots_ma.py)
    _write(out / "hotspots.json", hotspots_ma.hotspots(con, years[-5] if len(years) >= 5 else years[0], years[-1]))

    # One parquet file per year with every crash, for filters, charts and CSV download in the browser.
    (out / "crashes").mkdir(parents=True, exist_ok=True)
    for year in years:
        con.sql(f"""copy (select c.* exclude (year), l.r5, l.r6, l.r7
                          from crashes c left join located l using (crn) where c.year = {year} order by crn)
                    to '{(out / "crashes" / f"{year}.parquet").as_posix()}' (format parquet, compression zstd)""")


def main() -> None:
    write_all()
    print(f"Wrote Massachusetts summaries to {WEB_DATA}")
    print(f"{'file or folder':<28}{'files':>6}{'size':>12}{'gzipped':>12}")
    for name, n, size, gz in size_report(WEB_DATA):
        print(f"{name:<28}{n:>6}{size / 1e3:>10.0f}KB{gz / 1e3:>10.0f}KB")


if __name__ == "__main__":
    main()
