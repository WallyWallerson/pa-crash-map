"""Stage MA-3: real borders and yearly population for Massachusetts' 14 counties and 351 cities and towns.

Source: U.S. Census Bureau, like Pennsylvania (pipeline/places.py): public domain, no sign-up.
MassDOT names towns in capitals ("WEST SPRINGFIELD"); the Census writes "West Springfield Town city".
We match them by name, ignoring capitals, punctuation and the type words "city" / "town" / "Town city".
In places.json and towns.geojson a Massachusetts town's "code" is MassDOT's own name, because MassDOT has
no number codes; the "name" shown on the site is the Census spelling ("West Springfield").

Run from the project folder:   python -m pipeline.places_ma   (prints the match report; summaries_ma.py calls it too)
"""

import csv
import json
import re
import urllib.request
from pathlib import Path

import duckdb

from pipeline.places import CENSUS, _box, _connect, by_year, download

TOWNS_ZIP = "cb_2020_25_cousub_500k.zip"  # 25 = Massachusetts
TOWNS_URL = f"https://www2.census.gov/geo/tiger/GENZ2020/shp/{TOWNS_ZIP}"
# These two cover the whole US, so Pennsylvania's list of files to download (places.FILES) has them.
COUNTIES_ZIP = "cb_2020_us_county_500k.zip"
POPULATION = "sub-est2025.csv"
# The only 2 MassDOT names that don't match the Census by spelling. Both towns changed their official names
# (Gay Head became Aquinnah in 1998; Manchester became Manchester-by-the-Sea in 1989) and MassDOT kept the old one.
# The 351st town, Gosnold (the Elizabeth Islands), has no crashes in MassDOT's data.
ALIASES = {"GAY HEAD/AQUINNAH": "Aquinnah", "MANCHESTER": "Manchester-by-the-Sea"}


def plain_name(census_name: str) -> str:
    """'West Springfield Town city' -> 'West Springfield', 'Manchester-by-the-Sea town' -> 'Manchester-by-the-Sea'."""
    return re.sub(r"( Town)? (city|town)$", "", census_name)


def key(name: str) -> str:
    """Spelling-proof key: 'MANCHESTER-BY-THE-SEA' and 'Manchester-by-the-Sea' -> 'manchesterbythesea'."""
    return re.sub(r"[^a-z0-9]", "", name.lower())


def match_towns(massdot: set[str], census: list[tuple[str, str]]) -> dict[str, str]:
    """MassDOT town name -> Census GEOID. `census` rows are (Census name, GEOID). Only exact key matches count."""
    by_key: dict[str, list[str]] = {}
    for name, geoid in census:
        by_key.setdefault(key(plain_name(name)), []).append(geoid)
    found = {}
    for m in massdot:
        same = by_key.get(key(ALIASES.get(m, m)), [])
        if len(same) == 1:
            found[m] = same[0]
    return found


def town_places(massdot_towns: set[str], folder: Path = CENSUS) -> tuple[list[list], dict, list[str]]:
    """Returns (rows for places.json, towns GeoJSON, MassDOT towns with no Census match).
    Rows: [kind, code, name, 2020 population, west, south, east, north, county, [population in each of POP_YEARS]].
    Pennsylvania's rows have no "county": its town codes start with the county code. A Massachusetts town's county
    is MassDOT's county name."""
    download(folder)
    if not (folder / TOWNS_ZIP).exists():
        print(f"Downloading {TOWNS_URL}")
        urllib.request.urlretrieve(TOWNS_URL, folder / TOWNS_ZIP)
    con = _connect()
    shp = lambda f: f"ST_Read('/vsizip/{(folder / f).as_posix()}/{f.removesuffix('.zip')}.shp')"  # noqa: E731
    pop = {}  # (county FIPS, town FIPS or '00000') -> [population in each of POP_YEARS]
    pop_by_name = {}  # (county FIPS, town name key) -> the same
    with (folder / POPULATION).open(encoding="latin-1") as f:  # the Census writes this file in Latin-1
        for r in csv.DictReader(f):
            if r["STATE"] == "25" and r["SUMLEV"] in ("050", "061"):
                pop[(r["COUNTY"], r["COUSUB"])] = pop_by_name[(r["COUNTY"], key(plain_name(r["NAME"])))] = by_year(r)

    counties = con.sql(f"""select NAME, COUNTYFP, ST_XMin(geom), ST_YMin(geom), ST_XMax(geom), ST_YMax(geom)
                           from {shp(COUNTIES_ZIP)} where STATEFP = '25'""").fetchall()
    # county code = MassDOT's county name (capitals), name = Census spelling
    rows = [["county", n.upper(), n, pop[(fp, "00000")][0], *_box(b), None, pop[(fp, "00000")]] for n, fp, *b in counties]
    county_of = {fp: n.upper() for n, fp, *_ in counties}

    towns = con.sql(f"""select GEOID, COUNTYFP, COUSUBFP, NAMELSAD,
                               ST_XMin(geom), ST_YMin(geom), ST_XMax(geom), ST_YMax(geom),
                               ST_AsGeoJSON(ST_ReducePrecision(geom, 0.0001)) as shape
                        from {shp(TOWNS_ZIP)}""").fetchall()
    matched = match_towns(massdot_towns, [(t[3], t[0]) for t in towns])
    by_geoid = {t[0]: t for t in towns}
    features = []
    for code, geoid in sorted(matched.items()):
        _, fp, sub, census_name, *b, shape = by_geoid[geoid]
        # 4 towns (Amesbury, Easthampton, Methuen, Watertown) got new Census codes after 2020 when "Town city"
        # became "city", so the population file only knows them by the new code: fall back to county + name.
        people = pop.get((fp, sub), pop_by_name.get((fp, key(plain_name(census_name)))))
        rows.append(["town", code, plain_name(census_name), people[0] if people else None, *_box(b), county_of[fp], people])
        features.append({"type": "Feature", "properties": {"code": code}, "geometry": json.loads(shape)})
    unmatched = sorted(massdot_towns - set(matched))
    return rows, {"type": "FeatureCollection", "features": features}, unmatched


def main() -> None:
    used = {t for (t,) in duckdb.sql("select distinct municipality from 'data/processed/ma_crashes.parquet'").fetchall()}
    rows, _, unmatched = town_places(used)
    towns = [r for r in rows if r[0] == "town"]
    print(f"Matched {len(towns)} of {len(used)} MassDOT town names to Census towns. Not matched: {unmatched or 'none'}")


if __name__ == "__main__":
    main()
