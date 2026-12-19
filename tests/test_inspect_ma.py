# Tests for pipeline/inspect_ma.py (Stage MA-1), on two tiny made-up year files.
import csv
import gzip

import duckdb

from pipeline import inspect_ma


def write_year(folder, year, rows):
    with gzip.open(folder / f"crashes_{year}.csv.gz", "wt", newline="", encoding="utf-8") as f:
        out = csv.DictWriter(f, fieldnames=["CRASH_NUMB", "YEAR", "LAT", "LON", "WEATH_COND_DESCR"])
        out.writeheader()
        out.writerows(rows)


def make(tmp_path):
    write_year(tmp_path, 2002, [
        {"CRASH_NUMB": 1, "YEAR": 2002, "LAT": 42.3, "LON": -71.1, "WEATH_COND_DESCR": "Clear"},
        {"CRASH_NUMB": 2, "YEAR": 2002, "LAT": "", "LON": "", "WEATH_COND_DESCR": "Clear"},
    ])
    write_year(tmp_path, 2003, [
        # CRASH_NUMB repeats; a quote inside a value (real MassDOT LANDMARKs have them) must still read
        {"CRASH_NUMB": 2, "YEAR": 2003, "LAT": 42.0, "LON": -70.5, "WEATH_COND_DESCR": 'OF "SIGN", N'},
    ])
    con = duckdb.connect()
    inspect_ma.load(con, tmp_path)
    return con


def test_year_table_counts_missing_locations(tmp_path):
    assert make(tmp_path).execute("SELECT count(*) FROM ma").fetchone()[0] == 3
    assert inspect_ma.year_table(make(tmp_path)) == [("2002", 2, 1, 50.0), ("2003", 1, 0, 0.0)]


def test_column_facts_and_report(tmp_path):
    con = make(tmp_path)
    weather = next(f for f in inspect_ma.column_facts(con) if f[0] == "WEATH_COND_DESCR")
    assert weather == ("WEATH_COND_DESCR", 100.0, 2, [("Clear", 2), ('OF "SIGN", N', 1)])
    inspect_ma.write_report(con, tmp_path)
    report = (tmp_path / "RAW_FACTS.md").read_text(encoding="utf-8")
    assert "**3 crashes**" in report
    assert "appear more than once: **1**" in report
