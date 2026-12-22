"""Borders, counties and yearly population for Vermont's cities, towns and gores (U.S. Census Bureau, like the other states).

The crash data names the city or town but no county. Two places can share a name: the crash data then says "Barre City" and
"Barre Town", and so do we. The first two digits of Vermont's own town code are the county's number in alphabetical order, so the
county from the Census borders is checked against it.
Essex Junction became a city of its own in July 2022. Before that its crashes were part of Essex, and the crash data rarely names
it since, so both are one place here, "Essex", with both populations added up.
"""

import csv
import json
import urllib.request
from pathlib import Path

from pipeline.places import CENSUS, _box, _connect, by_year, download
from pipeline.places_ma import COUNTIES_ZIP, POPULATION, key

TOWNS_ZIP = "cb_2020_50_cousub_500k.zip"  # 50 = Vermont
TOWNS_URL = f"https://www2.census.gov/geo/tiger/GENZ2020/shp/{TOWNS_ZIP}"
COUNTIES = ["Addison", "Bennington", "Caledonia", "Chittenden", "Essex", "Franklin", "Grand Isle", "Lamoille", "Orange", "Orleans",
            "Rutland", "Washington", "Windham", "Windsor"]  # county 01 to 14 in Vermont's town codes
# Vermont's spelling -> the Census'. "Alburg" became Alburgh in 2006.
ALIASES = {"Alburg": "Alburgh", "Enosburg": "Enosburgh", "Essex Junction": "Essex", "Isle Lamotte": "Isle La Motte", "Mt. Holly": "Mount Holly",
           "Mt. Tabor": "Mount Tabor", "Winooski City": "Winooski"}


def shapes(folder: Path = CENSUS):
    """A database with tables `towns` (name, fips, county, geom) and `counties` (name, fips, geom). Names as the site shows them."""
    download(folder)
    if not (folder / TOWNS_ZIP).exists():
        print(f"Downloading {TOWNS_URL}")
        urllib.request.urlretrieve(TOWNS_URL, folder / TOWNS_ZIP)
    con = _connect()
    shp = lambda f: f"ST_Read('/vsizip/{(folder / f).as_posix()}/{f.removesuffix('.zip')}.shp')"  # noqa: E731
    con.sql(f"create table counties as select NAME as name, COUNTYFP as fips, geom from {shp(COUNTIES_ZIP)} where STATEFP = '50'")
    con.sql(f"""create table towns as select case when regexp_matches(t.NAMELSAD, ' (gore|grant)$') then t.NAME || ' ' || upper(t.NAMELSAD[len(t.NAME) + 2]) || t.NAMELSAD[len(t.NAME) + 3:]
                        when count(*) over (partition by t.NAME) > 1 then t.NAME || if(t.NAMELSAD like '% city', ' City', ' Town') else t.NAME end as name,
                    t.COUSUBFP as fips, c.name as county, t.geom as geom
                from {shp(TOWNS_ZIP)} t join counties c on c.fips = t.COUNTYFP where t.COUSUBFP <> '00000'""")
    return con


def match(con, used: list[tuple[str, str]]) -> dict[str, tuple[str, str]]:
    """{the crash data's town: (our name, county)}. `used`: every (town, town code) in the crash data. Stops if one doesn't fit."""
    census = {key(name): (name, county) for name, county in con.sql("select name, county from towns").fetchall()}
    found = {}
    for town, code in used:
        place = census.get(key(ALIASES.get(town, town)))
        if place is None or place[1] != COUNTIES[int(code.zfill(4)[:2]) - 1]:
            raise SystemExit(f"Vermont town {town!r} (code {code}) isn't in the Census borders, or in another county there: {place}")
        found[town] = place
    return found


def town_places(folder: Path = CENSUS) -> tuple[list[list], dict]:
    """(rows for places.json, towns GeoJSON). The rows have the same columns as Connecticut's (places_ct.py)."""
    con = shapes(folder)
    people = {}  # (county or town) Census code -> [population in each of places.POP_YEARS]
    with (folder / POPULATION).open(encoding="latin-1") as f:
        for r in csv.DictReader(f):
            if r["STATE"] == "50" and r["SUMLEV"] in ("050", "061"):
                people[r["COUNTY"] if r["SUMLEV"] == "050" else r["COUSUB"]] = by_year(r)
    people["24175"] = [a + b for a, b in zip(people["24175"], people["24400"])]  # Essex + Essex Junction
    box = "ST_XMin(geom), ST_YMin(geom), ST_XMax(geom), ST_YMax(geom)"
    rows = [["county", name, name, people[fips][0], *_box(b), None, people[fips]]
            for name, fips, *b in con.sql(f"select name, fips, {box} from counties order by name").fetchall()]
    features = []
    for name, fips, county, *b, shape in con.sql(f"""select name, fips, county, {box}, ST_AsGeoJSON(ST_ReducePrecision(geom, 0.0001))
                                                     from towns order by name""").fetchall():
        rows.append(["town", name, name, people[fips][0], *_box(b), county, people[fips]])
        features.append({"type": "Feature", "properties": {"code": name}, "geometry": json.loads(shape)})
    return rows, {"type": "FeatureCollection", "features": features}
