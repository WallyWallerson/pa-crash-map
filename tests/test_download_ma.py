# Tests for pipeline/download_ma.py (Stage MA-1). No internet: a fake MassDOT service answers instead.
import csv
import gzip

import pytest

from pipeline import download_ma as dl


def fake_service(crashes: dict[int, list[dict]], claimed: dict[int, int] | None = None):
    """Pretends to be MassDOT's layer. claimed lets a test make the service lie about a year's count."""
    calls = []

    def fetch(params, url=dl.LAYER + "/query"):
        calls.append(params)
        if url == dl.LAYER:  # layer info
            return {"fields": [{"name": n} for n in ["OBJECTID", "CRASH_NUMB", "RMV_DOC_IDS", "SHAPE", "YEAR"]]}
        if "outStatistics" in params:
            return {"features": [{"attributes": {"YEAR": str(y), "n": len(r)}} for y, r in crashes.items()]}
        year = int(params["where"].split("'")[1])
        if params.get("returnCountOnly"):
            return {"count": (claimed or {}).get(year, len(crashes[year]))}
        last = int(params["where"].split(">")[1])
        later = [r for r in crashes[year] if r["OBJECTID"] > last]
        return {"features": [{"attributes": r} for r in later[: params["resultRecordCount"]]]}

    fetch.calls = calls
    return fetch


def year_rows(year, n, start=1):
    return [{"OBJECTID": start + i, "CRASH_NUMB": 1000 + start + i, "RMV_DOC_IDS": "secret", "YEAR": str(year)}
            for i in range(n)]


def read(path):
    with gzip.open(path, "rt", newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def test_private_ids_and_shape_are_never_kept():
    assert dl.field_names(fake_service({})) == ["OBJECTID", "CRASH_NUMB", "YEAR"]


def test_pages_through_more_than_one_page(tmp_path, monkeypatch):
    monkeypatch.setattr(dl, "PAGE", 2)  # tiny pages, so 5 rows need 3 pages
    fetch = fake_service({2025: year_rows(2025, 5)})
    fields = dl.field_names(fetch)
    assert dl.download_year(2025, fields, tmp_path, fetch) == (5, 5)
    saved = read(tmp_path / "crashes_2025.csv.gz")
    assert [r["OBJECTID"] for r in saved] == ["1", "2", "3", "4", "5"]  # none skipped, none repeated
    assert "RMV_DOC_IDS" not in saved[0]
    assert not list(tmp_path.glob("*.part"))


def test_a_count_mismatch_fails_and_leaves_no_file(tmp_path):
    fetch = fake_service({2024: year_rows(2024, 3)}, claimed={2024: 4})
    with pytest.raises(RuntimeError, match="says 4 crashes but we got 3"):
        dl.download_year(2024, ["OBJECTID", "YEAR"], tmp_path, fetch)
    assert list(tmp_path.iterdir()) == []  # no half-finished year left behind


def test_years_come_from_the_service():
    fetch = fake_service({2003: year_rows(2003, 1), 2002: year_rows(2002, 2)})
    assert dl.all_years(fetch) == [2002, 2003]


def test_row_counts_file_keeps_earlier_years(tmp_path):
    dl.write_counts({2002: (10, 10)}, tmp_path)
    dl.write_counts({2003: (20, 20)}, tmp_path)
    with open(tmp_path / "row_counts.csv", newline="") as f:
        lines = list(csv.DictReader(f))
    assert [(r["year"], r["massdot_count"], r["rows_saved"]) for r in lines] == [("2002", "10", "10"), ("2003", "20", "20")]
