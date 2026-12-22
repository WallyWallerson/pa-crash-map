"""Borders, yearly population and names for Colorado's 64 counties and its cities and towns (U.S. Census Bureau, like the other states).

CDOT names each crash's county and, inside a city or town, the city. Everything else is "Outside a town", one place per county, like
Delaware (places_de.py). So are names that aren't a city or town of their own: Highlands Ranch, Pueblo West, Security.

Denver and Broomfield are a city and a county at once. They count once, as a county ("Denver, City and County"), and aren't in the list
of towns. towns.geojson has their shapes too, because the map can color whole towns (docs/co/DATA_NOTES.md).
"""

import csv
import re
from functools import cache
from pathlib import Path

from pipeline import places_de
from pipeline.places import CENSUS, by_year
from pipeline.places_ma import POPULATION, key
from pipeline.places_de import OUTSIDE, outside

BOTH = ("Denver", "Broomfield")
# the Census' name -> the one people use
RENAME = {"Raymer (New Raymer)": "New Raymer", "City of Creede": "Creede"}
ALIASES = {"MT CRESTED BUTTE": "Mount Crested Butte", "SAW PIT": "Sawpit", "RAYMER": "New Raymer", "GRAND VALLEY (PARACH": "Parachute"}
NEW_CODES = {"12910": "12900"}  # Central City has another number in the population file
GONE = "07571"  # Bonanza isn't a town any more in the newest population file: its land counts as outside
KEYSTONE = "40550"  # a town since 2024, after the 2020 borders were drawn: its people count as outside a town, like its crashes


@cache
def _lists(folder: Path) -> tuple[dict[str, str], dict[str, str]]:
    con = places_de.shapes(folder, "08")
    listed = lambda table: {key(RENAME.get(n, n).replace("ñ", "n")): RENAME.get(n, n)  # noqa: E731
                            for n, fips in con.sql(f"select name, fips from {table}").fetchall() if fips != GONE}
    return listed("counties"), listed("towns")


def names(county: str | None, city: str | None, folder: Path = CENSUS) -> tuple[str | None, str | None]:
    """CDOT's (county, city) -> (our county, our town). ("DENVER", "DENVER") -> ("Denver", None): its county says it all."""
    counties, towns = _lists(folder)
    town = towns.get(key(ALIASES.get(city, city))) if city else None
    if town in BOTH:
        return town, None  # 640 crashes name one of these two cities and a county next to it: they count for the city
    if county is None:
        return None, town
    if key(county) not in counties:
        raise SystemExit(f"Colorado has no county called {county}.")
    ours = counties[key(county)]
    return ours, town or (None if ours in BOTH else outside(ours))


def town_places(folder: Path = CENSUS) -> tuple[list[list], dict]:
    """(rows for places.json, towns GeoJSON), the same shape as the other states'."""
    with (folder / POPULATION).open(encoding="latin-1") as f:
        keystone = next(by_year(r) for r in csv.DictReader(f) if r["STATE"] == "08" and r["SUMLEV"] == "162" and r["PLACE"] == KEYSTONE)
    rows, towns = places_de.town_places(folder, "08", NEW_CODES, {GONE})
    kept = []
    for row in rows:
        kind, code = row[0], row[1]
        if kind == "town" and code in BOTH:
            continue
        if kind == "county" and code in BOTH:
            row[2] = f"{code}, City and County"
        if code == outside("Summit"):
            row[9] = [a + b for a, b in zip(row[9], keystone)]
            row[3] = row[9][0]
        row[1], row[2] = RENAME.get(code, code), re.sub(r"^City of |^Raymer \(|\)$", "", row[2])
        kept.append(row)
    for feature in towns["features"]:
        feature["properties"]["code"] = RENAME.get(feature["properties"]["code"], feature["properties"]["code"])
    return kept, towns
