# Downloads every Massachusetts crash from MassDOT's public crash map service (no account needed).
#
#   python -m pipeline.download_ma            # all years, skips years already downloaded
#   python -m pipeline.download_ma 2025 2026  # only these years (re-downloads them)
#
# Source: MassDOT's "StatewideCrashesDashboard" layer 79, one row per crash, all years in one place:
#   https://gis.crashdata.dot.mass.gov/arcgis/rest/services/MassDOT/StatewideCrashesDashboard/MapServer/79
# The service hands out at most 1,000 rows per request, so we ask year by year, 1,000 rows at a time,
# and check that the rows we saved equal MassDOT's own count for that year.
# Saves data/raw/ma/crashes_<YEAR>.csv.gz and data/raw/ma/row_counts.csv (the proof nothing is missing).
import csv
import gzip
import json
import sys
import time
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

LAYER = ("https://gis.crashdata.dot.mass.gov/arcgis/rest/services/MassDOT/"
         "StatewideCrashesDashboard/MapServer/79")
OUT = Path("data/raw/ma")
PAGE = 1000  # the most rows this layer returns per request ("maxRecordCount")
# Never saved: IDs of the official RMV crash documents and police reports behind each crash.
# We don't need them and they point at records about real people.
DROP = {"RMV_DOC_IDS", "CRASH_RPT_IDS", "SHAPE"}  # SHAPE = map point; LAT/LON/X/Y columns already have it


def get_json(params: dict, url: str = LAYER + "/query", tries: int = 4) -> dict:
    """One request to the service. Retries a few times, because a 2-hour download will hit a network hiccup."""
    full = url + "?" + urllib.parse.urlencode({**params, "f": "json"})
    for attempt in range(1, tries + 1):
        try:
            with urllib.request.urlopen(full, timeout=120) as resp:
                data = json.load(resp)
            if "error" in data:  # the service says "error" inside a normal-looking answer
                raise RuntimeError(f"MassDOT service error: {data['error']}")
            return data
        except Exception as err:
            if attempt == tries:
                raise
            print(f"  request failed ({err}); trying again in {5 * attempt} s")
            time.sleep(5 * attempt)
    raise AssertionError("unreachable")


def field_names(fetch=get_json) -> list[str]:
    """Column names in the service's own order, minus the ones we never keep."""
    info = fetch({}, url=LAYER)
    return [f["name"] for f in info["fields"] if f["name"] not in DROP]


def count(year: int, fetch=get_json) -> int:
    """MassDOT's own count of crashes for one year (its YEAR column)."""
    return fetch({"where": f"YEAR = '{year}'", "returnCountOnly": "true"})["count"]


def rows(year: int, fields: list[str], fetch=get_json):
    """Every crash of one year, 1,000 at a time.

    We page by OBJECTID ("give me the next 1,000 after the last one I got") rather than by
    position, so a row can't be skipped or repeated between pages.
    """
    last = -1
    while True:
        page = fetch({
            "where": f"YEAR = '{year}' AND OBJECTID > {last}",
            "outFields": ",".join(fields),
            "orderByFields": "OBJECTID",
            "resultRecordCount": PAGE,
            "returnGeometry": "false",
        })["features"]
        if not page:
            return
        for feature in page:
            yield feature["attributes"]
        last = page[-1]["attributes"]["OBJECTID"]


def download_year(year: int, fields: list[str], folder: Path = OUT, fetch=get_json) -> tuple[int, int]:
    """Saves one year. Returns (MassDOT's count, rows we saved); raises if they differ."""
    expected = count(year, fetch)
    final = folder / f"crashes_{year}.csv.gz"
    part = final.with_suffix(".part")  # write to a temporary name, rename only when complete
    saved = 0
    with gzip.open(part, "wt", newline="", encoding="utf-8") as f:
        out = csv.DictWriter(f, fieldnames=fields, extrasaction="ignore")
        out.writeheader()
        for row in rows(year, fields, fetch):
            out.writerow(row)
            saved += 1
            if saved % 20_000 == 0:
                print(f"  {year}: {saved:,} / {expected:,}")
    if saved != expected:
        part.unlink()
        raise RuntimeError(f"{year}: MassDOT says {expected:,} crashes but we got {saved:,}")
    part.replace(final)
    return expected, saved


def all_years(fetch=get_json) -> list[int]:
    """Every value of MassDOT's YEAR column, so we never guess the year range."""
    stats = json.dumps([{"statisticType": "count", "onStatisticField": "OBJECTID", "outStatisticFieldName": "n"}])
    data = fetch({"where": "1=1", "groupByFieldsForStatistics": "YEAR", "outStatistics": stats})
    return sorted(int(f["attributes"]["YEAR"]) for f in data["features"])


def write_counts(results: dict[int, tuple[int, int]], folder: Path = OUT) -> None:
    """row_counts.csv: one line per year, plus when it was downloaded (open years change nightly)."""
    path = folder / "row_counts.csv"
    old = {}
    if path.exists():
        with open(path, newline="") as f:
            old = {int(r["year"]): r for r in csv.DictReader(f)}
    now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    for year, (expected, saved) in results.items():
        old[year] = {"year": year, "massdot_count": expected, "rows_saved": saved, "downloaded": now}
    with open(path, "w", newline="") as f:
        out = csv.DictWriter(f, fieldnames=["year", "massdot_count", "rows_saved", "downloaded"])
        out.writeheader()
        out.writerows(old[y] for y in sorted(old))


def main(argv: list[str]) -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    fields = field_names()
    years = [int(a) for a in argv] or all_years()
    for year in years:
        if not argv and (OUT / f"crashes_{year}.csv.gz").exists():
            print(f"{year}: already downloaded, skipping")
            continue
        print(f"{year}: downloading")
        write_counts({year: download_year(year, fields)})
    print("Done. Row counts are in", OUT / "row_counts.csv")


if __name__ == "__main__":
    main(sys.argv[1:])
