"""The state picker's drawing: every state is in one region, and neighbors sit next to each other the right way up."""

from pipeline import outlines


def test_every_state_is_in_one_region():
    states = " ".join(outlines.REGIONS.values()).split()
    assert len(states) == len(set(states)) == 51  # 50 states and Washington, D.C.


def test_neighbors_share_a_border_and_north_is_up():
    box = lambda state, south: f"select '{state}' as STUSPS, ST_MakeEnvelope(-73, {south}, -72, {south + 1}) as geom"  # noqa: E731
    found = outlines.outlines(f"({box('CT', 41)} union all {box('MA', 42)} union all {box('PR', 43)})")  # PR isn't in a region
    corners = {state: set(one["path"].strip("MZ").replace("-", " -").split()) for state, one in found.items()}
    assert set(found) == {"ct", "ma"} and len(corners["ct"] & corners["ma"]) == 3  # west, east and the shared border's height
    assert found["ma"]["label"][1] < found["ct"]["label"][1]  # SVG counts down from the top
