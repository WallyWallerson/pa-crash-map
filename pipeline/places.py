"""Stage 6: real borders and 2020 population for Pennsylvania's counties and towns.

Source: U.S. Census Bureau (public domain, no sign-up). We use the Census, not PennDOT's PASDA borders,
because PASDA's terms make every user promise to defend the state against lawsuits (decision 47).
The Census uses its own town codes, so towns are matched to PennDOT's codes by county + name.

Writes:
- web/public/data/towns.geojson: each town's outline (for the town report card)
- places.json gets population (the 2020 count, then each year's estimate: POP_YEARS) and real bounding boxes
  (written by summaries.py using town_places())

Run from the project folder:   python -m pipeline.places   (prints the match report; summaries.py calls it too)
"""

import csv
import json
import re
import urllib.request
from pathlib import Path

import duckdb

from pipeline import codes

CENSUS = Path("data/raw/census")
BASE = "https://www2.census.gov"
FILES = {
    # 2020 outlines, simplified by the Census for maps at 1:500,000 scale (small files, accurate enough)
    "cb_2020_42_cousub_500k.zip": f"{BASE}/geo/tiger/GENZ2020/shp/cb_2020_42_cousub_500k.zip",
    "cb_2020_us_county_500k.zip": f"{BASE}/geo/tiger/GENZ2020/shp/cb_2020_us_county_500k.zip",
    # population: ESTIMATESBASE2020 is the April 2020 census count, adjusted for later border fixes;
    # POPESTIMATE2021-2025 are the Census estimates for July of each year (Stage 11, for crash rates)
    "sub-est2025.csv": f"{BASE}/programs-surveys/popest/datasets/2020-2025/cities/totals/sub-est2025.csv",
}
POP_YEARS = range(2020, 2026)  # population by year: the 2020 count, then the 2021-2025 estimates
# Towns whose Census code changed after the 2020 borders were drawn: (county, 2020 code) -> code in sub-est2025.csv.
# The 2025 file calls them "municipality" instead of "township" (checked against sub-est2024.csv, Dec 2026).
NEW_CODES = {
    ("003", "51696"): "51794",  # Mount Lebanon, Allegheny County
    ("003", "59032"): "59040",  # Penn Hills, Allegheny County
}
TYPES = ["township", "borough", "city", "town", "municipality"]


def download(folder: Path = CENSUS) -> None:
    """Download the 3 Census files we need (about 21 MB), skipping any we already have."""
    folder.mkdir(parents=True, exist_ok=True)
    for name, url in FILES.items():
        if not (folder / name).exists():
            print(f"Downloading {url}")
            urllib.request.urlretrieve(url, folder / name)


def by_year(row: dict) -> list[int]:
    """One place's population in each of POP_YEARS, from its row of the Census file."""
    return [int(row["ESTIMATESBASE2020"])] + [int(row[f"POPESTIMATE{y}"]) for y in POP_YEARS[1:]]


def split_name(name: str) -> tuple[str, str | None]:
    """'Mt. Joy Township' -> ('mountjoy', 'township'). Spaces, punctuation and '-boro'/'-borough' are ignored,
    because PennDOT and the Census spell some names differently (Black Lick / Blacklick, Edinboro / EdinBorough)."""
    s = name.lower().replace("&", "and").replace("mt.", "mount").replace("st.", "saint").replace("ft.", "fort")
    s = re.sub(r"\(.*?\)", "", s).replace("town of ", "").replace("municipality of ", "")
    words = re.sub(r"[^a-z0-9 ]", " ", s).split()
    kind = words.pop() if len(words) > 1 and words[-1] in TYPES else None
    return "".join(words).replace("borough", "boro"), kind


