"""Hot spots (pipeline/hotspots.py): how crashes are grouped into one intersection, and how they're ranked.
Made-up crashes only, placed in Harrisburg."""

import duckdb

from pipeline import hotspots

COLUMNS = "year, street, intersection, location_status, lat, lon, county, municipality, fatal_count, serious_injury_count, collision_type"
LAT, LON = 40.27, -76.88
FAR = 0.01  # about 1.1 km north


def crash(street, lat=LAT, lon=LON, year=2024, at_intersection=1, location="ok", deaths=0, serious=0, kind=4):
    return (year, street, at_intersection, location, lat, lon, 22, 22301, deaths, serious, kind)


def run(rows, first=2020, last=2024):
    con = duckdb.connect()
    values = ", ".join("(" + ", ".join("null" if v is None else repr(v) for v in r) + ")" for r in rows)
    con.sql(f"create table crashes as select * from (values {values}) t({COLUMNS})")
    return hotspots.hotspots(con, first, last)


def test_same_two_streets_in_either_order_are_one_intersection():
    spots = run([crash("MAIN ST & ELM ST")] * 2 + [crash("ELM ST & MAIN ST", lat=LAT + 0.0005)])  # 55 m away
    assert [(s["name"], s["crashes"]) for s in spots["spots"]] == [("ELM ST & MAIN ST", 3)]


def test_same_two_streets_far_apart_are_two_intersections():
    spots = run([crash("MAIN ST & ELM ST")] * 3 + [crash("MAIN ST & ELM ST", lat=LAT + FAR)] * 2)
    assert [s["crashes"] for s in spots["spots"]] == [3, 2]
    assert spots["spots"][1]["lat"] == LAT + FAR


def test_left_out_crashes():
    spots = run([
        crash("MAIN ST & ELM ST"),
        crash("MAIN ST & ELM ST", at_intersection=0),          # PennDOT says mid-block: not at the intersection
        crash("MAIN ST & ELM ST", location="missing"),         # can't be mapped
        crash("MAIN ST"),                                      # only one street name: can't tell which intersection
        crash(None),                                           # no street name at all
    ])
    assert [s["crashes"] for s in spots["spots"]] == [1]


def test_ranked_by_crashes_in_the_chosen_years_with_numbers():
    spots = run([
        crash("A ST & B ST", year=2010), crash("A ST & B ST", year=2010), crash("A ST & B ST", year=2010),
        crash("A ST & B ST", year=2024),
        crash("C ST & D ST", lat=LAT + FAR, deaths=1, kind=1), crash("C ST & D ST", lat=LAT + FAR, serious=2, kind=1),
        crash("C ST & D ST", lat=LAT + FAR, kind=4),
    ])
    first, second = spots["spots"]
    assert (first["name"], first["crashes"], first["deaths"], first["serious_injuries"], first["crashes_all_years"]) == \
        ("C ST & D ST", 3, 1, 2, 3)
    assert first["types"] == [[1, 2], [4, 1]]  # most common kind of crash first
    assert (second["name"], second["crashes"], second["crashes_all_years"]) == ("A ST & B ST", 1, 4)
    assert (spots["from"], spots["to"], spots["all_from"]) == (2020, 2024, 2010)


def test_a_tie_at_the_cut_off_is_left_out(monkeypatch):
    monkeypatch.setattr(hotspots, "TOP_N", 2)
    rows = [crash("A ST & B ST")] * 3  # 3 crashes
    rows += [crash("C ST & D ST", lat=LAT + FAR)] * 2 + [crash("E ST & F ST", lat=LAT + 2 * FAR)] * 2  # tied at 2
    assert [s["name"] for s in run(rows)["spots"]] == ["A ST & B ST"]
    monkeypatch.setattr(hotspots, "TOP_N", 3)
    assert len(run(rows)["spots"]) == 3  # room for both: nothing left out
