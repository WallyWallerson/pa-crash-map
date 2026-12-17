"""The flat-map hexagon grid: every point lands in the hexagon around it, and hexagons sit in straight rows."""

import math

from pipeline import hexgrid

HARRISBURG = (40.2732, -76.8867)


def test_point_lands_in_its_own_hexagon():
    # Many points across Pennsylvania: the middle of each point's hexagon is never farther away than a corner.
    for res, size in hexgrid.HEX_SIZES.items():
        for i in range(500):
            lat, lon = 39.7 + (i * 0.0377) % 2.6, -80.5 + (i * 0.0913) % 5.8
            x, y = hexgrid.to_flat(lat, lon)
            cx, cy = hexgrid.to_flat(*hexgrid.center(hexgrid.cell(lat, lon, res), res))
            assert math.dist((x, y), (cx, cy)) <= size + 1e-6


def test_same_row_means_same_height():
    # Hexagons in one row (same r) have their middles at exactly the same height on the flat map: no tilt.
    a = hexgrid.to_flat(*hexgrid.center("100,30", 7))
    b = hexgrid.to_flat(*hexgrid.center("-250,30", 7))
    assert abs(a[1] - b[1]) < 1e-6


def test_known_id():
    # The website test (web/src/logic.test.ts) draws this same hexagon and checks Harrisburg is inside it.
    assert hexgrid.cell(*HARRISBURG, 7) == "-3555,1768"
