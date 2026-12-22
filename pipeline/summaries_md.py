"""The Maryland files for the website, in web/public/data/md/: the same files and shapes as Connecticut's and Delaware's.

Run from the project folder:   python -m pipeline.summaries_md        (after pipeline.build_md)

"deaths" and "injuries" count CRASHES here, not people (see build_md.py). There is no weather, so by_conditions.json has none and the
website leaves that chart out.
"""

import csv
from datetime import date
from pathlib import Path

import duckdb

from pipeline import build_md, hotspots_md, miles_md, places, places_md, tours_md
from pipeline.summaries import CONDITIONS, _table, _write, _write_hexes, write_crash_files
from pipeline.summaries_va import newest_year_share

WEB_DATA = Path("web/public/data/md")
MEASURES = "count(*) as crashes, sum(fatal_count) as deaths, sum(nonfatal_injury_count) as injuries"


def write_all(parquet: Path = build_md.PROCESSED, out: Path = WEB_DATA, census: Path | None = places.CENSUS) -> None:
    """census=None skips the Census borders, population and stories (the tests use that, so they need no downloads)."""
    con = duckdb.connect()
    con.sql(f"create table crashes as select * from '{parquet.as_posix()}'")
    years = [y for (y,) in con.sql("select distinct year from crashes order by year").fetchall()]
    last_day = date.fromisoformat(parquet.with_suffix(".last_day.txt").read_text(encoding="utf-8"))
    _write(out / "meta.json", {"state": "MD", "years": years, "preliminary_year": years[-1], "newest_year_share": newest_year_share(last_day),
                               "last_day": last_day.isoformat(), "built": date.today().isoformat()})
    labels: dict[str, set] = {}
    for field, _, _, word in build_md.values():
        if word and field in ("severity", "illumination", "road_condition", "collision_type"):
            labels.setdefault(field, set()).add(word)
    _write(out / "labels.json", {field: sorted(words) for field, words in labels.items()})
    grouped = lambda *cols: _table(con, f"select year, {', '.join(cols)}, {MEASURES} from crashes group by all order by all")  # noqa: E731
    _write(out / "by_year.json", _table(con, f"""select year, {MEASURES}, sum(fatal_count) as fatal_crashes,
        count(*) filter (where location_status <> 'ok') as not_on_map from crashes group by year order by year"""))
    _write(out / "by_county.json", grouped("county"))
    _write(out / "by_hour_day.json", grouped("day_of_week", "hour"))
    _write(out / "by_month.json", grouped("month"))
    _write(out / "by_conditions.json", {name: grouped(f"{col} as code") for name, col in CONDITIONS.items() if name != "weather"})
    _write_hexes(con, out, years, MEASURES, "nonfatal_injury_count", "fatal_count = 1")
    _write(out / "hotspots.json", hotspots_md.hotspots(con, years[-1]))
    with miles_md.CSV.open(encoding="utf-8") as f:
        _write(out / "miles.json", {"columns": ["year", "county", "daily_miles"],
                                    "rows": [[int(r["year"]), r["county"], int(r["daily_miles"])] for r in csv.DictReader(f)]})
    if census:
        rows, towns = places_md.town_places(census)
        _write(out / "places.json", {"columns": ["kind", "code", "name", "population", "west", "south", "east", "north", "county",
                                                 "population_by_year"], "population_years": list(places.POP_YEARS), "rows": rows})
        _write(out / "towns.geojson", towns)
        people = {r[1]: r[9] for r in rows if r[0] == "county"}
        _write(out / "tours.json", tours_md.tours(con, years[-6], years[-2], people))  # the 5 newest years before the preliminary one
    con.sql("alter table crashes drop column cross_road")  # only hotspots_md.py needs it
    write_crash_files(con, out, years)


if __name__ == "__main__":
    write_all()
    print(f"Wrote Maryland summaries to {WEB_DATA}")
