"""Downloads California's crashes from the California Highway Patrol's CCRS files on data.ca.gov (no account needed).

Run from the project folder:   python -m pipeline.download_ca            # all years, skips years already downloaded
                               python -m pipeline.download_ca 2025 2026  # only these years (downloads them again)

Source: "California Crash Reporting System (CCRS)", one "Crashes" file per year (docs/ca/DATA_NOTES.md).
Only the Crashes files: the Parties and InjuredWitnessPassengers files describe people, so they are never asked for.
The file is read while it comes in, and only the columns in COLUMNS are written to the disk. Police report numbers,
patrol areas, evidence numbers and written notes are thrown away on the way.
Saves data/raw/ca/crashes_<YEAR>.csv.gz and row_counts.csv. Every year is checked against data.ca.gov's own count.
"""

import csv
import gzip
import io
import json
import sys
import urllib.request
from collections import Counter
from datetime import datetime
from pathlib import Path

API = "https://data.ca.gov/api/3/action/"
OUT = Path("data/raw/ca")
COLUMNS = ["Collision Id", "Report Version", "Is Preliminary", "NCIC Code", "Crash Date Time", "Crash Time Description", "City Name",
           "City Is Active", "City Is Incorporated", "County Code", "Collision Type Code", "Collision Type Description", "Day Of Week", "HitRun", "IsDeleted", "IsHighwayRelated",
           "IsTowAway", "MotorVehicleInvolvedWithCode", "MotorVehicleInvolvedWithDesc", "NumberInjured", "NumberKilled", "Weather 1",
           "Weather 2", "Road Condition 1", "Road Condition 2", "Special Condition", "LightingCode", "LightingDescription", "Latitude",
           "Longitude", "MilepostDirection", "MilepostDistance", "MilepostMarker", "MilepostUnitOfMeasure", "PedestrianActionCode",
           "PedestrianActionDesc", "Primary Collision Factor Code", "Primary Collision Factor Violation", "PrimaryRoad", "RoadwaySurfaceCode",
           "SecondaryDirection", "SecondaryDistance", "SecondaryRoad", "SecondaryUnitOfMeasure", "TrafficControlDeviceCode",
           "IsCountyRoad", "IsFreeway"]
# Our own extra column: 1 for the first row of a police report, 2 for a second row of the same one... The report number itself is not kept.
COPY = "report_copy"


def files() -> dict[int, dict]:
    """{year: the file's entry on the dataset page}. Read from the page itself, so a changed link is no problem."""
    with urllib.request.urlopen(API + "package_show?id=ccrs", timeout=60) as r:
        found = json.load(r)["result"]
    if (found["license_title"], found["rights"]) != ("Other (Public Domain)", "No restrictions on public use"):
        raise SystemExit(f"The license changed: {found['license_title']!r}, {found['rights']!r}. Read it before you go on.")
    return {int(f["name"][8:]): f for f in found["resources"] if f["name"].startswith("Crashes_")}


def save_columns(lines, path: Path) -> int:
    """Copies COLUMNS of a CSV (an iterable of text lines) to a .csv.gz and returns the number of rows."""
    rows = csv.reader(lines)
    header = [name.strip() for name in next(rows)]  # the headers have stray tabs and spaces
    if missing := [c for c in [*COLUMNS, "Report Number"] if c not in header]:
        raise SystemExit(f"California's file has no column {missing} any more. Check the new layout (docs/ca/DATA_NOTES.md).")
    at = [header.index(c) for c in COLUMNS]
    ncic, report = header.index("NCIC Code"), header.index("Report Number")
    seen: Counter = Counter()
    n = 0
    part = path.with_suffix(".part")
    with gzip.open(part, "wt", newline="", encoding="utf-8") as f:
        out = csv.writer(f)
        out.writerow([*COLUMNS, COPY])
        for row in rows:
            if len(row) != len(header):
                raise RuntimeError(f"row {n + 1} has {len(row)} columns instead of {len(header)}")
            key = (row[ncic], row[report].strip().upper())
            seen[key] += 1
            out.writerow([*(row[i] for i in at), seen[key] if key[1] else 1])
            n += 1
    part.replace(path)
    return n


def server_count(entry: dict) -> int:
    with urllib.request.urlopen(f"{API}datastore_search?limit=0&resource_id={entry['id']}", timeout=90) as r:
        return json.load(r)["result"]["total"]


def main(argv: list[str]) -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    log = OUT / "row_counts.csv"
    counts = {}
    if log.exists():
        with log.open(newline="") as f:
            counts = {int(r["year"]): r for r in csv.DictReader(f)}
    entries = files()
    for year in [int(a) for a in argv] or sorted(entries):
        path = OUT / f"crashes_{year}.csv.gz"
        if not argv and path.exists():
            print(f"{year}: already downloaded, skipping")
            continue
        expected = server_count(entries[year])
        with urllib.request.urlopen(entries[year]["url"], timeout=300) as r:
            n = save_columns(io.TextIOWrapper(r, encoding="utf-8-sig", newline=""), path)
        if n != expected:
            path.unlink()
            raise RuntimeError(f"{year}: data.ca.gov counts {expected:,} rows but we got {n:,}. The file is replaced every evening: try again later.")
        counts[year] = {"year": year, "rows": n, "file_updated": entries[year]["last_modified"][:19], "downloaded": datetime.now().isoformat(timespec="seconds")}
        with log.open("w", newline="") as f:
            w = csv.DictWriter(f, ["year", "rows", "file_updated", "downloaded"])
            w.writeheader()
            w.writerows(counts[y] for y in sorted(counts))
        print(f"{year}: {n:,} crashes, {path.stat().st_size / 1e6:.0f} MB", flush=True)


if __name__ == "__main__":
    main(sys.argv[1:])
