"""The state outlines, and the hexagons cut to fit inside them."""

import pytest

from pipeline import borders
from pipeline.hexgrid import cell


def states(*boxes):
    """Made-up square states: (Census number, west side), each 1 degree wide, from latitude 41 to 42."""
    return borders.simplify("(" + " union all ".join(
        f"select '{fp}' as STATEFP, ST_MakeEnvelope({west}, 41, {west + 1}, 42) as geom" for fp, west in boxes) + ")")


def test_a_shared_border_is_one_line_with_both_states():
    found = borders.borders(states(("09", -73), ("25", -72), ("72", -71)))  # 72 (Puerto Rico) isn't on the site
    lines = {f["properties"]["states"]: f["geometry"] for f in found["features"]}
    assert set(lines) == {"ct", "ct,ma", "ma"} and len(found["features"]) == 3
    assert sorted(lines["ct,ma"]["coordinates"]) == [[-72, 41], [-72, 42]]


def test_hexagons_stop_at_the_outline_but_stay_whole_between_two_states():
    con = states(("09", -73), ("25", -72))
    one, both = borders.hex_cuts(con, ["09"]), borders.hex_cuts(con, ["09", "25"])
    for res in one:
        inside, shared, outer = cell(41.5, -72.5, res), cell(41.5, -72, res), cell(41.5, -73, res)
        [ring] = one[res][shared]["coordinates"]
        assert max(x for x, _ in ring) == pytest.approx(-72, abs=1e-3)  # one state's page: cut at the neighbor
        assert shared not in both[res]  # both states: whole
        assert outer in one[res] and outer in both[res]  # the outer edge (or the water) always cuts
        assert inside not in one[res]
        q, r = shared.split(",")
        assert one[res][f"{int(q) + 1},{r}"] is None  # the next one to the east lies in the neighbor: not drawn


def test_every_hexagon_of_a_box_is_checked():
    for res in borders.HEX_SIZES:
        found = borders.hexes_in(-73, 41, -72, 42, res)
        assert {cell(41 + i / 40, -73 + j / 40, res) for i in range(41) for j in range(41)} <= found
