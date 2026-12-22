"""Outlines, population and names for Maine's 16 counties and its cities, towns, plantations and unorganized areas (U.S. Census Bureau).

Nearly half of Maine has no town government. MaineDOT names each small township there ("T2 R8 NWP"), but the Census only
counts people in larger groups of them, which it calls "unorganized territories" ("East Central Penobscot UT"). So a
crash in such a township counts for the Census area it lies in, and the site says "(unorganized)" behind the name. MaineDOT's
name is matched first; a name the Census doesn't have goes to the area where most of that township's crashes happened.
"""

import csv
import json
import re
import urllib.request
from pathlib import Path

from pipeline.places import CENSUS, _box, _connect, by_year, download
from pipeline.places_ma import COUNTIES_ZIP, POPULATION, key

TOWNS_ZIP = "cb_2020_23_cousub_500k.zip"  # 23 = Maine
TOWNS_URL = f"https://www2.census.gov/geo/tiger/GENZ2020/shp/{TOWNS_ZIP}"

# Plantations that gave up their local government after the 2020 outlines were drawn: their number in the newer population file.
# Magalloway isn't in that file on its own any more, so it has no population and no rate.
NEW_CODES = {("029", "13610"): "13612", ("019", "18580"): "18582"}  # Codyville, Drew
NO_COUNT = {("017", "42835")}


def place_name(census_name: str) -> str:
    """The Census' name -> ours: "Bangor city" -> "Bangor", "Rangeley plantation" -> "Rangeley Plantation",
    "Central Hancock UT" -> "Central Hancock (unorganized)"."""
    if census_name.endswith(" UT"):
        return census_name[:-3] + " (unorganized)"
    if census_name.endswith((" plantation", " gore")):  # a town can have the same name (Rangeley, Lincoln)
        name, kind = census_name.rsplit(" ", 1)
        return f"{name} {kind.capitalize()}"
    return re.sub(r" (city|town)$", "", census_name)


def town_key(name: str) -> str:
    """MaineDOT's "Rangeley Plt" and "Saint Agatha" -> the key of our "Rangeley Plantation" and "St. Agatha"."""
    return key(re.sub(r"^Saint ", "St. ", re.sub(r" Plt$", " Plantation", name)))


def open_shapes(folder: Path = CENSUS):
    """A database with Maine's outlines: `county_shapes` (fp, name, geom) and `town_shapes` (fp, sub, name, geom)."""
    download(folder)
    if not (folder / TOWNS_ZIP).exists():
        print(f"Downloading {TOWNS_URL}")
        urllib.request.urlretrieve(TOWNS_URL, folder / TOWNS_ZIP)
    con = _connect()
    con.create_function("place_name", place_name, ["VARCHAR"], "VARCHAR")
    shp = lambda f: f"ST_Read('/vsizip/{(folder / f).as_posix()}/{f.removesuffix('.zip')}.shp')"  # noqa: E731
    con.sql(f"create table county_shapes as select COUNTYFP as fp, NAME as name, geom from {shp(COUNTIES_ZIP)} where STATEFP = '23'")
    con.sql(f"""create table town_shapes as select COUNTYFP as fp, COUSUBFP as sub, place_name(NAMELSAD) as name, geom
                from {shp(TOWNS_ZIP)} where COUSUBFP <> '00000'""")
    return con


def match_towns(towns: list[tuple[str, str]], points, folder: Path = CENSUS) -> dict[tuple[str, str], str]:
    """(county number "019", MaineDOT town) -> our town name. `points`: a table with fp, town, lon and lat of the crashes."""
    con = open_shapes(folder)
    by_name = {(fp, town_key(name)): name for fp, name in con.sql("select fp, name from town_shapes").fetchall()}
    found = {t: by_name[(t[0], town_key(t[1]))] for t in towns if (t[0], town_key(t[1])) in by_name}
    con.register("points", points)
    # Only areas of the same county: a road along a county line can put a point just across it
    most = con.sql("""select p.fp, p.town, t.name, count(*) from points p join town_shapes t on p.fp = t.fp and ST_Contains(t.geom, ST_Point(p.lon, p.lat))
                      group by all order by count(*), t.name""").fetchall()  # the biggest comes last, so it stays
    return {(fp, town): name for fp, town, name, _ in most if (fp, town) not in found} | found


def town_places(used: set[tuple[str, str]], folder: Path = CENSUS) -> tuple[list[list], dict]:
    """(rows for places.json, towns GeoJSON) for the (county, town) pairs that have crashes. The rows have the same columns as
    Massachusetts'. The county counts: the Penobscot reservation also has a tiny piece in Aroostook County."""
    con = open_shapes(folder)
    people = {}
    with (folder / POPULATION).open(encoding="latin-1") as f:
        for r in csv.DictReader(f):
            if r["STATE"] == "23" and r["SUMLEV"] in ("050", "061"):
                people[(r["COUNTY"], "" if r["SUMLEV"] == "050" else r["COUSUB"])] = by_year(r)
    box = "ST_XMin(geom), ST_YMin(geom), ST_XMax(geom), ST_YMax(geom)"
    counties = con.sql(f"select fp, name, {box} from county_shapes order by name").fetchall()
    county_of = {fp: name for fp, name, *_ in counties}
    rows = [["county", name, name, people[(fp, "")][0], *_box(b), None, people[(fp, "")]] for fp, name, *b in counties]
    features = []
    for fp, sub, name, *b, shape in con.sql(f"""select fp, sub, name, {box}, ST_AsGeoJSON(ST_ReducePrecision(geom, 0.0001))
                                               from town_shapes order by name, fp""").fetchall():
        if (county_of[fp], name) not in used:
            continue
        counted = None if (fp, sub) in NO_COUNT else people[(fp, NEW_CODES.get((fp, sub), sub))]
        rows.append(["town", name, name, counted[0] if counted else None, *_box(b), county_of[fp], counted])
        features.append({"type": "Feature", "properties": {"code": name}, "geometry": json.loads(shape)})
    names = [r[1] for r in rows if r[0] == "town"]
    if len(names) != len(set(names)) or set(names) != {t for _, t in used}:
        raise SystemExit(f"Maine towns that repeat or have no outline: {sorted({n for n in names if names.count(n) > 1} | ({t for _, t in used} - set(names)))}")
    return rows, {"type": "FeatureCollection", "features": features}
