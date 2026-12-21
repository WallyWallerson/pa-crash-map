"""The state outlines: a border two states share is one line that names both."""

from pipeline import borders


def test_a_shared_border_is_one_line_with_both_states():
    box = lambda fp, west: f"select '{fp}' as STATEFP, ST_MakeEnvelope({west}, 41, {west + 1}, 42) as geom"  # noqa: E731
    found = borders.borders(f"({box('09', -73)} union all {box('25', -72)} union all {box('44', -71)})")  # 44 isn't on the site
    lines = {f["properties"]["states"]: f["geometry"] for f in found["features"]}
    assert set(lines) == {"ct", "ct,ma", "ma"} and len(found["features"]) == 3
    assert sorted(lines["ct,ma"]["coordinates"]) == [[-72, 41], [-72, 42]]
