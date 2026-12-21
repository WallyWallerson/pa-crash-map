"""The Connecticut files for the website, in web/public/data/ct/: the same files and shapes as Massachusetts'.

Run from the project folder:   python -m pipeline.summaries_ct

"deaths" and "injuries" count CRASHES here, not people (see build_ct.py). No hot spots yet.
"""

from datetime import date
from pathlib import Path

import duckdb

from pipeline import build_ct, places, places_ct, tours_ct
from pipeline.summaries import CONDITIONS, _table, _write, _write_hexes, write_crash_files

WEB_DATA = Path("web/public/data/ct")
MEASURES = "count(*) as crashes, sum(fatal_count) as deaths, sum(nonfatal_injury_count) as injuries"


def write_all(parquet: Path = build_ct.PROCESSED, out: Path = WEB_DATA, census: Path | None = places.CENSUS) -> None:
    con = duckdb.connect()
    con.sql(f"create view crashes as select * from '{parquet.as_posix()}'")
    years = [y for (y,) in con.sql("select distinct year from crashes order by year").fetchall()]
    _write(out / "meta.json", {"state": "CT", "years": years, "preliminary_year": years[-1], "built": date.today().isoformat()})
    labels = {("weather" if field == "weather1" else field): sorted(words) for field, words in build_ct.allowed_values().items()}
    _write(out / "labels.json", {**labels, "severity": [*labels["severity"], build_ct.NOT_RECORDED]})
    grouped = lambda *cols: _table(con, f"select year, {', '.join(cols)}, {MEASURES} from crashes group by all order by all")  # noqa: E731
    _write(out / "by_year.json", _table(con, f"""select year, {MEASURES}, sum(fatal_count) as fatal_crashes,
        count(*) filter (where location_status <> 'ok') as not_on_map from crashes group by year order by year"""))
    _write(out / "by_county.json", grouped("county"))
    _write(out / "by_hour_day.json", grouped("day_of_week", "hour"))
    _write(out / "by_month.json", grouped("month"))
    _write(out / "by_conditions.json", {name: grouped(f"{col} as code") for name, col in CONDITIONS.items()})
    _write_hexes(con, out, years, MEASURES, "nonfatal_injury_count", "fatal_count = 1")
    if census:
        rows, towns = places_ct.town_places(census)
        _write(out / "places.json", {"columns": ["kind", "code", "name", "population", "west", "south", "east", "north", "county",
                                                 "population_by_year"], "population_years": list(places.POP_YEARS), "rows": rows})
        _write(out / "towns.geojson", towns)
        _write(out / "tours.json", tours_ct.tours(con, years[-6], years[-2]))  # the 5 newest years before the preliminary one
    write_crash_files(con, out, years)


if __name__ == "__main__":
    write_all()
    print(f"Wrote Connecticut summaries to {WEB_DATA}")