def match_towns(penndot: dict[int, str], census: list[tuple[str, str, str]]) -> dict[int, str]:
    """PennDOT town code -> Census GEOID. `census` rows are (county name, town name, GEOID).
    A town matches when its county is the same and its name is the same, ignoring the type word
    ('Oil City' = 'Oil City city'); the type only breaks ties (Milford Borough vs Milford Township)."""
    by_county: dict[str, list[tuple[str, str | None, str]]] = {}
    for county, name, geoid in census:
        by_county.setdefault(county, []).append((*split_name(name), geoid))
    found = {}
    for code, name in penndot.items():
        base, kind = split_name(name)
        towns = by_county.get(codes.COUNTY.get(code // 1000, ""), [])
        # 'Oil City' -> base 'oil', but the Census 'Oil City city' -> 'oilcity': try both
        same = [t for t in towns if t[0] in (base, base + (kind or ""))]
        exact = [t for t in same if t[1] == kind]
        pick = exact if len(exact) == 1 else same if len(same) == 1 else []
        if pick:
            found[code] = pick[0][2]
    return found


def _connect() -> duckdb.DuckDBPyConnection:
    con = duckdb.connect()
    con.install_extension("spatial")  # DuckDB's map-shapes add-on; downloads once (~20 MB) from duckdb.org
    con.load_extension("spatial")
    return con


def town_places(folder: Path = CENSUS) -> tuple[list[list], dict]:
    """Returns (rows for places.json, towns GeoJSON).
    Rows: [kind, code, name, 2020 population, west, south, east, north, [population in each of POP_YEARS]]."""
    download(folder)
    con = _connect()
    shp = lambda f: f"ST_Read('/vsizip/{(folder / f).as_posix()}/{f.removesuffix('.zip')}.shp')"
    pop = {}  # (county FIPS, town FIPS or '00000') -> [population in each of POP_YEARS]
    with (folder / "sub-est2025.csv").open(encoding="latin-1") as f:  # the Census writes this file in Latin-1
        for r in csv.DictReader(f):
            if r["STATE"] == "42" and r["SUMLEV"] in ("050", "061"):
                pop[(r["COUNTY"], r["COUSUB"])] = by_year(r)

    counties = con.sql(f"""select NAME, COUNTYFP, ST_XMin(geom), ST_YMin(geom), ST_XMax(geom), ST_YMax(geom)
                           from {shp('cb_2020_us_county_500k.zip')} where STATEFP = '42'""").fetchall()
    county_code = {name: code for code, name in codes.COUNTY.items()}
    rows = [["county", county_code[n], n, pop[(fp, "00000")][0], *_box(b), pop[(fp, "00000")]] for n, fp, *b in counties]
    fips_name = {fp: n for n, fp, *_ in counties}

    towns = con.sql(f"""select GEOID, COUNTYFP, COUSUBFP, NAMELSAD,
                               ST_XMin(geom), ST_YMin(geom), ST_XMax(geom), ST_YMax(geom),
                               ST_AsGeoJSON(ST_ReducePrecision(geom, 0.0001)) as shape
                        from {shp('cb_2020_42_cousub_500k.zip')}""").fetchall()
    matched = match_towns(codes.MUNICIPALITY, [(fips_name[t[1]], t[3], t[0]) for t in towns])
    by_geoid = {t[0]: t for t in towns}
    features = []
    for code, geoid in sorted(matched.items()):
        _, fp, sub, census_name, *b, shape = by_geoid[geoid]
        name = codes.MUNICIPALITY[code]
        if re.search(r"[a-z]Borough Borough$", name):  # PennDOT's dictionary says "EdinBorough Borough": use the Census spelling
            name = census_name[: -len(" borough")] + " Borough"
        # Philadelphia is a city AND a county, so the Census only counts its people as the county
        sub = NEW_CODES.get((fp, sub), sub)
        people = pop.get((fp, sub), pop[(fp, "00000")] if census_name == "Philadelphia city" else None)
        rows.append(["town", code, name, people[0] if people else None, *_box(b), people])
        features.append({"type": "Feature", "properties": {"code": code}, "geometry": json.loads(shape)})
    return rows, {"type": "FeatureCollection", "features": features}


def _box(b) -> list[float]:
    return [round(x, 4) for x in b]


def main() -> None:
    rows, _ = town_places()
    towns = {r[1] for r in rows if r[0] == "town"}
    with_crashes = {c for (c,) in duckdb.sql("select distinct municipality from 'data/processed/crashes.parquet'").fetchall()}
    missing = sorted(c for c in with_crashes - towns if c is not None)
    print(f"Matched {len(towns)} of {len(codes.MUNICIPALITY)} PennDOT town codes to Census towns.")
    print(f"Town codes that have crashes but no Census match: {[(c, codes.MUNICIPALITY.get(c)) for c in missing]}")


if __name__ == "__main__":
    main()
