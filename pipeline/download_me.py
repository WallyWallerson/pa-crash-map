# Downloads every Maine crash from MaineDOT's public crash layer on ArcGIS Online (no account needed).
#
#   python -m pipeline.download_me            # all years, skips years already downloaded
#   python -m pipeline.download_me 2026       # only this year (re-downloads it)
#
# Source: "MaineDOT Crash Locations - 10 Years Complete" (docs/me/DATA_NOTES.md), one row per crash, refreshed every Sunday.
# Never asked for: REPORT_NUMBER (the police case number), the reporting police agency, and the number of people involved.
# Saves data/raw/me/crashes_<YEAR>.csv.gz, and two MaineDOT lists that put names to the crash data's numbers: nodes.csv.gz (each
# intersection) and roads.csv.gz (each piece of public road). Everything is checked against the service's own count.
import csv
import gzip
import sys
from datetime import date
from pathlib import Path

from pipeline.download_ct import download_year
from pipeline.download_ma import get_json

LAYER = ("https://services1.arcgis.com/RbMX0mRVOFNTdLzd/arcgis/rest/services/"
         "Crashes_Attributes_10_Year_and_Current_Year_Test_View/FeatureServer/44")
LISTS = {
    "nodes": ("https://services1.arcgis.com/RbMX0mRVOFNTdLzd/arcgis/rest/services/MaineDOT_Node_Type/FeatureServer/25",
              ["NODE_ID", "PRIMARYNODE", "NODE_DESCR", "NODE_TYPE", "NODE_TYPE_DETAIL", "LATITUDE", "LONGITUDE"]),
    "roads": ("https://gis.maine.gov/mapservices/rest/services/dot/MaineDOT_OpenData/MapServer/52",
              ["link_id", "prirtecode", "prim_bmp", "prim_emp", "strtname", "towncode"]),
}
OUT = Path("data/raw/me")
YEARS = range(2016, date.today().year + 1)
FIELDS = ["CRASH_ID", "ACCIDENT_DATE", "ACCIDENT_YEAR", "ACCIDENT_MONTH_NUM", "ACCIDENT_DAY_OF_WEEK_NUM", "ACCIDENT_TIME", "ACCIDENT_HOUR",
          "COUNTY_CODE", "COUNTY_NAME", "TOWN_CODE", "TOWN_NAME", "PRIMARY_ROUTE_NAME", "PRIMARY_ROUTE_NUMBER", "PRIMARY_ROUTE_MP", "ELEMENT_ID", "LATITUDE", "LONGITUDE", "LOCATION_TYPE", "CRASH_NODE_ID", "NODE_ID",
          "INJURY_LEVEL", "NO_OF_K_INJ", "NO_OF_A_INJ", "UNIT_COUNT", "FARS_YN", "BICYCLE_YN", "PED_YN", "MOTORCYCLE_YN",
          "STATE_URBAN_RURAL", *[f"{f}{end}" for f in ("TYPE_OF_CRASH", "TYPE_OF_LOCATION", "WEATHER_CONDITION", "LIGHT_CONDITION", "ROAD_SURF_COND",
                                 "SCHOOL_BUS_RELATED", "WORKZONE_IN_OR_NEAR", "DRIVER_ACTION1_UNIT1", "DRIVER_ACTION2_UNIT1", "DRIVER_ACTION1_UNIT2",
                                 "DRIVER_ACTION2_UNIT2") for end in ("", "_DESCR")]]


def download_list(name: str, folder: Path = OUT, fetch=get_json) -> int:
    """Saves one of LISTS and returns its number of rows; raises if the service counts a different number."""
    layer, fields = LISTS[name]
    expected = fetch({"where": "1=1", "returnCountOnly": "true"}, url=layer + "/query")["count"]
    rows, last = [], -1
    while page := fetch({"where": f"OBJECTID > {last}", "outFields": ",".join(["OBJECTID", *fields]), "orderByFields": "OBJECTID",
                         "returnGeometry": "false"}, url=layer + "/query")["features"]:
        rows += [[p["attributes"][f] for f in fields] for p in page]
        last = page[-1]["attributes"]["OBJECTID"]
    if len(rows) != expected:
        raise RuntimeError(f"{name}: the service says {expected:,} rows but we got {len(rows):,}")
    with gzip.open(folder / f"{name}.csv.gz", "wt", newline="", encoding="utf-8") as f:
        csv.writer(f).writerows([fields, *rows])
    return len(rows)


def main(argv: list[str]) -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    for name in LISTS:
        if argv or not (OUT / f"{name}.csv.gz").exists():
            print(f"{name}: {download_list(name):,} rows", flush=True)
    for year in [int(a) for a in argv] or YEARS:
        if not argv and (OUT / f"crashes_{year}.csv.gz").exists():
            print(f"{year}: already downloaded, skipping")
            continue
        print(f"{year}: {download_year(year, OUT, layer=LAYER, year_field='ACCIDENT_YEAR', fields=FIELDS):,} crashes", flush=True)


if __name__ == "__main__":
    main(sys.argv[1:])
