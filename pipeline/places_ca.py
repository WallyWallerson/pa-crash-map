"""Borders and yearly population for California's 58 counties and its cities and towns (U.S. Census Bureau, like the other states).

The crash data names the city of every crash, or says "Unincorporated". Those crashes are "Outside a town", one place per county,
as in Delaware (places_de.py). San Francisco is both a city and a county: its crashes count once for each, and it has no "outside".
The data also lists campuses, parks and airports with their own police as "cities" (OWN_POLICE in build_ca.py): those aren't places here.
"""

import csv
import json
import re
import unicodedata
import urllib.request
from pathlib import Path

from pipeline.places import CENSUS, _box, _connect, by_year, download
from pipeline.places_de import OUTSIDE, outside
from pipeline.places_ma import COUNTIES_ZIP, POPULATION, key

TOWNS_ZIP = "cb_2020_06_place_500k.zip"  # 06 = California
TOWNS_URL = f"https://www2.census.gov/geo/tiger/GENZ2020/shp/{TOWNS_ZIP}"
# The Census' official names -> the names people (and the crash data) use
SHORT = {"San Buenaventura (Ventura)": "Ventura", "El Paso de Robles (Paso Robles)": "Paso Robles", "Industry": "City of Industry",
         "Angels": "Angels Camp"}

# Mountain House became a city in July 2024, after the 2020 borders were drawn. So it still counts as outside a town, and its people too
NEW_CITIES = {"49582": "Mountain House"}


def city_key(name: str) -> str:
    """"La Canada Flintridge" = "La Cañada Flintridge", "Mt. Shasta" = "Mount Shasta", "St. Helena" = "Saint Helena"."""
    name = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode()
    if name == "Carmel":
        name = "Carmel-by-the-Sea"
    return key(re.sub(r"\bSt\.? ", "Saint ", re.sub(r"\bMt\.? ", "Mount ", name)))


def shapes(folder: Path = CENSUS):
    """A database with tables `towns` (name, fips, county, land_km2, geom) and `counties` (name, fips, land_km2, geom)."""
    download(folder)
    if not (folder / TOWNS_ZIP).exists():
        print(f"Downloading {TOWNS_URL}")
        urllib.request.urlretrieve(TOWNS_URL, folder / TOWNS_ZIP)
    con = _connect()
    con.create_function("short", lambda n: SHORT.get(n, n), ["VARCHAR"], "VARCHAR")
    shp = lambda f: f"ST_Read('/vsizip/{(folder / f).as_posix()}/{f.removesuffix('.zip')}.shp')"  # noqa: E731
    con.sql(f"create table counties as select NAME as name, COUNTYFP as fips, ALAND / 1e6 as land_km2, geom from {shp(COUNTIES_ZIP)} where STATEFP = '06'")
    # "CDP" = a place name the Census uses for its counts, not a city or town with its own government
    con.sql(f"""create table towns as select short(p.NAME) as name, p.PLACEFP as fips, arg_max(c.name, ST_Area(ST_Intersection(p.geom, c.geom))) as county,
                    any_value(p.ALAND) / 1e6 as land_km2, any_value(p.geom) as geom
                from {shp(TOWNS_ZIP)} p join counties c on ST_Intersects(p.geom, c.geom) where p.NAMELSAD not like '%CDP' group by all""")
    return con


def population(folder: Path = CENSUS) -> tuple[dict, dict, dict]:
    """(people by county number, by city number, and outside every city by county number), each a list with one count per year."""
    counties, towns, rest = {}, {}, {}
    with (folder / POPULATION).open(encoding="latin-1") as f:
        for r in csv.DictReader(f):
            if r["STATE"] != "06":
                continue
            if r["SUMLEV"] == "162":
                towns[r["PLACE"]] = by_year(r)
            elif r["SUMLEV"] == "050":
                counties[r["COUNTY"]] = by_year(r)
            elif r["SUMLEV"] == "157" and (r["NAME"].startswith("Balance of") or r["PLACE"] in NEW_CITIES):
                rest[r["COUNTY"]] = [a + b for a, b in zip(rest.get(r["COUNTY"], [0] * len(by_year(r))), by_year(r))]
    return counties, towns, rest


def town_places(counts, folder: Path = CENSUS) -> tuple[list[list], dict]:
    """(rows for places.json, towns GeoJSON). The rows have the same columns as Massachusetts' (places_ma.py).
    `counts`: a table with municipality and one column per year of crashes (c2016) and of fatal crashes (f2016). They go into the
    GeoJSON, because the site colors whole towns (decision 92). flat_km2: the land area on the flat web map, as in build_ny.py."""
    con = shapes(folder)
    county_people, town_people, rest_people = population(folder)
    box = "ST_XMin(geom), ST_YMin(geom), ST_XMax(geom), ST_YMax(geom)"
    counties = con.sql(f"select name, fips, {box} from counties order by name").fetchall()
    rows = [["county", name, name, county_people[fips][0], *_box(b), None, county_people[fips]] for name, fips, *b in counties]
    # Alpine, Mariposa and Trinity County have no city at all, so the Census has no "balance" for them: everyone lives outside one
    con.create_function("outside", outside, ["VARCHAR"], "VARCHAR")
    con.sql(f"""create table areas as
        select name as code, name, fips, county, land_km2, geom from towns
        union all
        select outside(name), '{OUTSIDE}', fips, name, land_km2 - coalesce((select sum(land_km2) from towns t where t.county = c.name), 0),
               ST_Difference(geom, (select ST_Union_Agg(geom) from towns)) from counties c where name <> 'San Francisco'""")
    # all areas together, so that neighbors keep sharing one border
    con.sql("""create table simple as with parts as (
                   select unnest(ST_Dump(ST_CoverageSimplify_Agg(geom, 0.0006::double order by code))) as p from areas)
               select p.path[1] as n, ST_Collect(list(p.geom)) as geom from parts group by all""")
    con.register("counts", counts)
    found = con.sql(f"""select a.code, a.name, a.fips, a.county, {box.replace('(geom)', '(a.geom)')}, ST_AsGeoJSON(ST_ReducePrecision(s.geom, 0.0001)),
            round(a.land_km2, 2) as km2, round(a.land_km2 / cos(radians(ST_Y(ST_Centroid(a.geom)))) ** 2, 2) as flat_km2, c.* exclude (municipality)
        from (select *, row_number() over (order by code) as n from areas) a join simple s using (n) left join counts c on c.municipality = a.code
        order by a.name = '{OUTSIDE}', a.code""")
    names, features = found.columns[9:], []
    for code, name, fips, county, *b, shape in [(*r[:8], r[8:]) for r in found.fetchall()]:
        people = (rest_people.get(fips) or county_people[fips]) if name == OUTSIDE else town_people[fips]
        rows.append(["town", code, name, people[0], *_box(b), county, people])
        features.append({"type": "Feature", "properties": {"code": code, "name": name, "county": county, **dict(zip(names, (v or 0 for v in shape[1:])))},
                         "geometry": json.loads(shape[0])})
    return rows, {"type": "FeatureCollection", "features": features}
