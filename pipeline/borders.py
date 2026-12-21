"""web/public/data/borders.geojson: the outlines of the states on the site, for the lines drawn over the hexagons (decision 98).

Run from the project folder:   python -m pipeline.borders        (once; again only when a state is added)

From the Census' 2020 county shapes (the file pipeline/places.py downloads). The background map has borders too, but for
every state and country, which drew bright lines all over Canada and Virginia.
"""

import json
from pathlib import Path

from pipeline.places import CENSUS, _connect
from pipeline.summaries import _write

OUT = Path("web/public/data/borders.geojson")
COUNTIES = "cb_2020_us_county_500k"
STATES = {"42": "pa", "36": "ny", "09": "ct", "25": "ma"}  # Census number -> the site's name for it (usStates.ts)


def borders(shapes: str) -> dict:
    """`shapes`: a table or file with STATEFP and geom. A border two states share is one line, with both in `states` ("ct,ma")."""
    con = _connect()
    # simplified together, so that neighbors keep sharing one border; islands under about 10 km2 are left out
    con.sql(f"create table whole as select STATEFP as fp, ST_Union_Agg(geom) as geom from {shapes} where STATEFP in {tuple(STATES)} group by 1")
    con.sql("""create table outlines as select fp, ST_Boundary(part.geom) as geom from (
                   select fp, unnest(ST_Dump(simple.geom)) as part
                   from (select unnest(ST_Dump(ST_CoverageSimplify_Agg(geom, 0.0006::double order by fp))) as simple from whole)
                   join (select fp, row_number() over (order by fp) as n from whole) on n = simple.path[1])
               where ST_Area(part.geom) > 0.001""")
    lines = con.sql("""with lines as (select unnest(ST_Dump(ST_LineMerge(ST_Union_Agg(geom)))).geom as geom from outlines)
        select ST_AsGeoJSON(ST_ReducePrecision(l.geom, 0.0001)), list(distinct o.fp)
        from lines l join outlines o on ST_DWithin(o.geom, ST_LineInterpolatePoint(l.geom, 0.5), 0.0000001) group by l.geom""").fetchall()
    features = sorted((",".join(sorted(STATES[fp] for fp in fps)), shape) for shape, fps in lines)
    return {"type": "FeatureCollection", "features": [
        {"type": "Feature", "properties": {"states": states}, "geometry": json.loads(shape)} for states, shape in features]}


if __name__ == "__main__":
    _write(OUT, borders(f"ST_Read('/vsizip/{(CENSUS / COUNTIES).as_posix()}.zip/{COUNTIES}.shp')"))
    print(f"Wrote {OUT} ({OUT.stat().st_size / 1e3:.0f} KB)")
