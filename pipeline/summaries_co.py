"""The Colorado files for the website, in web/public/data/co/: the same files and shapes as Pennsylvania's.

Run from the project folder:   python -m pipeline.summaries_co

One thing is extra. In 2009-2011 and 2021 a quarter to a third of the crashes have no map point, so hexagons would make some
towns look safe that aren't. For such years the site colors whole towns instead (decision 134), like New York. So
towns.geojson holds each town's numbers per year: crashes (c2021), fatal crashes (f), people killed (d) and seriously injured (s).
"""

import json
from datetime import date
from pathlib import Path

import duckdb

from pipeline import build_co, hotspots_co, places, places_co, tours_co
from pipeline.summaries import CONDITIONS, MEASURES, _grouped, _table, _write, _write_hexes, write_crash_files
from pipeline.summaries_va import newest_year_share

WEB_DATA = Path("web/public/data/co")
FATAL = f"severity = '{build_co.FATAL}'"


def add_town_counts(con, towns: dict, years: list[int], county_of: dict[str, str]) -> None:
    """Puts every town's yearly numbers and its size on the flat web map (like build_ny._shapes) into the towns' GeoJSON."""
    con.load_extension("spatial")
    counts = {(town, year): n for town, year, *n in con.sql(f"""select coalesce(municipality, county), year, count(*), count(*) filter (where {FATAL}),
        sum(fatal_count)::int, sum(serious_injury_count)::int from crashes group by all""").fetchall()}
    for feature in towns["features"]:
        p = feature["properties"]
        p["county"] = county_of.get(p["code"], p["code"])  # Denver and Broomfield are their own county
        p["name"] = places_co.OUTSIDE if p["code"].startswith(places_co.OUTSIDE) else p["code"]
        p["flat_km2"] = round(con.execute("""select ST_Area(ST_Transform(ST_GeomFromGeoJSON(?), 'EPSG:4326', 'EPSG:3857', always_xy := true)) / 1e6""",
                                          [json.dumps(feature["geometry"])]).fetchall()[0][0], 2)
        for y in years:
            p |= dict(zip((f"c{y}", f"f{y}", f"d{y}", f"s{y}"), counts.get((p["code"], y), (0, 0, 0, 0))))
    known = {f["properties"]["code"] for f in towns["features"]}
    if lost := {t for t, _ in counts if t} - known:
        raise SystemExit(f"Colorado places with crashes but no outline: {sorted(lost)}. Check pipeline/places_co.py.")


def write_all(parquet: Path = build_co.PROCESSED, out: Path = WEB_DATA, census: Path | None = places.CENSUS) -> None:
    """census=None skips the Census borders, population and stories (the tests use that, so they need no downloads)."""
    con = duckdb.connect()
    con.sql(f"create table crashes as select * from '{parquet.as_posix()}'")
    years = [y for (y,) in con.sql("select distinct year from crashes order by year").fetchall()]
    last_day = date.fromisoformat(parquet.with_suffix(".last_day.txt").read_text(encoding="utf-8"))
    _write(out / "meta.json", {"state": "CO", "years": years, "preliminary_year": years[-1],
                               "newest_year_share": newest_year_share(last_day), "last_day": last_day.isoformat(), "built": date.today().isoformat()})
    labels: dict[str, set] = {"severity": {s for (s,) in con.sql("select distinct severity from crashes").fetchall()}}
    for field, _, word in build_co.values():
        if field in build_co.WORDS:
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
    spots = hotspots_co.hotspots(con, years[-1])
    _write(out / "hotspots.json", spots)
    if census:
        rows, towns = places_co.town_places(census)
        add_town_counts(con, towns, years, {row[1]: row[8] for row in rows if row[0] == "town"})
        _write(out / "places.json", {"columns": ["kind", "code", "name", "population", "west", "south", "east", "north", "county",
                                                 "population_by_year"], "population_years": list(places.POP_YEARS), "rows": rows})
        _write(out / "towns.geojson", towns)
        _write(out / "tours.json", tours_co.tours(con))
    # only our pipeline needs these, so they stay out of the files people download
    con.sql("drop view corners")
    for column in ("road", "cross_road"):
        con.sql(f"alter table crashes drop column {column}")
    write_crash_files(con, out, years)


if __name__ == "__main__":
    write_all()
    print(f"Wrote Colorado summaries to {WEB_DATA}")
