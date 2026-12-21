"""A simple hexagon grid drawn flat on the web map, so every hexagon sits straight and in neat rows.

Why not H3 (what we used before)? H3 lays its hexagons over a ball-shaped Earth. Web maps unroll the Earth
flat ("Web Mercator"), which twists and stretches those hexagons: on our map they looked tilted and uneven.
This grid is made directly on the flat map instead, so on screen every hexagon is the same shape, pointy side up.

The website draws these hexagons in web/src/hexgrid.ts, with the same math. Keep the two files in step.

A hexagon id is a short text "q,r": q counts hexagons going east and r counts rows going north, starting
where the equator meets longitude 0. (These are "axial coordinates"; https://www.redblobgames.com/grids/hexagons/
explains them with pictures.)
"""

import math

EARTH_RADIUS = 6378137  # meters; the number every web map uses for Web Mercator

# Hexagon size = distance from the middle to a corner, in flat-map meters.
# Flat-map meters are stretched in Pennsylvania (about 1.3x each way), so on the ground these hexagons cover
# about 250 km², 36 km² and 5 km², the same as the H3 sizes we had (r5, r6, r7).
HEX_SIZES = {5: 13000, 6: 4900, 7: 1850}


def to_flat(lat: float, lon: float) -> tuple[float, float]:
    """Latitude/longitude -> (x, y) in Web Mercator meters, the flat sheet the web map is drawn on."""
    x = EARTH_RADIUS * math.radians(lon)
    y = EARTH_RADIUS * math.log(math.tan(math.pi / 4 + math.radians(lat) / 2))
    return x, y


def cell(lat: float, lon: float, res: int) -> str:
    """The id ("q,r") of the hexagon that holds this point, for size 5, 6 or 7."""
    x, y = to_flat(lat, lon)
    size = HEX_SIZES[res]
    # Turn x, y into fractional hexagon steps (pointy-top hexagons), then round to the nearest whole hexagon.
    q = (math.sqrt(3) / 3 * x - y / 3) / size
    r = (2 / 3 * y) / size
    return "%d,%d" % _round_hex(q, r)


def _round_hex(q: float, r: float) -> tuple[int, int]:
    """Nearest hexagon. Rounding q and r on their own can pick a neighbor near the corners, so we use the
    "cube" trick: with s = -q - r, round all three and fix the one that moved the most."""
    s = -q - r
    rq, rr, rs = round(q), round(r), round(s)
    dq, dr, ds = abs(rq - q), abs(rr - r), abs(rs - s)
    if dq > dr and dq > ds:
        rq = -rr - rs
    elif dr > ds:
        rr = -rq - rs
    return int(rq), int(rr)


def boundary(hex_id: str, res: int) -> list[list[float]]:
    """The corners as [longitude, latitude], the first one again at the end. Same as hexBoundary() on the website."""
    q, r = map(int, hex_id.split(","))
    size = HEX_SIZES[res]
    ring = []
    for i in range(6):
        angle = math.pi / 3 * i + math.pi / 6
        x = size * math.sqrt(3) * (q + r / 2) + size * math.cos(angle)
        y = size * 1.5 * r + size * math.sin(angle)
        ring.append([math.degrees(x / EARTH_RADIUS), math.degrees(2 * math.atan(math.exp(y / EARTH_RADIUS)) - math.pi / 2)])
    return [*ring, ring[0]]


def center(hex_id: str, res: int) -> tuple[float, float]:
    """The middle of a hexagon as (latitude, longitude). Used by the guided tours and the tests."""
    q, r = map(int, hex_id.split(","))
    size = HEX_SIZES[res]
    x = size * math.sqrt(3) * (q + r / 2)
    y = size * 1.5 * r
    lat = math.degrees(2 * math.atan(math.exp(y / EARTH_RADIUS)) - math.pi / 2)
    return lat, math.degrees(x / EARTH_RADIUS)
