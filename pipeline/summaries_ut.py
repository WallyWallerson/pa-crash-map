"""The Utah files for the website, in web/public/data/ut/: the same files and shapes as Pennsylvania's.

Run from the project folder:   python -m pipeline.summaries_ut
"""

import csv
from datetime import date
from pathlib import Path

import duckdb

from pipeline import build_ut, hotspots_ut, miles_ut, places, places_de, tours_ut
from pipeline.summaries import CONDITIONS, MEASURES, _grouped, _table, _write, _write_hexes, write_crash_files
from pipeline.summaries_va import newest_year_share

WEB_DATA = Path("web/public/data/ut")
FATAL = f"severity = '{build_ut.FATAL}'"


def write_all(parquet: Path = build_ut.PROCESSED, out: Path = WEB_DATA, census: Path | None = places.CENSUS) -> None:
    """census=None skips the Census borders, population and stories (the tests use that, so they need no downloads)."""
    con = duckdb.connect()
    con.sql(f"create table crashes as select * from '{parquet.as_posix()}'")
    years = [y for (y,) in con.sql("select distinct year from crashes order by year").fetchall()]
    last_day = date.fromisoformat(parquet.with_suffix(".last_day.txt").read_text(encoding="utf-8"))
    _write(out / "meta.json", {"state": "UT", "years": years, "preliminary_year": years[-1],
                               "newest_year_share": newest_year_share(last_day), "last_day": last_day.isoformat(), "built": date.today().isoformat()})
    _write(out / "labels.json", {"weather" if field == "weather1" else field: sorted(w.removeprefix(build_ut.NOT_APPLICABLE) for w in words) for field, words in build_ut.values().items()
                                 if field not in ("junction", "alignment")})  # those two only make yes/no columns
    _write(out / "by_year.json", _table(con, f"""select year, {MEASURES}, count(*) filter (where {FATAL}) as fatal_crashes,
        count(*) filter (where location_status <> 'ok') as not_on_map from crashes group by year order by year"""))
    _write(out / "by_county.json", _grouped(con, "county"))
    _write(out / "by_hour_day.json", _grouped(con, "day_of_week", "hour"))
    _write(out / "by_month.json", _grouped(con, "month"))
    _write(out / "by_conditions.json", {name: _table(con, f"select year, {col} as code, {MEASURES} from crashes group by all order by all")
                                        for name, col in CONDITIONS.items()})
    _write_hexes(con, out, years, fatal=FATAL)
    _write(out / "hotspots.json", hotspots_ut.hotspots(con, years[-5] if len(years) >= 5 else years[0], years[-1]))
    with miles_ut.CSV.open(encoding="utf-8") as f:
        _write(out / "miles.json", {"columns": ["year", "county", "daily_miles"],
                                    "rows": [[int(r["year"]), r["county"], int(r["daily_miles"])] for r in csv.DictReader(f)]})
    if census:
        rows, towns = places_de.town_places(census, "49")
        _write(out / "places.json", {"columns": ["kind", "code", "name", "population", "west", "south", "east", "north", "county",
                                                 "population_by_year"], "population_years": list(places.POP_YEARS), "rows": rows})
        _write(out / "towns.geojson", towns)
        _write(out / "tours.json", tours_ut.tours(con))
    # only our pipeline needs these, so they stay out of the files people download
    con.sql("alter table crashes drop column route")
    con.sql("alter table crashes drop column cross_street")
    write_crash_files(con, out, years)


if __name__ == "__main__":
    write_all()
    print(f"Wrote Utah summaries to {WEB_DATA}")
