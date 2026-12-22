# Downloads every Connecticut crash from the public map service of the University of Connecticut and CTDOT
# (no account needed).
#
#   python -m pipeline.download_ct            # all years, skips years already downloaded
#   python -m pipeline.download_ct 2025       # only this year (re-downloads it)
#
# Source: layer 0 ("Crash"), one row per crash. The service's vehicle and person layers are never read: the person
# layer holds each person's age and gender (docs/ct/DATA_NOTES.md).
# Saves data/raw/ct/crashes_<YEAR>.csv.gz, after checking that the rows equal the service's own count for that year.
import csv
import gzip
import sys
from pathlib import Path

from pipeline.download_ma import get_json

LAYER = "https://gis.cti.uconn.edu/arcgis/rest/services/Crash_Dashboards/ConnecticutCrash/FeatureServer/0"
OUT = Path("data/raw/ct")
PAGE = 2000  # the most rows this layer returns per request ("maxRecordCount")
# 2026 stays out: its reports arrive months late (8,179 crashes in July, 778 in December, checked 2026-12-21).
YEARS = range(2015, 2026)
FIELDS = ["CrashID", "CrashDateYear", "CrashDateMonth", "DayofWeekNumeric", "CrashTimeHour", "CrashTownName", "NameOfRoadway",
          "NameOfIntersectingRoadway", "CrashSeverity", "MostSevereInjury", "WeatherCondition", "FirstHarmfulEvent",
          "SchoolBusRelated", "MannerOfCrashCollisionImpact", "TypeOfIntersection", "LightCondition",
          "TrafficSurfaceCondition", "IsCrashRelatedToAWorkZone"]


def download_year(year: int, folder: Path = OUT, fetch=get_json, layer: str = LAYER, year_field: str = "CrashDateYear",
                  fields: list[str] = FIELDS, where: str = "") -> int:
    """Saves one year and returns its number of crashes; raises if the service counts a different number.
    Other states use it too, with their own layer and fields. `where` replaces the year test (Utah: one layer per year)."""
    where, url = where or f"{year_field} = {year}", layer + "/query"
    expected = fetch({"where": where, "returnCountOnly": "true"}, url=url)["count"]
    final = folder / f"crashes_{year}.csv.gz"
    part = final.with_suffix(".part")  # a temporary name until it's complete
    saved, last = 0, -1
    with gzip.open(part, "wt", newline="", encoding="utf-8") as f:
        out = csv.writer(f)
        out.writerow([*fields, "lon", "lat"])
        # "the next 2,000 after the last one I got", so no row is skipped or repeated between pages
        while page := fetch({"where": f"{where} AND OBJECTID > {last}", "outFields": ",".join(dict.fromkeys(["OBJECTID", *fields])),
                             "orderByFields": "OBJECTID", "resultRecordCount": PAGE, "outSR": 4326}, url=url)["features"]:
            for row in page:
                point = row.get("geometry") or {}
                out.writerow([row["attributes"][name] for name in fields] + [point.get("x"), point.get("y")])
            saved += len(page)
            last = page[-1]["attributes"]["OBJECTID"]
    if saved != expected:
        part.unlink()
        raise RuntimeError(f"{year}: the service says {expected:,} crashes but we got {saved:,}")
    part.replace(final)
    return saved


def main(argv: list[str]) -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    for year in [int(a) for a in argv] or YEARS:
        if not argv and (OUT / f"crashes_{year}.csv.gz").exists():
            print(f"{year}: already downloaded, skipping")
            continue
        print(f"{year}: {download_year(year):,} crashes", flush=True)


if __name__ == "__main__":
    main(sys.argv[1:])
