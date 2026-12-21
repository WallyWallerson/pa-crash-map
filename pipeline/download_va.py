# Downloads every Virginia crash from VDOT's public map services (no account needed).
#
#   python -m pipeline.download_va            # all years, skips years already downloaded
#   python -m pipeline.download_va 2025 2026  # only these years (re-downloads them)
#
# VDOT keeps the years in two services that don't overlap (docs/va/DATA_NOTES.md): "CrashData" has 2009-2016, written in
# words, and "Full_Crash" has 2017 to now, written in codes. pipeline/build_va.py joins them.
# Only layer 0 ("CrashData_Basic") is read. Layer 1 holds each person's age and gender. The police case number
# (LOCAL_CASE_CD) and the crash diagram page are never asked for.
# Saves data/raw/va/crashes_<YEAR>.csv.gz, after checking that the rows equal the service's own count for that year.
import json
import sys
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from pathlib import Path

from pipeline.download_ct import download_year
from pipeline.download_ma import get_json

SERVICES = "https://services.arcgis.com/p5v98VHDX9Atv3l7/ArcGIS/rest/services"
OLD, NEW = f"{SERVICES}/CrashData/FeatureServer/0", f"{SERVICES}/Full_Crash/FeatureServer/0"
FIRST_NEW = 2017  # the first year in Full_Crash
OUT = Path("data/raw/va")
FIELDS = ["DOCUMENT_NBR", "CRASH_YEAR", "CRASH_DT", "CRASH_MILITARY_TM", "CRASH_SEVERITY", "K_PEOPLE", "A_PEOPLE", "B_PEOPLE",
          "C_PEOPLE", "PERSONS_INJURED", "VEH_COUNT", "COLLISION_TYPE", "WEATHER_CONDITION", "LIGHT_CONDITION",
          "ROADWAY_SURFACE_COND", "ROADWAY_ALIGNMENT", "INTERSECTION_TYPE", "WORK_ZONE_RELATED", "SCHOOL_ZONE",
          "FIRST_HARMFUL_EVENT", "ALCOHOL_NOTALCOHOL", "BELTED_UNBELTED", "BIKE_NONBIKE", "DISTRACTED_NOTDISTRACTED", "ANIMAL",
          "DROWSY_NOTDROWSY", "DRUG_NODRUG", "HITRUN_NOT_HITRUN", "LGTRUCK_NONLGTRUCK", "MOTOR_NONMOTOR", "PED_NONPED",
          "SPEED_NOTSPEED", "SENIOR_NOTSENIOR", "YOUNG_NOTYOUNG", "NIGHT", "RD_TYPE", "AREA_TYPE", "SYSTEM", "FUN",
          "INTERSECTION_ANALYSIS", "JURIS_CODE", "PHYSICAL_JURIS", "ROUTE_OR_STREET_NM", "RTE_NM", "NODE", "OFFSET"]


def save_codes(folder: Path = OUT, fetch=get_json) -> None:
    """codes.json: what each of Full_Crash's codes means, in VDOT's own words."""
    fields = fetch({}, url=NEW)["fields"]
    codes = {f["name"]: {str(c["code"]): c["name"] for c in f["domain"]["codedValues"]}
             for f in fields if f["name"] in FIELDS and (f.get("domain") or {}).get("codedValues")}
    (folder / "codes.json").write_text(json.dumps(codes, indent=1, ensure_ascii=False), encoding="utf-8")


def one_year(year: int) -> str:
    rows = download_year(year, OUT, layer=NEW if year >= FIRST_NEW else OLD, year_field="CRASH_YEAR", fields=FIELDS)
    return f"{year}: {rows:,} crashes"


def main(argv: list[str]) -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    save_codes()
    years = [int(a) for a in argv] or [y for y in range(2009, date.today().year + 1) if not (OUT / f"crashes_{y}.csv.gz").exists()]
    with ThreadPoolExecutor(4) as pool:  # 4 years at a time: 2 million rows take a while, 2,000 per request
        for line in pool.map(one_year, years):
            print(line, flush=True)


if __name__ == "__main__":
    main(sys.argv[1:])
