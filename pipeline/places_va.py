"""Outlines, population and counties for Virginia's 95 counties, 38 independent cities and its towns (U.S. Census Bureau).

In Virginia a city is NOT inside a county: it stands next to the counties, and the Census treats it like one. So "county"
in our files means a county OR an independent city ("Fairfax County", "Fairfax City"), and only towns are
"municipality". A town lies inside its county and its crashes count for both, so the counties and cities alone add up to the
state and no crash counts twice. VDOT adds up its miles driven the same way (miles_va.py).

A few towns lie in two counties. The map location decides there; without one, the county where most of the town's people live.
"""

import csv
import json
import re
import urllib.request
from pathlib import Path

from pipeline.places import CENSUS, _box, _connect, by_year, download
from pipeline.places_ma import COUNTIES_ZIP, POPULATION, key

TOWNS_ZIP = "cb_2020_51_place_500k.zip"  # 51 = Virginia. Its towns are Census "places", not county subdivisions
TOWNS_URL = f"https://www2.census.gov/geo/tiger/GENZ2020/shp/{TOWNS_ZIP}"


def town_key(name: str) -> str:
    """"Town of Charlotte C.H." and the Census' "Charlotte Court House town" -> the same key."""
    name = re.sub(r"( \(town\)| town| town \(pt\.\))$", "", name)
    return key(name.replace("C.H.", "Court House").replace("Saint ", "St. "))


def county_key(name: str) -> str:
    return key(name.replace("&", "and"))


def population(folder: Path = CENSUS) -> tuple[dict[str, list[int]], dict[str, list[int]], dict[str, list[str]]]:
    """(people by county or city, people by town, each town's counties with the most people first), all by key."""
    counties, towns, parts, fips = {}, {}, {}, {}
    with (folder / POPULATION).open(encoding="latin-1") as f:
        for r in csv.DictReader(f):
            if r["STATE"] != "51":
                continue
            if r["SUMLEV"] == "050":
                counties[county_key(r["NAME"])] = by_year(r)
                fips[r["COUNTY"]] = county_key(r["NAME"])
            elif r["SUMLEV"] == "162" and r["NAME"].endswith(" town"):
                towns[town_key(r["NAME"])] = by_year(r)
            elif r["SUMLEV"] == "157" and re.search(r" town( \(pt\.\))?$", r["NAME"]):
                parts.setdefault(town_key(r["NAME"]), []).append((int(r["ESTIMATESBASE2020"]), r["COUNTY"]))
    return counties, towns, {t: [fips[c] for _, c in sorted(p, reverse=True)] for t, p in parts.items()}


def open_shapes(folder: Path = CENSUS):
    """A database with Virginia's outlines: `county_shapes` and `town_shapes` (key, geom)."""
    download(folder)
    if not (folder / TOWNS_ZIP).exists():
        print(f"Downloading {TOWNS_URL}")
        urllib.request.urlretrieve(TOWNS_URL, folder / TOWNS_ZIP)
    con = _connect()
    con.create_function("county_key", county_key, ["VARCHAR"], "VARCHAR")
    con.create_function("town_key", town_key, ["VARCHAR"], "VARCHAR")
    shp = lambda f: f"ST_Read('/vsizip/{(folder / f).as_posix()}/{f.removesuffix('.zip')}.shp')"  # noqa: E731
    con.sql(f"create table county_shapes as select county_key(NAMELSAD) as key, geom from {shp(COUNTIES_ZIP)} where STATEFP = '51'")
    con.sql(f"create table town_shapes as select town_key(NAMELSAD) as key, geom from {shp(TOWNS_ZIP)} where NAMELSAD like '% town'")
    return con


def town_places(counties: list[str], towns: list[str], folder: Path = CENSUS) -> tuple[list[list], dict]:
    """(rows for places.json, towns GeoJSON) for these names. The rows have the same columns as Massachusetts'."""
    con = open_shapes(folder)
    county_people, town_people, inside = population(folder)
    box = "ST_XMin(geom), ST_YMin(geom), ST_XMax(geom), ST_YMax(geom)"
    county_box = {k: b for k, *b in con.sql(f"select key, {box} from county_shapes").fetchall()}
    town_shape = {k: (b, shape) for k, shape, *b in con.sql(
        f"select key, ST_AsGeoJSON(ST_ReducePrecision(geom, 0.0001)), {box} from town_shapes").fetchall()}
    name_of = {county_key(c): c for c in counties}
    rows = [["county", c, c, county_people[county_key(c)][0], *_box(county_box[county_key(c)]), None, county_people[county_key(c)]]
            for c in sorted(counties)]
    features = []
    for town in sorted(towns):
        k = town_key(town)
        b, shape = town_shape[k]
        rows.append(["town", town, town, town_people[k][0], *_box(b), name_of[inside[k][0]], town_people[k]])
        features.append({"type": "Feature", "properties": {"code": town}, "geometry": json.loads(shape)})
    return rows, {"type": "FeatureCollection", "features": features}


def vdot_key(name: str) -> str:
    """VDOT's "City of Fairfax" -> the key of "Fairfax City"."""
    return county_key(f"{name.removeprefix('City of ')} City" if name.startswith("City of ") else name)
