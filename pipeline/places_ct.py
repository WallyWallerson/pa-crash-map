"""Borders, counties and yearly population for Connecticut's 169 towns (U.S. Census Bureau, like the other states).

The crash data has no county. The Census replaced Connecticut's 8 counties with "planning regions" in its newer files,
but its 2020 borders still have the counties, so we use those: each town's 2020 county, and a county's population is its
towns' added up. A town's "code" is its name in the crash data ("West Hartford").
"""

import csv
import json
import urllib.request
from pathlib import Path

from pipeline.places import CENSUS, _box, _connect, by_year, download
from pipeline.places_ma import COUNTIES_ZIP, POPULATION, key, plain_name

TOWNS_ZIP = "cb_2020_09_cousub_500k.zip"  # 09 = Connecticut
TOWNS_URL = f"https://www2.census.gov/geo/tiger/GENZ2020/shp/{TOWNS_ZIP}"


def town_places(folder: Path = CENSUS) -> tuple[list[list], dict]:
    """(rows for places.json, towns GeoJSON). The rows have the same columns as Massachusetts' (places_ma.py)."""
    download(folder)
    if not (folder / TOWNS_ZIP).exists():
        print(f"Downloading {TOWNS_URL}")
        urllib.request.urlretrieve(TOWNS_URL, folder / TOWNS_ZIP)
    people = {}  # town name key -> [population in each of places.POP_YEARS]; town names don't repeat in Connecticut
    with (folder / POPULATION).open(encoding="latin-1") as f:
        for r in csv.DictReader(f):
            if r["STATE"] == "09" and r["SUMLEV"] == "061":
                people[key(plain_name(r["NAME"]))] = by_year(r)
    con = _connect()
    shp = lambda f: f"ST_Read('/vsizip/{(folder / f).as_posix()}/{f.removesuffix('.zip')}.shp')"  # noqa: E731
    box = "ST_XMin(geom), ST_YMin(geom), ST_XMax(geom), ST_YMax(geom)"
    towns = con.sql(f"""select NAME, COUNTYFP, {box}, ST_AsGeoJSON(ST_ReducePrecision(geom, 0.0001))
                        from {shp(TOWNS_ZIP)} where COUSUBFP <> '00000' order by NAME""").fetchall()
    counties = con.sql(f"select COUNTYFP, NAME, {box} from {shp(COUNTIES_ZIP)} where STATEFP = '09' order by NAME").fetchall()
    county_of = {fp: name for fp, name, *_ in counties}
    rows = []
    for fp, name, *b in counties:
        total = [sum(year) for year in zip(*(people[key(t[0])] for t in towns if t[1] == fp))]
        rows.append(["county", name, name, total[0], *_box(b), None, total])
    features = []
    for name, fp, *b, shape in towns:
        rows.append(["town", name, name, people[key(name)][0], *_box(b), county_of[fp], people[key(name)]])
        features.append({"type": "Feature", "properties": {"code": name}, "geometry": json.loads(shape)})
    return rows, {"type": "FeatureCollection", "features": features}
