"""Borders and yearly population for Delaware's 3 counties and its cities and towns (U.S. Census Bureau, like the other states).

The crash data names the county but no town, so build_de.py looks up each crash's map point in the 2020 town borders. Most of
Delaware isn't in any city or town. Those crashes are "Outside a town", one place per county: the Census has the number of
people there too (its "balance of county" rows). A few towns lie in two counties (Milford, Smyrna): places.json names the
county that holds most of their land.
Utah works the same way and uses this file too, with its own Census number (`state`).
"""

import csv
import json
import urllib.request
from pathlib import Path

from pipeline.places import CENSUS, _box, _connect, by_year, download
from pipeline.places_ma import COUNTIES_ZIP, POPULATION, plain_name

TOWNS_YEAR = {"49": 2024}  # the year of the town borders, 2020 if not named: Utah has two cities that are newer (Erda and Lake Point)
OUTSIDE = "Outside a town"


def outside(county: str) -> str:
    """The "town" code of a county's crashes that aren't in any city or town."""
    return f"{OUTSIDE} ({county})"


def shapes(folder: Path = CENSUS, state: str = "10"):
    """state: 10 = Delaware, 08 = Colorado, 49 = Utah. A database with tables `towns` (name, fips, county, geom) and `counties` (name, fips, geom)."""
    download(folder)
    year = TOWNS_YEAR.get(state, 2020)
    towns_zip = f"cb_{year}_{state}_place_500k.zip"
    if not (folder / towns_zip).exists():
        url = f"https://www2.census.gov/geo/tiger/GENZ{year}/shp/{towns_zip}"
        print(f"Downloading {url}")
        urllib.request.urlretrieve(url, folder / towns_zip)
    con = _connect()
    shp = lambda f: f"ST_Read('/vsizip/{(folder / f).as_posix()}/{f.removesuffix('.zip')}.shp')"  # noqa: E731
    con.sql(f"create table counties as select NAME as name, COUNTYFP as fips, geom from {shp(COUNTIES_ZIP)} where STATEFP = '{state}'")
    # "CDP" = a place name the Census uses for its counts, not a city or town with its own government
    con.sql(f"""create table towns as select p.NAME as name, p.PLACEFP as fips,
                    arg_max(c.name, ST_Area(ST_Intersection(p.geom, c.geom))) as county, any_value(p.geom) as geom
                from {shp(towns_zip)} p join counties c on ST_Intersects(p.geom, c.geom) where p.NAMELSAD not like '%CDP' group by all""")
    return con


def town_places(folder: Path = CENSUS, state: str = "10", new_codes: dict[str, str] = {}, gone: set[str] = set()) -> tuple[list[list], dict]:
    """(rows for places.json, towns GeoJSON). new_codes: a town's number in the borders -> in the population file. gone: towns to leave out. The rows have the same columns as Massachusetts' (places_ma.py)."""
    con = shapes(folder, state)
    con.execute("delete from towns where fips in (select unnest(?::text[]))", [list(gone)])
    towns_people, county_people, outside_people = {}, {}, {}
    with (folder / POPULATION).open(encoding="latin-1") as f:
        for r in csv.DictReader(f):
            if r["STATE"] != state:
                continue
            if r["SUMLEV"] == "162":  # a whole city or town, in however many counties
                towns_people[r["PLACE"]] = by_year(r)
            elif r["SUMLEV"] == "050":
                county_people[r["COUNTY"]] = by_year(r)
            elif r["SUMLEV"] == "157" and r["NAME"].startswith("Balance of"):
                outside_people[r["COUNTY"]] = by_year(r)
    box = "ST_XMin(geom), ST_YMin(geom), ST_XMax(geom), ST_YMax(geom)"
    shape = "ST_AsGeoJSON(ST_ReducePrecision(geom, 0.0001))"
    counties = con.sql(f"select name, fips, {box} from counties order by name").fetchall()
    rows = [["county", name, name, county_people[fips][0], *_box(b), None, county_people[fips]] for name, fips, *b in counties]
    features = []

    def add(code: str, name: str, county: str, people: list[int], b, geometry: str) -> None:
        rows.append(["town", code, name, people[0], *_box(b), county, people])
        features.append({"type": "Feature", "properties": {"code": code}, "geometry": json.loads(geometry)})

    for name, fips, county, *b, geometry in con.sql(f"select name, fips, county, {box}, {shape} from towns order by name").fetchall():
        add(name, plain_name(name), county, towns_people[new_codes.get(fips, fips)], b, geometry)
    for name, fips, *b, geometry in con.sql(f"""with rest as (select name, fips, ST_Difference(geom, (select ST_Union_Agg(geom) from towns)) as geom
                                                from counties) select name, fips, {box}, {shape} from rest order by name""").fetchall():
        if fips in outside_people:  # Denver and Broomfield are one city each
            add(outside(name), OUTSIDE, name, outside_people[fips], b, geometry)
    return rows, {"type": "FeatureCollection", "features": features}
