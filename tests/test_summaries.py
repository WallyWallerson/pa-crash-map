# Tests for pipeline/summaries.py, using the same tiny made-up crashes as test_build.py.
import json

from pipeline import build, codes, summaries
from tests.test_build import make_raw


def load(out, name):
    return json.loads((out / name).read_text(encoding="utf-8"))


def test_summaries_add_up(tmp_path):
    build.build(raw=make_raw(tmp_path), processed=tmp_path / "processed", report=None)
    out = tmp_path / "web"
    summaries.write_all(tmp_path / "processed" / "crashes.parquet", out)

    assert load(out, "meta.json")["years"] == [2024]
    by_year = load(out, "by_year.json")
    year = dict(zip(by_year["columns"], by_year["rows"][0]))
    assert (year["crashes"], year["deaths"], year["fatal_crashes"], year["not_on_map"]) == (4, 2, 1, 2)

    # Hexagons only hold crashes on the map (A and D, both at the same point), at every size.
    for res in summaries.HEX_RESOLUTIONS:
        rows = load(out, f"hex/r{res}/2024.json")["rows"]
        assert len(rows) == 1 and rows[0][1:] == [2, 2, 0]

    # The crash clock keeps the unknown hour (crash D, hour 99) as null instead of dropping it.
    clock = load(out, "by_hour_day.json")["rows"]
    assert {r[2]: r[3] for r in clock} == {7: 3, None: 1}  # hour -> crashes

    flags = load(out, "by_flag.json")["rows"]
    assert flags == [[2024, "speeding", 1, 0, 0]]  # only crash A was speeding
    assert (out / "crashes" / "2024.parquet").exists()


def test_places_and_hexagon_ids(tmp_path):
    build.build(raw=make_raw(tmp_path), processed=tmp_path / "processed", report=None)
    out = tmp_path / "web"
    summaries.write_all(tmp_path / "processed" / "crashes.parquet", out)

    # Search list: Dauphin County and its town 22301, boxed around the crashes on the map (A and D).
    places = load(out, "places.json")
    assert [r[:3] for r in places["rows"]] == [["county", 22, "Dauphin"], ["town", 22301, codes.MUNICIPALITY[22301]]]
    assert places["rows"][0][3:] == [-76.88, 40.27, -76.88, 40.27]  # west, south, east, north

    # The per-year crash file knows each located crash's hexagons, so the browser can count filtered hexagons.
    import duckdb
    rows = dict(duckdb.sql(f"select crn, r7 from '{(out / 'crashes' / '2024.parquet').as_posix()}'").fetchall())
    assert rows["B"] is None and rows["C"] is None  # no location / outside PA: no hexagon
    assert rows["A"] == rows["D"] == load(out, "hex/r7/2024.json")["rows"][0][0]
