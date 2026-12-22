"""The Oregon files for the website, in web/public/data/or/: the same files and shapes as Pennsylvania's.

Run from the project folder:   python -m pipeline.summaries_or
"""

from datetime import date
from pathlib import Path

import duckdb

from pipeline import build_or, places, places_or, tours_or
from pipeline.hotspots import hotspots
from pipeline.summaries import CONDITIONS, MEASURES, _grouped, _table, _write, _write_hexes, write_crash_files

WEB_DATA = Path("web/public/data/or")
FATAL = f"severity = '{build_or.FATAL}'"


def write_all(parquet: Path = build_or.PROCESSED, out: Path = WEB_DATA, census: Path | None = places.CENSUS) -> None:
    """census=None skips the Census borders, population and stories (the tests use that, so they need no downloads)."""
    con = duckdb.connect()
    con.sql(f"create table crashes as select * from '{parquet.as_posix()}'")
    years = [y for (y,) in con.sql("select distinct year from crashes order by year").fetchall()]
    # ODOT publishes a year when it is complete, so there is no newest_year_share. The newest one can still change a little.
    _write(out / "meta.json", {"state": "OR", "years": years, "preliminary_year": years[-1], "built": date.today().isoformat()})
    labels: dict[str, set] = {}
    for field, _, word in build_or.values():
        if word:
            labels.setdefault("weather" if field == "weather1" else field, set()).add(word)
    _write(out / "labels.json", {field: sorted(words) for field, words in labels.items()})
    _write(out / "by_year.json", _table(con, f"""select year, {MEASURES}, count(*) filter (where {FATAL}) as fatal_crashes,
        count(*) filter (where location_status <> 'ok') as not_on_map from crashes group by year order by year"""))
    _write(out / "by_county.json", _grouped(con, "county"))
    _write(out / "by_hour_day.json", _grouped(con, "day_of_week", "hour"))
    _write(out / "by_month.json", _grouped(con, "month"))
    _write(out / "by_conditions.json", {name: _table(con, f"select year, {col} as code, {MEASURES} from crashes group by all order by all")
                                        for name, col in CONDITIONS.items()})
    _write_hexes(con, out, years, fatal=FATAL)
    # Pennsylvania's own rule: ODOT writes down both streets of an intersection too ("NE 82ND AVE & NE GLISAN ST")
    _write(out / "hotspots.json", hotspots(con, years[-5] if len(years) >= 5 else years[0], years[-1]))
    if census:
        used = lambda col: [v for (v,) in con.sql(f"select distinct {col} from crashes where {col} is not null").fetchall()]  # noqa: E731
        rows, cities = places_or.town_places(used("county"), used("municipality"), census)
        _write(out / "places.json", {"columns": ["kind", "code", "name", "population", "west", "south", "east", "north", "county",
                                                 "population_by_year"], "population_years": list(places.POP_YEARS), "rows": rows})
        _write(out / "towns.geojson", cities)
        _write(out / "tours.json", tours_or.tours(con, years[-2]))
    con.sql("alter table crashes drop column highway")  # only the stories need it
    write_crash_files(con, out, years)


if __name__ == "__main__":
    build_or.build()
    write_all()
    print(f"Wrote Oregon summaries to {WEB_DATA}")
