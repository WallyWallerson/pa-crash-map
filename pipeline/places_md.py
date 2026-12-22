"""Borders and yearly population for Maryland's 23 counties, Baltimore City, and its cities and towns (U.S. Census Bureau).

Baltimore City is NOT in Baltimore County: it stands next to the counties, like Virginia's cities, and the Census treats it like one.
So "county" in our files means a county or Baltimore City, and the names always say which: "Baltimore County", "Baltimore City".
Counties and Baltimore City alone add up to the state.

The crash data names no town, so build_md.py looks up each map point in the 2020 town borders. Most of Maryland isn't in any city
or town (Columbia and Silver Spring aren't towns with their own government). Those crashes are "Outside a town", one place per
county, like Delaware's. Baltimore County and Howard County have no towns at all, so they have no "Outside a town" either.
"""

import csv
import json
import urllib.request
from pathlib import Path

from pipeline.places import CENSUS, _box, _connect, by_year, download
from pipeline.places_de import OUTSIDE, outside
from pipeline.places_ma import COUNTIES_ZIP, POPULATION

TOWNS_ZIP = "cb_2020_24_place_500k.zip"  # 24 = Maryland
TOWNS_URL = f"https://www2.census.gov/geo/tiger/GENZ2020/shp/{TOWNS_ZIP}"
CITY = "Baltimore City"


def shapes(folder: Path = CENSUS):
    """A database with tables `towns` (name, fips, county, geom) and `counties` (name, fips, geom)."""
    download(folder)
    if not (folder / TOWNS_ZIP).exists():
        print(f"Downloading {TOWNS_URL}")
        urllib.request.urlretrieve(TOWNS_URL, folder / TOWNS_ZIP)
    con = _connect()
    shp = lambda f: f"ST_Read('/vsizip/{(folder / f).as_posix()}/{f.removesuffix('.zip')}.shp')"  # noqa: E731
    con.sql(f"""create table counties as select case COUNTYFP when '510' then '{CITY}' when '005' then 'Baltimore County' else NAME end as name,
                    COUNTYFP as fips, geom from {shp(COUNTIES_ZIP)} where STATEFP = '24'""")
    # "CDP" = a place name the Census uses for its counts, not a city or town with its own government. 04000 = Baltimore
    con.sql(f"""create table towns as select p.NAME as name, p.PLACEFP as fips,
                    arg_max(c.name, ST_Area(ST_Intersection(p.geom, c.geom))) as county, any_value(p.geom) as geom
                from {shp(TOWNS_ZIP)} p join counties c on ST_Intersects(p.geom, c.geom)
                where p.NAMELSAD not like '%CDP' and p.PLACEFP <> '04000' group by all""")
    if twice := con.sql("select name from towns group by 1 having count(*) > 1").fetchall():
        raise SystemExit(f"Two Maryland towns share a name: {twice}. Then a name isn't enough to tell them apart.")
    return con


def locate(con, near: float) -> None:
    """Fills `spot`: for each map point in `words`, whether it fits the crash's county (at most `near` degrees outside it), and its town."""
    con.execute(f"""insert into spot with point as (select distinct lat, lon, county from words where lat is not null and lon is not null),
        checked as (select p.*, ST_Point(lon, lat) as g, ST_Contains(c.geom, ST_Point(lon, lat)) or ST_DWithin(c.geom, ST_Point(lon, lat), {near}) as fits
                    from point p join counties c on c.name = p.county),
        found as (select k.lat, k.lon, k.county, any_value(fits) as fits, min(t.name) as town
                  from checked k left join towns t on ST_Contains(t.geom, k.g) group by all)
        select lat, lon, county, case when fits then 'ok' else 'wrong_place' end,
               case when county <> '{CITY}' then coalesce(town, case when county in (select county from towns) then '{OUTSIDE} (' || county || ')' end) end
        from found""")


def town_places(folder: Path = CENSUS) -> tuple[list[list], dict]:
    """(rows for places.json, towns GeoJSON). The rows have the same columns as Massachusetts' (places_ma.py)."""
    con = shapes(folder)
    people = {}
    with (folder / POPULATION).open(encoding="latin-1") as f:
        for r in csv.DictReader(f):
            if r["STATE"] != "24":
                continue
            if r["SUMLEV"] == "162":  # a whole city or town, in however many counties
                people["town", r["PLACE"]] = by_year(r)
            elif r["SUMLEV"] == "050":
                people["county", r["COUNTY"]] = by_year(r)
            elif r["SUMLEV"] == "157" and r["NAME"].startswith("Balance of"):
                people["outside", r["COUNTY"]] = by_year(r)
    box = "ST_XMin(geom), ST_YMin(geom), ST_XMax(geom), ST_YMax(geom)"
    shape = "ST_AsGeoJSON(ST_ReducePrecision(geom, 0.0001))"
    rows = [["county", name, name, people["county", fips][0], *_box(b), None, people["county", fips]]
            for name, fips, *b in con.sql(f"select name, fips, {box} from counties order by name").fetchall()]
    features = []

    def add(code: str, name: str, county: str, count: list[int], b, geometry: str) -> None:
        rows.append(["town", code, name, count[0], *_box(b), county, count])
        features.append({"type": "Feature", "properties": {"code": code}, "geometry": json.loads(geometry)})

    for name, fips, county, *b, geometry in con.sql(f"select name, fips, county, {box}, {shape} from towns order by name").fetchall():
        add(name, name, county, people["town", fips], b, geometry)
    for name, fips, *b, geometry in con.sql(f"""with rest as (select name, fips, ST_Difference(geom, (select ST_Union_Agg(geom) from towns)) as geom
            from counties where name in (select county from towns)) select name, fips, {box}, {shape} from rest order by name""").fetchall():
        add(outside(name), OUTSIDE, name, people["outside", fips], b, geometry)
    return rows, {"type": "FeatureCollection", "features": features}
