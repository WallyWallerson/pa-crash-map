"""web/src/outlines.ts: every state's outline and the four regions, for the state picker (statePicker() in look.ts, decision 101).

Run from the project folder:   python -m pipeline.outlines        (once: it already holds all 50 states)

The shapes come from the Census' 2020 county file (pipeline/places.py downloads it), and so do the regions: the Census Bureau's
own four (https://www2.census.gov/geo/pdfs/maps-data/maps/reference/us_regdiv.pdf). Washington, D.C. is in the South there.
"""

import json
from pathlib import Path

from pipeline.places import CENSUS, _connect

OUT = Path("web/src/outlines.ts")
COUNTIES = "cb_2020_us_county_500k"
REGIONS = {
    "Northeast": "CT MA ME NH NJ NY PA RI VT",
    "South": "AL AR DC DE FL GA KY LA MD MS NC OK SC TN TX VA WV",
    "Midwest": "IA IL IN KS MI MN MO ND NE OH SD WI",
    "West": "AK AZ CA CO HI ID MT NM NV OR UT WA WY",
}
UNIT = 3500  # meters per step in the drawing
FLAT = "EPSG:3857"  # the site's own map projection, so a state has the same shape in the picker as on the map
# Alaska and Hawaii: their projection, how much to shrink them, and how far to move them (meters), to under California and Arizona
MOVED = {"AK": ("EPSG:3338", 0.45, -13000e3, 2450e3), "HI": (FLAT, 1, 5400e3, 500e3)}


def outlines(shapes: str) -> dict[str, dict]:
    """{state: {"path": SVG path, "label": where its letters go}}. `shapes`: a table or file with STUSPS and geom."""
    con = _connect()
    names = " ".join(REGIONS.values()).split()
    con.sql(f"create table whole as select STUSPS as state, ST_Union_Agg(geom) as geom from {shapes} where STUSPS in {tuple(names)} group by 1")
    flat = lambda to: f"ST_Transform(geom, 'EPSG:4269', '{to}', always_xy := true)"  # noqa: E731
    moved = " ".join(f"when '{state}' then ST_Affine({flat(to)}, {size}, 0, 0, {size}, {east}, {north})" for state, (to, size, east, north) in MOVED.items())
    # simplified together, so that neighbors keep sharing one border
    rows = con.sql(f"""with flat as (select state, case state {moved} else {flat(FLAT)} end as geom from whole),
            simple as (select unnest(ST_Dump(ST_CoverageSimplify_Agg(geom, 8000::double order by state))) as s from flat),
            land as (select state, unnest(ST_Dump(s.geom)).geom as geom
                     from simple join (select state, row_number() over (order by state) as n from flat) on n = s.path[1])
        select state, ST_AsGeoJSON(geom), ST_X(c), ST_Y(c) from (
            select *, case when ST_Contains(geom, ST_Centroid(geom)) then ST_Centroid(geom) else ST_MaximumInscribedCircle(geom).center end as c, row_number() over (partition by state order by ST_Area(geom) desc) as nth from land)
        where nth = 1 or ST_Area(geom) > 4e8 order by state, nth""").fetchall()  # small islands (under about 200 km2) are left out
    found = {}
    for state, shape, *label in rows:
        spot = lambda p: f"{p[0] / UNIT:.0f} {-p[1] / UNIT:.0f}"  # noqa: E731  (SVG counts down)
        path = "".join("M" + " ".join(dict.fromkeys(map(spot, ring))) + "Z" for ring in json.loads(shape)["coordinates"])
        one = found.setdefault(state.lower(), {"path": "", "label": [int(n) for n in spot(label).split()]})
        one["path"] += path.replace(" -", "-")
    return found


def main() -> None:
    found = outlines(f"ST_Read('/vsizip/{(CENSUS / COUNTIES).as_posix()}.zip/{COUNTIES}.shp')")
    regions = "".join(f"  {name}: {json.dumps(states.lower().split())},\n" for name, states in REGIONS.items())
    shapes = "".join(f"  {state}: {{ label: {one['label']}, path: \"{one['path']}\" }},\n" for state, one in found.items())
    OUT.write_text(f"""// Made by pipeline/outlines.py: change that file, not this one. For the state picker (look.ts).
/** The Census Bureau's four regions and their states. */
export const REGIONS: Record<string, string[]> = {{
{regions}}};
/** Every state's outline as an SVG path, all on one drawing, and where its letters go. */
export const OUTLINES: Record<string, {{ path: string; label: number[] }}> = {{
{shapes}}};
""", encoding="utf-8", newline="\n")
    print(f"Wrote {OUT} ({OUT.stat().st_size / 1e3:.0f} KB)")


if __name__ == "__main__":
    main()
