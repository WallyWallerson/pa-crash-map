# Downloads every Vermont crash from the map layer behind the state's Public Crash Data Query Tool (no account needed).
#
#   python -m pipeline.download_vt            # all years, skips years already downloaded
#   python -m pipeline.download_vt 2026       # only this year (re-downloads it)
#
# Source: Vermont Agency of Transportation (VTrans), docs/vt/DATA_NOTES.md. The tool's own "Download" button saves at most
# 2,000 crashes, so this reads the same layer page by page. Never saved: the police agency and the report number.
# Saves data/raw/vt/crashes_<YEAR>.csv.gz, after checking that the rows equal the layer's own count for that year, and
# repeats_<YEAR>.csv: the rows that share a report number, as pairs of row numbers.
import csv
import json
import sys
from pathlib import Path

from pipeline.download_ct import download_year
from pipeline.download_ma import get_json

LAYER = "https://services1.arcgis.com/NXmBVyW5TaiCXqFs/arcgis/rest/services/CrashPQT/FeatureServer/0"
OUT = Path("data/raw/vt")
YEARS = range(2010, 2027)
YEAR_FIELD = "EXTRACT(YEAR FROM ACCIDENTDATE)"
# OBJECTID is only a row number: the state makes the layer again every night.
FIELDS = ["OBJECTID", "ACCIDENTDATE", "InjuryType", "NonReportableAddress", "CITYORTOWNid", "CITYORTOWN", "STREETADDRESS", "INTERSECTIONWITH",
          "AOTROUTE", "RoadGroup", "RoadCharacteristics", "DirOfCollision", "Animal", "Impairment", "Involving", "Weather", "DayNight",
          "SurfaceCondition", "RoadCondition", "HOWMAPPED", "LATITUDE", "LONGITUDE"]


def repeats(year: int, fetch=get_json) -> list[tuple[int, int]]:
    """[(group, OBJECTID)] of the rows whose report number is used twice in this year. The number itself isn't kept."""
    url, where = LAYER + "/query", f"{YEAR_FIELD} = {year}"
    count = json.dumps([{"statisticType": "count", "onStatisticField": "OBJECTID", "outStatisticFieldName": "n"}])
    twice = [row["attributes"]["REPORTNUMBER"] for row in fetch(
        {"where": where, "groupByFieldsForStatistics": "REPORTNUMBER", "outStatistics": count, "having": "count(OBJECTID) > 1"}, url=url)["features"]]
    rows = []
    for start in range(0, len(twice), 50):
        names = ", ".join("'" + n.replace("'", "''") + "'" for n in twice[start:start + 50])
        rows += [row["attributes"] for row in fetch({"where": f"{where} AND REPORTNUMBER in ({names})", "outFields": "OBJECTID,REPORTNUMBER",
                                                     "returnGeometry": "false"}, url=url)["features"]]
    return sorted((twice.index(r["REPORTNUMBER"]), r["OBJECTID"]) for r in rows)


def main(argv: list[str]) -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    edited = lambda: get_json({}, url=LAYER)["editingInfo"]["dataLastEditDate"]  # noqa: E731
    for year in [int(a) for a in argv] or YEARS:
        if not argv and (OUT / f"crashes_{year}.csv.gz").exists():
            print(f"{year}: already downloaded, skipping")
            continue
        before = edited()
        rows = download_year(year, OUT, layer=LAYER, year_field=YEAR_FIELD, fields=FIELDS)
        pairs = repeats(year)
        if edited() != before:
            (OUT / f"crashes_{year}.csv.gz").unlink()
            raise RuntimeError(f"{year}: Vermont updated its data during the download. Run this again.")
        with (OUT / f"repeats_{year}.csv").open("w", newline="") as f:
            csv.writer(f).writerows([("pair", "OBJECTID"), *pairs])
        print(f"{year}: {rows:,} rows, equal to the layer's own count; {len(pairs)} share a report number", flush=True)


if __name__ == "__main__":
    main(sys.argv[1:])
