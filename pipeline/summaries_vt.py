"""The Vermont files for the website, in web/public/data/vt/: the same files and shapes as Delaware's, plus hot spots.

Run from the project folder:   python -m pipeline.summaries_vt        (it runs pipeline.build_vt first)

"deaths" and "injuries" count CRASHES here, not people (see build_vt.py).
"""

import csv
from datetime import date
from pathlib import Path

import duckdb

from pipeline import build_vt, hotspots_vt, miles_vt, places, places_vt, tours_vt
from pipeline.summaries import CONDITIONS, _table, _write, _write_hexes, write_crash_files
from pipeline.summaries_va import newest_year_share

WEB_DATA = Path("web/public/data/vt")
MEASURES = "count(*) as crashes, sum(fatal_count) as deaths, sum(nonfatal_injury_count) as injuries"


def write_all(parquet: Path = build_vt.PROCESSED, out: Path = WEB_DATA, census: Path | None = places.CENSUS, no_type: int = 0) -> None:
    """no_type: how many rows build_vt left out because they have no crash type, for "About the data"."""
    con = duckdb.connect()
    con.sql(f"create table crashes as select * from '{parquet.as_posix()}'")
    years = [y for (y,) in con.sql("select distinct year from crashes order by year").fetchall()]
    last_day = date.fromisoformat(parquet.with_suffix(".last_day.txt").read_text(encoding="utf-8"))
    _write(out / "meta.json", {"state": "VT", "years": years, "preliminary_year": years[-1], "newest_year_share": newest_year_share(last_day),
                               "last_day": last_day.isoformat(), "built": date.today().isoformat(), "non_reportable": no_type})
    labels: dict[str, set] = {}
    for field, _, word in build_vt.values():
        if word and field in ("severity", "weather", "illumination", "road_condition", "collision_type"):
            labels.setdefault(field, set()).add(word)
    _write(out / "labels.json", {field: sorted(words) for field, words in labels.items()})
    grouped = lambda *cols: _table(con, f"select year, {', '.join(cols)}, {MEASURES} from crashes group by all order by all")  # noqa: E731
    _write(out / "by_year.json", _table(con, f"""select year, {MEASURES}, sum(fatal_count) as fatal_crashes,
        count(*) filter (where location_status <> 'ok') as not_on_map from crashes group by year order by year"""))
    _write(out / "by_county.json", grouped("county"))
    _write(out / "by_hour_day.json", grouped("day_of_week", "hour"))
    _write(out / "by_month.json", grouped("month"))
    _write(out / "by_conditions.json", {name: grouped(f"{col} as code") for name, col in CONDITIONS.items()})
    _write_hexes(con, out, years, MEASURES, "nonfatal_injury_count", "fatal_count = 1")
    _write(out / "hotspots.json", hotspots_vt.hotspots(con, years[-5] if len(years) >= 5 else years[0], years[-1]))
    if census:
        with miles_vt.CSV.open() as f:
            _write(out / "miles.json", {"columns": ["year", "county", "daily_miles"],
                                        "rows": [[int(r["year"]), r["county"], int(r["daily_miles"])] for r in csv.DictReader(f)]})
        rows, towns = places_vt.town_places(census)
        used = {t for (t,) in con.sql("select distinct municipality from crashes").fetchall()}  # search only places that have crashes
        rows = [r for r in rows if r[0] == "county" or r[1] in used]
        towns["features"] = [f for f in towns["features"] if f["properties"]["code"] in used]
        _write(out / "places.json", {"columns": ["kind", "code", "name", "population", "west", "south", "east", "north", "county",
                                                 "population_by_year"], "population_years": list(places.POP_YEARS), "rows": rows})
        _write(out / "towns.geojson", towns)
        _write(out / "tours.json", tours_vt.tours(con, years[-6], years[-2]))  # the 5 newest years before the preliminary one
    con.sql("alter table crashes drop column cross_street")  # only the hot spots need it
    write_crash_files(con, out, years)


if __name__ == "__main__":
    counts = build_vt.build()
    print(f"Vermont: {counts}")
    write_all(no_type=counts["no_type"])
    print(f"Wrote Vermont summaries to {WEB_DATA}")
