"""The Delaware files for the website, in web/public/data/de/: the same files and shapes as Connecticut's.

Run from the project folder:   python -m pipeline.summaries_de        (it runs pipeline.build_de first)

"deaths" and "injuries" count CRASHES here, not people (see build_de.py). No hot spots: Delaware has no street names, and
crashes at one corner don't share a map point (docs/de/DATA_NOTES.md).
"""

import csv
from datetime import date
from pathlib import Path

import duckdb

from pipeline import build_de, miles_de, places, places_de, tours_de
from pipeline.summaries import CONDITIONS, _table, _write, _write_hexes, write_crash_files

WEB_DATA = Path("web/public/data/de")
MEASURES = "count(*) as crashes, sum(fatal_count) as deaths, sum(nonfatal_injury_count) as injuries"


def write_all(parquet: Path = build_de.PROCESSED, out: Path = WEB_DATA, census: Path | None = places.CENSUS, non_reportable: int = 0) -> None:
    """non_reportable: how many crashes build_de left out, for "About the data"."""
    con = duckdb.connect()
    con.sql(f"create view crashes as select * from '{parquet.as_posix()}'")
    years = [y for (y,) in con.sql("select distinct year from crashes order by year").fetchall()]
    _write(out / "meta.json", {"state": "DE", "years": years, "preliminary_year": years[-1], "built": date.today().isoformat(),
                               "non_reportable": non_reportable})
    words = build_de.values()
    _write(out / "labels.json", {field: sorted(filter(None, words[field].values()))
                                 for field in ("severity", "weather", "illumination", "road_condition", "collision_type")})
    grouped = lambda *cols: _table(con, f"select year, {', '.join(cols)}, {MEASURES} from crashes group by all order by all")  # noqa: E731
    _write(out / "by_year.json", _table(con, f"""select year, {MEASURES}, sum(fatal_count) as fatal_crashes,
        count(*) filter (where location_status <> 'ok') as not_on_map from crashes group by year order by year"""))
    _write(out / "by_county.json", grouped("county"))
    _write(out / "by_hour_day.json", grouped("day_of_week", "hour"))
    _write(out / "by_month.json", grouped("month"))
    _write(out / "by_conditions.json", {name: grouped(f"{col} as code") for name, col in CONDITIONS.items()})
    _write_hexes(con, out, years, MEASURES, "nonfatal_injury_count", "fatal_count = 1")
    with miles_de.CSV.open() as f:
        _write(out / "miles.json", {"columns": ["year", "county", "daily_miles"],
                                    "rows": [[int(r["year"]), r["county"], int(r["daily_miles"])] for r in csv.DictReader(f)]})
    if census:
        rows, towns = places_de.town_places(census)
        _write(out / "places.json", {"columns": ["kind", "code", "name", "population", "west", "south", "east", "north", "county",
                                                 "population_by_year"], "population_years": list(places.POP_YEARS), "rows": rows})
        _write(out / "towns.geojson", towns)
        _write(out / "tours.json", tours_de.tours(con, years[-6], years[-2]))  # the 5 newest years before the preliminary one
    write_crash_files(con, out, years)


if __name__ == "__main__":
    counts = build_de.build()
    print(f"Delaware: {counts}")
    write_all(non_reportable=counts["non_reportable"])
    print(f"Wrote Delaware summaries to {WEB_DATA}")
