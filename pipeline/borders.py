"""The outlines of the states on the site (decision 98), and the hexagons cut to fit inside them (decision 100).

Run from the project folder:   python -m pipeline.borders        (once; again only when a state is added)

- borders.geojson: the lines drawn over the hexagons.
- hexcuts/r5..r7.json, in each state's folder: the hexagons on that state's edge, cut at its outline, one file per hexagon
  size. hexcuts_all/: the same for the all-states map, where hexagons stay whole between two states and are only cut at the
  outer edge, at New York, New Hampshire and Rhode Island.
The cuts come from the outlines and the grid alone, not from the crashes, so new crash data doesn't change them.

From the Census' 2020 county shapes (the file pipeline/places.py downloads), which stop at the water. The background map has
borders too, but for every state and country, which drew bright lines all over Canada and Virginia.
"""

import json
import math
from pathlib import Path

from pipeline.hexgrid import HEX_SIZES, boundary, cell, to_flat
from pipeline.places import CENSUS, _connect
from pipeline.summaries import _write

WEB_DATA = Path("web/public/data")
COUNTIES = "cb_2020_us_county_500k"
STATES = {"42": "pa", "36": "ny", "09": "ct", "25": "ma", "10": "de", "51": "va", "50": "vt", "23": "me", "24": "md", "33": "nh", "44": "ri", "41": "or", "08": "co", "49": "ut", "06": "ca"}  # Census number -> the site's name for it (usStates.ts)
# Folder -> the states whose hexagons it cuts. New York and California have none: their towns are shaded instead (decisions 92 and 156).
# New Hampshire and Rhode Island have none either: they only show fatal crashes, as dots.
CUTS = {"hexcuts": ["42"], "ct/hexcuts": ["09"], "ma/hexcuts": ["25"], "de/hexcuts": ["10"],
        "va/hexcuts": ["51"], "vt/hexcuts": ["50"], "me/hexcuts": ["23"], "md/hexcuts": ["24"], "or/hexcuts": ["41"], "co/hexcuts": ["08"], "ut/hexcuts": ["49"],
        "hexcuts_all": ["42", "09", "25", "10", "51", "50", "23", "24", "41", "08", "49"]}


def simplify(shapes: str):
    """A database with table `simple` (fp, geom), one row per piece of land. `shapes`: a table or file with STATEFP and geom."""
    con = _connect()
    con.sql(f"create table whole as select STATEFP as fp, ST_Union_Agg(geom) as geom from {shapes} where STATEFP in {tuple(STATES)} group by 1")
    # simplified together, so that neighbors keep sharing one border
    con.sql("""create table simple as select fp, unnest(ST_Dump(s.geom)).geom as geom
               from (select unnest(ST_Dump(ST_CoverageSimplify_Agg(geom, 0.0006::double order by fp))) as s from whole)
               join (select fp, row_number() over (order by fp) as n from whole) on n = s.path[1]""")
    return con


def borders(con) -> dict:
    """The outlines. A border two states share is one line, with both in `states` ("ct,ma"). Islands under about 3 km2 have none."""
    con.sql("create table outlines as select fp, ST_Boundary(geom) as geom from simple where ST_Area(geom) > 0.0003")
    lines = con.sql("""with lines as (select unnest(ST_Dump(ST_LineMerge(ST_Union_Agg(geom)))).geom as geom from outlines)
        select ST_AsGeoJSON(ST_ReducePrecision(l.geom, 0.0001)), list(distinct o.fp)
        from lines l join outlines o on ST_DWithin(o.geom, ST_LineInterpolatePoint(l.geom, 0.5), 0.0000001) group by l.geom""").fetchall()
    features = sorted((",".join(sorted(STATES[fp] for fp in fps)), shape) for shape, fps in lines)
    return {"type": "FeatureCollection", "features": [
        {"type": "Feature", "properties": {"states": states}, "geometry": json.loads(shape)} for states, shape in features]}


def hexes_in(west: float, south: float, east: float, north: float, res: int) -> set[str]:
    """Every hexagon in a box, and at least one more all around it."""
    (left, bottom), (right, top) = to_flat(south, west), to_flat(north, east)
    wide, high = math.sqrt(3) * HEX_SIZES[res], 1.5 * HEX_SIZES[res]
    _, first = map(int, cell(south, west, res).split(","))
    return {f"{q},{r}" for r in range(first - 2, first + math.ceil((top - bottom) / high) + 3)
            for q in range(math.floor(left / wide - r / 2) - 1, math.ceil(right / wide - r / 2) + 2)}


def hex_cuts(con, states: list[str]) -> dict:
    """{hexagon size: {hexagon id: the part inside these states as GeoJSON, or null if it's outside}}. Whole hexagons aren't listed."""
    inside = "fp in ('" + "', '".join(states) + "')"
    boxes = con.sql(f"select min(ST_XMin(geom)), min(ST_YMin(geom)), max(ST_XMax(geom)), max(ST_YMax(geom)) from simple where {inside} group by fp").fetchall()
    cuts = {}
    for res in HEX_SIZES:
        ids = sorted(set().union(*(hexes_in(*box, res) for box in boxes)))
        hexes = [{"id": i, "shape": json.dumps({"type": "Polygon", "coordinates": [boundary(i, res)]})} for i in ids]
        con.execute("create or replace table hexes as select h.id, ST_GeomFromGeoJSON(h.shape) as g from (select unnest(?::struct(id text, shape text)[]) as h)", [hexes])
        found = con.sql(f"""with parts as (
                select id, any_value(g) as g, ST_Union_Agg(ST_Intersection(g, geom)) as part
                from hexes left join simple on {inside} and ST_Intersects(g, geom) group by id)
            select id, ST_AsGeoJSON(ST_CollectionExtract(ST_ReducePrecision(part, 0.0001), 3)) from parts
            where part is null or ST_Area(part) < 0.9999 * ST_Area(g) order by id""").fetchall()
        shapes = ((i, json.loads(s) if s else None) for i, s in found)
        cuts[res] = {i: shape if shape and shape["coordinates"] else None for i, shape in shapes}
    return cuts


if __name__ == "__main__":
    con = simplify(f"ST_Read('/vsizip/{(CENSUS / COUNTIES).as_posix()}.zip/{COUNTIES}.shp')")
    _write(WEB_DATA / "borders.geojson", borders(con))
    for folder, states in CUTS.items():
        for res, cuts in hex_cuts(con, states).items():
            _write(WEB_DATA / folder / f"r{res}.json", cuts)
    print(f"Wrote borders.geojson, {', '.join(CUTS)} to {WEB_DATA}")
