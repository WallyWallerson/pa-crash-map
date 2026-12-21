"""New York's files for the all-states map: shaded towns in web/public/data/ny/ and crash dots in web/public/tiles/ny/.

Run from the project folder:   python -m pipeline.build_ny        (after python -m pipeline.download_ny)

New York State doesn't publish where each crash happened, only its town, so New York has no hexagons (decision 92):
- towns.geojson: every town, with its land area and its crashes and fatal crashes each year (NYS DMV).
- hexcuts.json: the other states' hexagons that stick out over New York, cut at the border, so no color lies on another.
- tiles/ny/<year>.pmtiles: the crashes that do have a public map point: New York City's (NYPD), and deadly crashes in
  the rest of the state (U.S. NHTSA). The site says that other New York crashes have no dot.
The DMV and the NYPD count differently, so the city's dots don't add up to the DMV's totals.
"""

import json
import re
import urllib.request
from datetime import date
from pathlib import Path

import duckdb

from pipeline.hexgrid import HEX_SIZES, boundary
from pipeline.places import CENSUS, _connect
from pipeline.places_ma import key as plain_key
from pipeline.summaries import _table, _write
from pipeline.tiles import build_tiles, tippecanoe_command

RAW = Path("data/raw/ny")
WEB_DATA = Path("web/public/data/ny")
NEIGHBORS = [Path("web/public/data"), Path("web/public/data/ct"), Path("web/public/data/ma")]  # states with hexagons; run their summaries first
TILES = Path("web/public/tiles/ny")
POINTS = Path("data/processed/points_ny")
SHAPES = "https://www2.census.gov/geo/tiger/GENZ2020/shp/"
TOWNS, VILLAGES = "cb_2020_36_cousub_500k", "cb_2020_36_place_500k"  # 36 = New York
# The city's five boroughs are whole counties, and the DMV writes the county's name as the town.
BOROUGHS = {"NEW YORK": "Manhattan", "KINGS": "Brooklyn", "QUEENS": "Queens", "BRONX": "Bronx", "RICHMOND": "Staten Island"}
CITY_COUNTIES = ("5", "47", "61", "81", "85")  # the same five, as Census county numbers in the federal data
# DMV spellings that differ from the Census by a letter or two, checked by hand (same county).
SPELLING = {"PLATTSBURG": "Plattsburgh", "FALLSBURGH": "Fallsburg", "RYE BROOKE": "Rye Brook", "PHILLIPSTOWN": "Philipstown",
            "WAPPINGER FALLS": "Wappingers Falls", "MIDDLEBURG": "Middleburgh", "PRATTSBURG": "Prattsburgh",
            "PETERSBURG": "Petersburgh", "NISSEQUOQUE": "Nissequogue", "SLYVAN BEACH": "Sylvan Beach"}


def key(name: str) -> str:
    """Spelling-proof: 'MT. MORRIS' = 'Mount Morris', 'ST. LAWRENCE' = 'Saint Lawrence'."""
    name = SPELLING.get(name, name).lower()
    for short, long in {"mt.": "mount", "ft.": "fort", "st.": "saint"}.items():
        name = re.sub(rf"\b{re.escape(short)}", long, name)
    return plain_key(name)


def match_towns(dmv: set[tuple[str, str]], towns: list[tuple[str, str]], villages: list[tuple[str, str, str]]) -> dict:
    """(DMV county, DMV town) -> (Census county, Census town). `towns`: (county, town). `villages`: (county, village, the
    town that holds most of it): the DMV lists some villages by name, and a village is part of a town."""
    known = {(key(county), key(village)): (county, town) for county, village, town in villages}
    known |= {(key(county), key(town)): (county, town) for county, town in towns}  # a town wins from a village
    found = {}
    for county, town in dmv:
        hit = known.get((key(BOROUGHS.get(county, county)), key(BOROUGHS.get(county, town)))) if county in BOROUGHS \
            else known.get((key(county), key(town)))
        if hit:
            found[(county, town)] = hit
    return found


def _shapes(con, folder: Path) -> None:
    """Table `towns` (county, town, flat_km2, geom), where a city and a town of the same name are one: the DMV's names
    don't say which one it means (Newburgh). flat_km2: land area on the flat web map, where every hexagon is the same size
    (hexgrid.py), so the site can color a town and a hexagon by the same crashes per area. Table `villages` (county, village, town)."""
    for name in (TOWNS, VILLAGES):
        if not (folder / f"{name}.zip").exists():
            urllib.request.urlretrieve(f"{SHAPES}{name}.zip", folder / f"{name}.zip")
    shp = lambda n: f"ST_Read('/vsizip/{(folder / n).as_posix()}.zip/{n}.shp')"  # noqa: E731
    boroughs = ", ".join(f"'{b}'" for b in BOROUGHS.values())
    con.sql(f"""create table towns as
        select case when NAME in ({boroughs}) and NAMELSAD like '%borough' then NAME else replace(NAMELSADCO, ' County', '') end as county,
               NAME as town, sum(ALAND / cos(radians(ST_Y(ST_Centroid(geom)))) ** 2) / 1e6 as flat_km2, ST_Union_Agg(geom) as geom
        from {shp(TOWNS)} where COUSUBFP <> '00000' group by all""")
    con.sql(f"""create table villages as
        select t.county, p.NAME as village, arg_max(t.town, ST_Area(ST_Intersection(p.geom, t.geom))) as town
        from {shp(VILLAGES)} p join towns t on ST_Intersects(p.geom, t.geom)
        where p.NAMELSAD not like '%CDP' group by all""")


