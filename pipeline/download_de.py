# Downloads every Delaware crash from the state's public map service, FirstMap (no account needed).
#
#   python -m pipeline.download_de            # all years, skips years already downloaded
#   python -m pipeline.download_de 2025       # only this year (re-downloads it)
#
# Source: the Delaware Department of Safety and Homeland Security, one row per crash, no personal details
# (docs/de/DATA_NOTES.md). Saves data/raw/de/crashes_<YEAR>.csv.gz, after checking that the rows equal the service's
# own count for that year. "Non-Reportable" crashes are downloaded too; build_de.py leaves them out.
import sys
from pathlib import Path

from pipeline.download_ct import download_year

LAYER = "https://enterprise.firstmap.delaware.gov/arcgis/rest/services/Transportation/DE_Public_Crash_Data/MapServer/0"
OUT = Path("data/raw/de")
# 2026 stays out: the service publishes crashes six months late, so it holds only part of the year (checked 2026-12-21).
YEARS = range(2009, 2026)
# The codes' meanings are in the layer's /metadata page. OBJECTID is only a row number, not a crash number.
FIELDS = ["OBJECTID", "CRASH_DATE", "CRASH_TIME", "CRASH_DATETIME", "DAY_OF_WEEK", "CRASH_CLASS", "PRIV_PROP_COLL", "PED_INVOLVED",
          "BIKE_INVOLVED", "MC_INVOLVED", "ALCOHOL_INVOLVED", "DRUG_INVOLVED", "SEATBELT_USED", "SCHOOL_BUS_INVOLVED", "WORK_ZONE",
          "IMPACT", "ROAD_SURFACE", "LIGHT_COND", "WEATHER_1", "PRI_CONTRIB_CIRCUM", "COUNTY", "YEAR", "LATITUDE", "LONGITUDE"]


def main(argv: list[str]) -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    for year in [int(a) for a in argv] or YEARS:
        if not argv and (OUT / f"crashes_{year}.csv.gz").exists():
            print(f"{year}: already downloaded, skipping")
            continue
        print(f"{year}: {download_year(year, OUT, layer=LAYER, year_field='YEAR', fields=FIELDS):,} crashes", flush=True)


if __name__ == "__main__":
    main(sys.argv[1:])
