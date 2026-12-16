# Tests for pipeline/build.py, using tiny made-up CSV files (NOT real crashes) that each hit one tricky case.
import csv

import duckdb

from pipeline import build, codes

CRASH_HEADER = build.CRASH_EXTRA + list(build.CRASH_COLUMNS)
FLAG_HEADER = ["CRN"] + list(codes.FLAGS)


def write_csv(path, header, rows):
    """Write rows (dicts) to a CSV; any column a row doesn't mention gets "0"."""
    with path.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=header)
        w.writeheader()
        for row in rows:
            w.writerow({col: row.get(col, "0") for col in header})


def crash(crn, year, **values):
    base = {"CRN": crn, "CRASH_YEAR": year, "CRASH_MONTH": "5", "DAY_OF_WEEK": "1", "HOUR_OF_DAY": "07",
            "COUNTY": "22", "MUNICIPALITY": "22301", "URBAN_RURAL": "2", "WEATHER1": "03",
            "DEC_LATITUDE": "40.27", "DEC_LONGITUDE": "-76.88"}  # a point in Harrisburg
    return base | values


def make_raw(tmp_path):
    folder = tmp_path / "raw" / "unzipped" / "fake"
    folder.mkdir(parents=True)
    # Crash A is in BOTH years' files: the newer file's copy must win.
    write_csv(folder / "CRASH_2023.csv", CRASH_HEADER, [crash("A", "2023")])
    write_csv(folder / "CRASH_2024.csv", CRASH_HEADER, [
        crash("A", "2024", WEATHER1="3"),                         # "3" and "03" must mean the same thing
        crash("B", "2024", DEC_LATITUDE="", DEC_LONGITUDE=""),     # no location
        crash("C", "2024", DEC_LATITUDE="39.0", DEC_LONGITUDE="-75.0"),  # outside Pennsylvania
        crash("D", "2024", HOUR_OF_DAY="99", MAX_SEVERITY_LEVEL="1", FATAL_COUNT="2"),  # unknown hour, fatal
    ])
    write_csv(folder / "FLAGS_2023.csv", FLAG_HEADER, [{"CRN": "A"}])
    write_csv(folder / "FLAGS_2024.csv", FLAG_HEADER,
              [{"CRN": "A", "SPEEDING": "1.0"}, {"CRN": "B"}, {"CRN": "C"}, {"CRN": "D"}])
    # Crash A is at an intersection: 3 ROADWAY rows, one name repeated.
    write_csv(folder / "ROADWAY_2024.csv", build.ROADWAY_COLUMNS, [
        {"CRN": "A", "RDWY_SEQ_NUM": "3", "STREET_NAME": "MAIN ST"},
        {"CRN": "A", "RDWY_SEQ_NUM": "4", "STREET_NAME": "2ND ST"},
        {"CRN": "A", "RDWY_SEQ_NUM": "5", "STREET_NAME": "MAIN ST"},
        {"CRN": "D", "RDWY_SEQ_NUM": "3", "STREET_NAME": "US 22"},
    ])
    return tmp_path / "raw"


def test_build_one_row_per_crash(tmp_path):
    stats = build.build(raw=make_raw(tmp_path), processed=tmp_path / "out", report=None)
    rows = {r[0]: r for r in duckdb.sql(
        f"select crn, year, location_status, hour, weather1, street, speeding, fatal_count "
        f"from '{(tmp_path / 'out' / 'crashes.parquet').as_posix()}'").fetchall()}

    assert sorted(rows) == ["A", "B", "C", "D"]  # 5 raw rows, 4 crashes
    assert stats["crash_duplicates"] == 1
    assert rows["A"][1] == 2024  # newest file's copy kept
    assert [rows[c][2] for c in "ABCD"] == ["ok", "missing", "outside_pa", "ok"]
    assert rows["A"][3] == 7 and rows["D"][3] is None  # "07" -> 7; 99 -> unknown
    assert rows["A"][4] == 3  # weather "3" -> 3
    assert rows["A"][5] == "MAIN ST & 2ND ST"  # intersection: 2 names, no repeats
    assert rows["B"][5] is None  # no ROADWAY row
    assert rows["A"][6] == 1  # flag "1.0" -> 1
    assert stats["by_year"] == [(2024, 4, 1, 1, 2, 2, 1)]  # crashes, missing, outside, on map, deaths, fatal crashes
