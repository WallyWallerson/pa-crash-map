"""The California files for the website, in web/public/data/ca/: the same files and shapes as Massachusetts', which counts the same things.

Run from the project folder:   python -m pipeline.summaries_ca        (after python -m pipeline.build_ca)

Two things are different (docs/ca/DATA_NOTES.md):
- No hexagons. A quarter of the crashes have no map point, and in some big cities nearly all. The city is always known, so
  the site colors whole cities and the rest of each county: the yearly counts are in towns.geojson (decision 156).
- No hot spots: they would miss Los Angeles, San Francisco, San Diego and Sacramento (decision 159).
"""

import csv
from datetime import date
from pathlib import Path

import duckdb

from pipeline import build_ca, miles_ca, places, places_ca, tours_ca
from pipeline.summaries import CONDITIONS, _table, _write, write_crash_files
from pipeline.summaries_ma import MEASURES, _grouped
from pipeline.summaries_va import newest_year_share

WEB_DATA = Path("web/public/data/ca")
FATAL = f"severity = '{build_ca.FATAL}'"
UNFINISHED = 0.01  # a year with more than this share of crashes without a number of people hurt is still being filled in


def write_all(parquet: Path = build_ca.PROCESSED, out: Path = WEB_DATA, census: Path | None = places.CENSUS) -> None:
    """census=None skips the Census borders, population, miles and stories (the tests use that, so they need no downloads)."""
    con = duckdb.connect()
    con.sql(f"create table crashes as select * from '{parquet.as_posix()}'")
    years = [y for (y,) in con.sql("select distinct year from crashes order by year").fetchall()]
    open_years = [y for (y,) in con.sql(f"""select year from crashes group by year
        having avg((severity = '{build_ca.UNKNOWN}')::int) > {UNFINISHED} or year = {years[-1]} order by year""").fetchall()]
    last_day = date.fromisoformat(parquet.with_suffix(".last_day.txt").read_text(encoding="utf-8"))
    _write(out / "meta.json", {"state": "CA", "years": years, "preliminary_year": years[-1], "open_years": open_years,
                               "newest_year_share": newest_year_share(last_day), "last_day": last_day.isoformat(), "built": date.today().isoformat()})
    labels: dict[str, set] = {}
    for field, _, word in build_ca.values():
        if word and field in ("collision_type", "illumination", "road_condition", "weather"):
            labels.setdefault(field, set()).add(word)
    _write(out / "labels.json", {field: sorted(words) for field, words in labels.items()})
    _write(out / "by_year.json", _table(con, f"""select year, {MEASURES}, count(*) filter (where {FATAL}) as fatal_crashes,
        count(*) filter (where location_status <> 'ok') as not_on_map,
        count(*) filter (where severity = '{build_ca.UNKNOWN}') as not_counted_yet from crashes group by year order by year"""))
    _write(out / "by_county.json", _grouped(con, "county"))
    _write(out / "by_hour_day.json", _grouped(con, "day_of_week", "hour"))
    _write(out / "by_month.json", _grouped(con, "month"))
    _write(out / "by_conditions.json", {name: _table(con, f"select year, {col} as code, {MEASURES} from crashes group by all order by all")
                                        for name, col in CONDITIONS.items()})
    if census:
        # c2024, f2024, d2024, s2024: a city's crashes, fatal crashes, people killed and people injured in 2024, for its color on the maps (the same letters as Colorado's)
        counts = con.sql("select municipality, " + ", ".join(
            f"count(*) filter (where year = {y})::int as c{y}, count(*) filter (where year = {y} and {FATAL})::int as f{y}, "
            f"coalesce(sum(fatal_count) filter (where year = {y}), 0)::int as d{y}, coalesce(sum(nonfatal_injury_count) filter (where year = {y}), 0)::int as s{y}" for y in years)
            + " from crashes where municipality is not null group by 1").df()
        rows, towns = places_ca.town_places(counts, census)
        known = {r[1] for r in rows}
        if lost := set(counts.municipality) - known:
            raise SystemExit(f"California cities with crashes but no border: {sorted(lost)}")
        _write(out / "places.json", {"columns": ["kind", "code", "name", "population", "west", "south", "east", "north", "county",
                                                 "population_by_year"], "population_years": list(places.POP_YEARS), "rows": rows})
        _write(out / "towns.geojson", towns)
        with miles_ca.CSV.open(encoding="utf-8") as f:
            _write(out / "miles.json", {"columns": ["year", "county", "daily_miles"],
                                        "rows": [[int(r["year"]), r["county"], int(r["daily_miles"])] for r in csv.DictReader(f)]})
        done = [y for y in years if y not in open_years]
        _write(out / "tours.json", tours_ca.tours(con, done[-5], done[-1]))
    # only our pipeline needs these, so they stay out of the files people download
    for column in ("cross_street", "involved", "highway_patrol", "freeway", "police", "state"):
        con.sql(f"alter table crashes drop column {column}")
    write_crash_files(con, out, years, hexes=False)


if __name__ == "__main__":
    write_all()
    print(f"Wrote California summaries to {WEB_DATA}")