def hex_cuts(con, neighbors: list[Path] = NEIGHBORS) -> dict:
    """{hexagon size: {hexagon id: the part outside New York as GeoJSON, or null if nothing is left}}, for every hexagon of
    the other states that touches New York's land (table `simple`, the borders the map draws)."""
    con.sql("create table land as select ST_Union_Agg(ST_ReducePrecision(geom, 0.0001)) as geom from simple")
    cuts = {}
    for res in HEX_SIZES:
        ids = {row[0] for folder in neighbors for f in (folder / f"hex/r{res}").glob("*.json") for row in json.loads(f.read_text())["rows"]}
        if not ids:
            raise SystemExit("The other states' hexagons are missing: run pipeline.summaries, summaries_ct and summaries_ma first.")
        shapes = [[i, json.dumps({"type": "Polygon", "coordinates": [boundary(i, res)]})] for i in sorted(ids)]
        con.execute("create or replace table hexes (id text, shape text)")
        con.executemany("insert into hexes values (?, ?)", shapes)
        found = con.sql("""select id, ST_AsGeoJSON(ST_ReducePrecision(ST_CollectionExtract(ST_Difference(g, land.geom), 3), 0.0001))
            from (select id, ST_GeomFromGeoJSON(shape) as g from hexes), land where ST_Intersects(g, land.geom) order by id""").fetchall()
        cuts[res] = {i: shape if shape["coordinates"] else None for i, shape in ((i, json.loads(s)) for i, s in found)}
    return cuts


def write_towns(raw: Path = RAW, out: Path = WEB_DATA, folder: Path = CENSUS) -> list[int]:
    con = _connect()
    con.sql(f"""create table dmv as select parse_filename(filename)[5:8]::int as year, county_name as county, municipality as town,
            (accident_descriptor = 'Fatal Accident')::int as fatal
        from read_csv('{(raw / "dmv_*.csv.gz").as_posix()}', all_varchar = true, header = true, filename = true)""")
    _shapes(con, folder)
    dmv = set(con.sql("select distinct county, coalesce(town, '') from dmv where county is not null").fetchall())
    found = match_towns(dmv, con.sql("select county, town from towns").fetchall(), con.sql("select * from villages").fetchall())
    con.execute("create table match (county text, town text, c text, t text)")
    con.executemany("insert into match values (?, ?, ?, ?)", [[*a, *b] for a, b in found.items()])
    con.sql("""create view crashes as select d.year, d.fatal, m.c, m.t from dmv d
               left join match m on d.county = m.county and coalesce(d.town, '') = m.town""")
    lost = con.sql("select avg((t is null)::int) from crashes").fetchall()[0][0]
    if lost > 0.01:  # 0.5% in December 2026: blank town names, reservations, typing mistakes
        raise SystemExit(f"{lost:.1%} of New York's crashes have no town we know: check the names (pipeline/build_ny.py).")
    years = [y for (y,) in con.sql("select distinct year from crashes order by year").fetchall()]
    counts = ", ".join(f"count(*) filter (where year = {y}) as c{y}, coalesce(sum(fatal) filter (where year = {y}), 0)::int as f{y}" for y in years)
    # all towns together, so that neighbors keep sharing one border
    con.sql("""create table simple as with parts as (
                   select unnest(ST_Dump(ST_CoverageSimplify_Agg(geom, 0.0006::double order by county, town))) as p from towns)
               select p.path[1] as n, ST_Collect(list(p.geom)) as geom from parts group by all""")
    _write(out / "hexcuts.json", hex_cuts(con))
    rel = con.sql(f"""select ST_AsGeoJSON(ST_ReducePrecision(s.geom, 0.0001)), t.county, t.town as name,
            round(t.flat_km2, 1) as flat_km2, x.* exclude (c, t)
        from (select *, row_number() over (order by county, town) as n from towns) t join simple s using (n) join (select c, t, {counts} from crashes where t is not null group by all) x on x.c = t.county and x.t = t.town
        order by t.county, t.town""")
    names = rel.columns[1:]
    _write(out / "towns.geojson", {"type": "FeatureCollection", "features": [
        {"type": "Feature", "properties": dict(zip(names, row)), "geometry": json.loads(shape)} for shape, *row in rel.fetchall()]})
    # the DMV says how many crashes were fatal, not how many people died
    _write(out / "by_year.json", _table(con, """select year, count(*) as crashes, sum(fatal) as fatal_crashes,
        count(*) filter (where t is null) as not_on_map from crashes group by year order by year"""))
    _write(out / "meta.json", {"state": "NY", "years": years, "preliminary_year": None, "open_years": [], "built": date.today().isoformat()})
    return years


