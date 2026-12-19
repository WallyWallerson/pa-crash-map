"""Reading PennDOT's miles-driven table (pipeline/miles.py). Text shaped like `pdftotext -raw` output."""

import csv

import pytest

from pipeline import codes, miles

TEXT = """PA Highway Statistics 2025
COUNTY
PENNDOT
DVMT
01 ADAMS 2,163,380 10,839 0 0 215,014 2,389,233
02 ALLEGHENY 14,703,651 5,416 1,043,075 0 4,898,593 20,650,735
TOTAL 16,867,031 16,255 1,043,075 0 5,113,607 23,039,968
*Includes State and Federal Agency Miles"""


def test_reads_each_county_total_and_the_statewide_total():
    found, total = miles.parse(TEXT)
    assert found == {1: 2_389_233, 2: 20_650_735}
    assert total == 23_039_968


def test_a_row_that_does_not_add_up_stops_it():
    with pytest.raises(AssertionError, match="doesn't add up"):
        miles.parse(TEXT.replace("2,389,233", "2,389,234"))


def test_a_county_number_that_does_not_match_the_crash_data_stops_it():
    with pytest.raises(AssertionError, match="in the crash data"):
        miles.parse(TEXT.replace("01 ADAMS", "01 BERKS"))


def test_the_checked_in_csv_has_every_county_for_every_year():
    with miles.CSV.open() as f:
        rows = list(csv.DictReader(f))
    assert len(rows) == len(miles.YEARS) * 67
    for year in miles.YEARS:
        assert {int(r["county"]) for r in rows if int(r["year"]) == year} == set(codes.COUNTY)
    assert all(int(r["daily_miles"]) > 0 for r in rows)
