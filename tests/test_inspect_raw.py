# Tests for pipeline/inspect_raw.py (Stage 1).
from pipeline.inspect_raw import guess_encoding, table_name


def test_table_name_strips_year():
    assert table_name("CRASH_2024.csv") == "CRASH"
    assert table_name("FLAGS_2024.csv") == "FLAGS"  # PennDOT's file says FLAGS, the dictionary says FLAG


def test_guess_encoding():
    assert guess_encoding("Clear road".encode("utf-8")) == "utf-8"
    assert guess_encoding(b"\xef\xbb\xbfCRN") == "utf-8-sig"  # UTF-8 with a byte order mark
    assert guess_encoding("café".encode("cp1252")) == "cp1252"  # é as a single Windows byte isn't valid UTF-8