def export_points(years: list[int], raw: Path = RAW, out: Path = POINTS, web: Path = WEB_DATA) -> list[Path]:
    """One CSV per year with the crashes that have a map point, and labels.json with the words on their cards."""
    out.mkdir(parents=True, exist_ok=True)
    con = duckdb.connect()
    read = lambda name: f"""(select *, parse_filename(filename)[{len(name) + 2}:{len(name) + 5}]::int as year from
        read_csv('{(raw / f"{name}_*.csv.gz").as_posix()}', all_varchar = true, header = true, filename = true))"""  # noqa: E731
    street = lambda a, b: f"nullif(concat_ws(' & ', nullif(trim({a}), ''), nullif(trim({b}), '')), '')"  # noqa: E731
    word = lambda c: f"case when {c} ilike '%unknown%' or {c} ilike 'not reported' or {c} ilike 'the first harmful%' then null else {c} end"  # noqa: E731
    number = lambda c, top: f"case when try_cast({c} as int) between 0 and {top} then {c}::int end"  # noqa: E731  (99 = unknown)
    con.sql(f"""create table points as
        select 'NYPD' as source, year, collision_id as crn, try_cast(latitude as double) as lat, try_cast(longitude as double) as lon,
               month::int as month, dow::int + 1 as day_of_week,  -- New York City's Sunday is 0, ours is 1
               try_cast(split_part(crash_time, ':', 1) as int) as hour, {street('on_street_name', 'cross_street_name')} as street,
               null as county,
               case borough {' '.join(f"when '{b.upper()}' then '{b}'" for b in BOROUGHS.values())} else 'New York City' end as municipality,
               coalesce(try_cast(number_of_persons_killed as int), 0) as fatal_count,
               coalesce(try_cast(number_of_persons_injured as int), 0) as nonfatal_injury_count, null::int as vehicle_count,
               null as collision_type, null as weather1, null as illumination
        from {read('nyc')}
        union all
        select 'U.S. NHTSA (FARS)', year, ST_CASE, try_cast(LATITUDE as double), try_cast(LONGITUD as double),
               {number('MONTH', 12)}, {number('DAY_WEEK', 7)}, {number('HOUR', 23)}, {street('TWAY_ID', 'TWAY_ID2')},
               array_to_string(list_transform(string_split(trim(regexp_replace(COUNTYNAME, '\\(.*', '')), ' '), lambda x: x[1] || lower(x[2:])), ' '),
               null, FATALS::int, 0, VE_TOTAL::int, {word('MAN_COLLNAME')}, {word('WEATHERNAME')}, {word('LGT_CONDNAME')}
        from {read('fars')} where COUNTY not in {CITY_COUNTIES}""")
    con.sql("delete from points where lat is null or lat not between 40.4 and 45.1 or lon not between -79.8 and -71.8")  # 0 and 99 = unknown
    files = []
    for year in years:
        files.append(out / f"{year}.csv")
        con.sql(f"""copy (select crn, case when fatal_count > 0 then 'killed' when nonfatal_injury_count > 0 then 'injured' else 'none' end
                          as severity, * exclude (crn, year) from points where year = {year}
                          order by fatal_count > 0, nonfatal_injury_count > 0, crn) to '{files[-1].as_posix()}' (header)""")
    words = lambda c: [w for (w,) in con.sql(f"select distinct {c} from points where {c} is not null order by 1").fetchall()]  # noqa: E731
    _write(web / "labels.json", {"collision_type": words("collision_type"), "weather": words("weather1"), "illumination": words("illumination"),
                                 "county": words("county"), "municipality": words("municipality")})
    return files


def main() -> None:
    years = write_towns()
    points = export_points(years)
    print(f"Wrote New York's towns to {WEB_DATA} ({(WEB_DATA / 'towns.geojson').stat().st_size / 1e6:.1f} MB)")
    tippecanoe = tippecanoe_command()
    if tippecanoe is None:
        raise SystemExit("Tippecanoe isn't installed (see README, Stage 4), so New York's dots were NOT rebuilt.")
    made = build_tiles(points, tippecanoe, TILES)
    print(f"Wrote {len(made)} tile files to {TILES} ({sum(p.stat().st_size for p in made) / 1e6:.1f} MB in all)")


if __name__ == "__main__":
    main()
