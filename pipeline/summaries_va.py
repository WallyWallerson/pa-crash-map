"""The Virginia files for the website, in web/public/data/va/: the same files and shapes as Pennsylvania's.

Run from the project folder:   python -m pipeline.summaries_va
"""

import csv
from datetime import date
from pathlib import Path

import duckdb

from pipeline import build_va, hotspots_va, miles_va, places, places_va, tours_va
from pipeline.summaries import CONDITIONS, MEASURES, _grouped, _table, _write, _write_hexes, write_crash_files

WEB_DATA = Path("web/public/data/va")
FATAL = f"severity = '{build_va.FATAL}'"


def newest_year_share(last_day: date) -> float:
    """How much of the newest year the data covers: 0.748 when its last crash was on September 30. Rates "a year" divide by it."""
    start = date(last_day.year, 1, 1)
    return round(((last_day - start).days + 1) / (date(last_day.year + 1, 1, 1) - start).days, 3)


def write_all(parquet: Path = build_va.PROCESSED, out: Path = WEB_DATA, census: Path | None = places.CENSUS) -> None:
    """census=None skips the Census borders, population, miles and stories (the tests use that, so they need no downloads)."""
    con = duckdb.connect()
    con.sql(f"create table crashes as select * from '{parquet.as_posix()}'")
    years = [y for (y,) in con.sql("select distinct year from crashes order by year").fetchall()]
    last_day = date.fromisoformat(parquet.with_suffix(".last_day.txt").read_text(encoding="utf-8"))
    _write(out / "meta.json", {"state": "VA", "years": years, "preliminary_year": years[-1],
                               "newest_year_share": newest_year_share(last_day), "last_day": last_day.isoformat(), "built": date.today().isoformat()})
    labels: dict[str, set] = {}
    for field, _, word in build_va.values():
        if word and field != "place":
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
    spots = hotspots_va.hotspots(con, years[-5] if len(years) >= 5 else years[0], years[-1])
    _write(out / "hotspots.json", spots)
    if census:
        used = lambda col: [v for (v,) in con.sql(f"select distinct {col} from crashes where {col} is not null").fetchall()]  # noqa: E731
        rows, towns = places_va.town_places(used("county"), used("municipality"), census)
        _write(out / "places.json", {"columns": ["kind", "code", "name", "population", "west", "south", "east", "north", "county",
                                                 "population_by_year"], "population_years": list(places.POP_YEARS), "rows": rows})
        _write(out / "towns.geojson", towns)
        name_of = {places_va.county_key(c): c for c in used("county")}
        with miles_va.CSV.open(encoding="utf-8") as f:  # VDOT writes "City of Fairfax" and "King & Queen County" there
            _write(out / "miles.json", {"columns": ["year", "county", "daily_miles"], "rows": [
                [int(r["year"]), name_of[places_va.vdot_key(r["county"])], int(r["daily_miles"])] for r in csv.DictReader(f)]})
        _write(out / "tours.json", tours_va.tours(con, spots))
    # only our pipeline needs these, so they stay out of the files people download
    con.sql("alter table crashes drop column node")
    con.sql("alter table crashes drop column node_feet")
    con.sql("alter table crashes drop column route")
    write_crash_files(con, out, years)


if __name__ == "__main__":
    write_all()
    print(f"Wrote Virginia summaries to {WEB_DATA}")
