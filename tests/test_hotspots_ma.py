"""Tests for pipeline/hotspots_ma.py: Massachusetts hot spots (decision 78)."""

import duckdb

from pipeline.hotspots_ma import clean_name, hotspots


def test_clean_name_drops_only_empty_routes():
    assert clean_name("BRIDGE ST Rte / DAMON RD Rte") == "BRIDGE ST & DAMON RD"
    assert clean_name("TREBLE COVE ROAD Rte N / JANICE ROAD Rte E") == "TREBLE COVE ROAD & JANICE ROAD"
    assert clean_name("Rte 90 E / MAIN ST Rte") == "Rte 90 E & MAIN ST"  # a real route number stays
    assert clean_name("WESTFORD STREET / PINE STREET") == "WESTFORD STREET & PINE STREET"
    assert clean_name(None) == "Unnamed intersection"


def _crashes(rows):
    con = duckdb.connect()
    con.sql("""create table crashes (year int, lat double, lon double, geocode_method varchar, location_status varchar,
               street varchar, county varchar, municipality varchar, fatal_count int, nonfatal_injury_count int,
               collision_type varchar)""")
    con.executemany("insert into crashes values (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)", rows)
    return con


def test_one_point_is_one_intersection_and_only_at_intersection_crashes_count():
    a = (42.33372, -72.62065)
    rows = [
        (2024, *a, "At Intersection", "ok", "BRIDGE ST Rte / DAMON RD Rte", "HAMPSHIRE", "NORTHAMPTON", 1, 0, "Angle"),
        (2024, *a, "At Intersection", "ok", "BRIDGE ST Rte / DAMON RD Rte", "HAMPSHIRE", "NORTHAMPTON", 0, 2, "Angle"),
        (2025, *a, "At Intersection", "ok", "DAMON RD", "HAMPSHIRE", "NORTHAMPTON", 0, 1, "Rear-end"),
        (2010, *a, "At Intersection", "ok", "BRIDGE ST", "HAMPSHIRE", "NORTHAMPTON", 0, 0, "Angle"),  # all years only
        (2024, *a, "At Address", "ok", "BRIDGE ST", "HAMPSHIRE", "NORTHAMPTON", 0, 0, "Angle"),  # placed by address
        (2024, 42.1, -71.1, "At Intersection", "ok", "A ST / B ST", "NORFOLK", "QUINCY", 0, 0, "Angle"),
    ]
    h = hotspots(_crashes(rows), 2022, 2026)
    assert h["method"] == "point" and [s["crashes"] for s in h["spots"]] == [3, 1]
    top = h["spots"][0]
    assert top["name"] == "BRIDGE ST & DAMON RD"  # the two-street name, though one crash lists only one street
    assert (top["deaths"], top["injuries"], top["crashes_all_years"]) == (1, 3, 4)
    assert top["types"] == [["Angle", 2], ["Rear-end", 1]]
    assert (top["county"], top["municipality"], top["lat"], top["lon"]) == ("HAMPSHIRE", "NORTHAMPTON", *a)
