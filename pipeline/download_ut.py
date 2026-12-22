# Downloads every Utah crash from UDOT's public map service "Crash Locations" (no account needed).
#
#   python -m pipeline.download_ut            # all years, skips years already downloaded
#   python -m pipeline.download_ut 2025       # only this year (re-downloads it)
#
# Every year is its own layer. The times come in UTC; in Utah's own time each layer runs from January 1 to December 30, so
# December 31 is missing in every year (docs/ut/DATA_NOTES.md). Saves data/raw/ut/crashes_<YEAR>.csv.gz, after checking that
# the rows equal the service's own count for that layer.
import sys
from pathlib import Path

from pipeline.download_ct import download_year
from pipeline.download_ma import get_json

# The same service also answers on maps.udot.utah.gov, but that address refuses Python's requests (checked 2026-12-22).
SERVICE = "https://central.udot.utah.gov/central/rest/services/TrafficAndSafety/Crash_Locations/MapServer"
OUT = Path("data/raw/ut")
FIELDS = ["CRASH_ID", "CRASH_DATETIME", "COUNTY_NAME", "MAIN_ROAD_NAME", "ROUTE", "START_ACCUM", "ROUTE_DIRECTION",
          "ROADWAY_TYPE_CD", "RAMP_ID", "LOCATION_DESC", "CRASH_SEVERITY_DESC", "LIGHT_CONDITION_DESC",
          "WEATHER_CONDITION_DESC", "MANNER_COLLISION_DESC", "ROADWAY_SURF_CONDITION_DESC", "ROADWAY_JUNCT_FEATURE_DESC",
          "WORK_ZONE_RELATED_YNU", "HORIZONTAL_ALIGNMENT_DESC", "NUMBER_VEHICLES_INVOLVED", "FIRST_HARMFUL_EVENT_DESC",
          "NUMBER_FATALITIES", "NUMBER_FOUR_INJURIES", "NUMBER_THREE_INJURIES", "NUMBER_TWO_INJURIES", "NUMBER_ONE_INJURIES",
          "PEDESTRIAN_INVOLVED", "BICYCLIST_INVOLVED", "MOTORCYCLE_INVOLVED", "DUI", "AGGRESSIVE_DRIVING",
          "DISREGARD_TRAFFIC_CONTROL_DEV", "DISTRACTED_DRIVING", "DROWSY_DRIVING", "SPEED_RELATED", "IMPROPER_RESTRAINT",
          "UNRESTRAINED", "WILD_ANIMAL_RELATED", "DOMESTIC_ANIMAL_RELATED", "ROADWAY_DEPARTURE", "OVERTURN_ROLLOVER",
          "COMMERCIAL_MOTOR_VEH_INVOLVED", "TEENAGE_DRIVER_INVOLVED", "OLDER_DRIVER_INVOLVED", "SINGLE_VEHICLE",
          "TRAIN_INVOLVED", "RAILROAD_CROSSING", "TRANSIT_VEHICLE_INVOLVED", "HIT_AND_RUN", "FUNCTIONAL_CLASS",
          "CURRENT_AS_OF_DATE"]


def layers(fetch=get_json) -> dict[int, int]:
    """{year: layer number}, read from the layers' names, so a new year needs no change here."""
    found = {int(layer["name"][-4:]): layer["id"] for layer in fetch({}, url=SERVICE)["layers"]
             if layer["name"].startswith("Crash Locations 20")}
    if not found:
        raise RuntimeError("UDOT's service has no layer named 'Crash Locations <year>' any more")
    return dict(sorted(found.items()))


def main(argv: list[str]) -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    for year, layer in layers().items():
        if (str(year) not in argv) if argv else (OUT / f"crashes_{year}.csv.gz").exists():
            continue
        print(f"{year}: {download_year(year, OUT, layer=f'{SERVICE}/{layer}', fields=FIELDS, where='1=1'):,} crashes", flush=True)


if __name__ == "__main__":
    main(sys.argv[1:])
