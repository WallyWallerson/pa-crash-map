"""Outlines, population and counties for Oregon's 36 counties and its cities (U.S. Census Bureau, like the other states).

A crash outside every city has only a county, so the cities don't add up to the state. A city can lie in two or three counties
(Portland, Salem): its crashes count for the county ODOT wrote down, and the city is listed under the one where most of its people live.
"""

import csv
import json
import urllib.request
from pathlib import Path

from pipeline.places import CENSUS, _box, _connect, by_year, download
from pipeline.places_ma import COUNTIES_ZIP, POPULATION, key

CITIES_ZIP = "cb_2020_41_place_500k.zip"  # 41 = Oregon. Its cities are Census "places", not county subdivisions
CITIES_URL = f"https://www2.census.gov/geo/tiger/GENZ2020/shp/{CITIES_ZIP}"


def city_key(name: str) -> str:
    """ODOT's "Mt. Angel" and "St. Helens", and the Census' "Mount Angel city" and "St. Helens city" -> the same keys."""
    return key(name.replace("Mt. ", "Mount ").removesuffix(" (pt.)").removesuffix(" city").removesuffix(" town"))


def population(folder: Path = CENSUS) -> tuple[dict[str, list[int]], dict[str, list[int]], dict[str, str]]:
    """(people by county, people by city, the county where most of each city's people live), all by key."""
    counties, cities, parts, names = {}, {}, {}, {}
    with (folder / POPULATION).open(encoding="latin-1") as f:
        for r in csv.DictReader(f):
            if r["STATE"] != "41":
                continue
            if r["SUMLEV"] == "050":
                names[r["COUNTY"]] = r["NAME"].removesuffix(" County")
                counties[key(names[r["COUNTY"]])] = by_year(r)
            elif r["SUMLEV"] == "162":
                cities[city_key(r["NAME"])] = by_year(r)
            elif r["SUMLEV"] == "157" and not r["NAME"].startswith("Balance of"):
                parts.setdefault(city_key(r["NAME"]), []).append((int(r["ESTIMATESBASE2020"]), names[r["COUNTY"]]))
    return counties, cities, {c: max(p)[1] for c, p in parts.items()}


def shapes(folder: Path = CENSUS):
    """A database with Oregon's outlines: `counties` and `cities` (key, geom)."""
    download(folder)
    if not (folder / CITIES_ZIP).exists():
        print(f"Downloading {CITIES_URL}")
        urllib.request.urlretrieve(CITIES_URL, folder / CITIES_ZIP)
    con = _connect()
    con.create_function("key", key, ["VARCHAR"], "VARCHAR")
    con.create_function("city_key", city_key, ["VARCHAR"], "VARCHAR")
    shp = lambda f: f"ST_Read('/vsizip/{(folder / f).as_posix()}/{f.removesuffix('.zip')}.shp')"  # noqa: E731
    con.sql(f"create table counties as select key(NAME) as key, geom from {shp(COUNTIES_ZIP)} where STATEFP = '41'")
    con.sql(f"create table cities as select city_key(NAMELSAD) as key, geom from {shp(CITIES_ZIP)} where NAMELSAD similar to '.* (city|town)'")
    return con


def town_places(counties: list[str], cities: list[str], folder: Path = CENSUS) -> tuple[list[list], dict]:
    """(rows for places.json, towns GeoJSON) for these names. The rows have the same columns as Virginia's."""
    con = shapes(folder)
    county_people, city_people, inside = population(folder)
    box = "ST_XMin(geom), ST_YMin(geom), ST_XMax(geom), ST_YMax(geom)"
    county_box = {k: b for k, *b in con.sql(f"select key, {box} from counties").fetchall()}
    city_shape = {k: (b, shape) for k, shape, *b in con.sql(f"select key, ST_AsGeoJSON(ST_ReducePrecision(geom, 0.0001)), {box} from cities").fetchall()}
    if odd := [c for c in counties if key(c) not in county_people] + [c for c in cities if city_key(c) not in city_people or city_key(c) not in city_shape]:
        raise SystemExit(f"Oregon places with no Census match: {odd}")
    rows = [["county", c, c, county_people[key(c)][0], *_box(county_box[key(c)]), None, county_people[key(c)]] for c in sorted(counties)]
    features = []
    for city in sorted(cities):
        k = city_key(city)
        b, shape = city_shape[k]
        rows.append(["town", city, city, city_people[k][0], *_box(b), inside[k], city_people[k]])
        features.append({"type": "Feature", "properties": {"code": city}, "geometry": json.loads(shape)})
    return rows, {"type": "FeatureCollection", "features": features}
