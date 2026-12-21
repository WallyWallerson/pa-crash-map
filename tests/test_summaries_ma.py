# Tests for pipeline/summaries_ma.py and pipeline/tiles_ma.py, on a tiny made-up ma_crashes.parquet.
import csv
import json

import duckdb

from pipeline import places_ma, summaries_ma, tiles_ma


def make_parquet(tmp_path):
    path = tmp_path / "ma_crashes.parquet"
    # crn, year, severity, fatal, injured, status, location, lat, lon
    rows = [
        ("1", 2023, "Fatal injury", 1, 2, "Closed", "ok", 42.35, -71.06),
        ("2", 2023, "Non-fatal injury", 0, 1, "Closed", "ok", 42.36, -71.05),
        ("3", 2023, "Property damage only (none injured)", 0, 0, "Open", "missing", None, None),
        ("4", 2024, "Property damage only (none injured)", 0, 0, "Open", "ok", 41.40, -70.60),  # Martha's Vineyard
        ("5", 2024, "Non-fatal injury", 0, 3, "Open Fatal", "ok", 42.27, -71.80),
    ]
    values = ", ".join(
        f"('MA', '{c}', {y}, 7, 6, 17, 'SUFFOLK', 'BOSTON', '{s}', 'Clear', 'Daylight', 'Dry', 'Angle', "
        f"'T-intersection', {f}, {i}, 2, {la if la else 'NULL'}, {lo if lo else 'NULL'}, 'MAIN STREET', '{st}', '{loc}', "
        f"'At Intersection', 'Possible Injury (C)')"
        for c, y, s, f, i, st, loc, la, lo in rows)
    duckdb.sql(f"""copy (select * from (values {values}) t(state, crn, year, month, day_of_week, hour, county,
        municipality, severity, weather1, illumination, road_condition, collision_type, intersect_type, fatal_count,
        nonfatal_injury_count, vehicle_count, lat, lon, street, crash_status, location_status, geocode_method, max_injury))
        to '{path.as_posix()}' (format parquet)""")
    return path


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def test_summaries(tmp_path):
    out = tmp_path / "web"
    summaries_ma.write_all(make_parquet(tmp_path), out, census=None)
    meta = read(out / "meta.json")
    assert meta["state"] == "MA" and meta["years"] == [2023, 2024]
    assert meta["open_years"] == [2024]  # 2023 has 1 open crash out of 3: not an open year
    by_year = read(out / "by_year.json")
    assert by_year["columns"] == ["year", "crashes", "deaths", "injuries", "fatal_crashes", "not_on_map"]
    assert by_year["rows"] == [[2023, 3, 1, 3, 1, 1], [2024, 2, 0, 3, 0, 0]]
    assert "serious_injuries" not in read(out / "by_county.json")["columns"]
    assert "Wet" in read(out / "labels.json")["road_condition"]  # MassDOT's own words
    spots = read(out / "hotspots.json")  # one point per located crash here: 4 hot spots, the injured ones first
    assert spots["method"] == "point" and [s["crashes"] for s in spots["spots"]] == [1, 1, 1, 1]


def test_share_of_the_newest_year_that_has_passed(tmp_path):
    counts = tmp_path / "row_counts.csv"
    counts.write_text("year,massdot_count,rows_saved,downloaded\n2025,9,9,2026-12-18 00:34 UTC\n2026,9,9,2026-12-18 00:36 UTC\n")
    assert summaries_ma.newest_year_share(2026, counts) == 0.962  # 351 of 365 days
    assert summaries_ma.newest_year_share(2025, counts) == 1  # downloaded after it ended
    assert summaries_ma.newest_year_share(2026, tmp_path / "none.csv") == 1


def test_hexagons_count_only_located_crashes(tmp_path):
    out = tmp_path / "web"
    summaries_ma.write_all(make_parquet(tmp_path), out, census=None)
    for res in (5, 6, 7):
        hexes = read(out / "hex" / f"r{res}" / "2023.json")
        assert sum(row[1] for row in hexes["rows"]) == 2  # crash 3 has no location
    year = duckdb.sql(f"select crn, r7 from '{(out / 'crashes' / '2023.parquet').as_posix()}' order by crn").fetchall()
    assert [crn for crn, _ in year] == ["1", "2", "3"]  # every crash kept for charts and CSV
    assert year[2][1] is None and year[0][1] is not None


def test_tile_points_put_fatal_crashes_last(tmp_path):
    files = tiles_ma.export_points(make_parquet(tmp_path), tmp_path / "points")
    with open(files[0], newline="") as f:
        rows = list(csv.DictReader(f))
    assert [r["crn"] for r in rows] == ["2", "1"]  # 2023: no missing-location crash; fatal drawn on top
    assert "nonfatal_injury_count" in rows[0] and "serious_injury_count" not in rows[0]


def test_town_matching():
    census = [("Boston city", "1"), ("West Springfield Town city", "2"), ("Manchester-by-the-Sea town", "3"),
              ("Aquinnah town", "4"), ("Mount Washington town", "5")]
    massdot = {"BOSTON", "WEST SPRINGFIELD", "MANCHESTER", "GAY HEAD/AQUINNAH", "MT WASHINGTON"}
    # MT WASHINGTON isn't a real MassDOT spelling: it shows that a near-miss is NOT matched by guessing
    assert places_ma.match_towns(massdot, census) == {"BOSTON": "1", "WEST SPRINGFIELD": "2", "MANCHESTER": "3",
                                                      "GAY HEAD/AQUINNAH": "4"}
    assert places_ma.plain_name("West Springfield Town city") == "West Springfield"
