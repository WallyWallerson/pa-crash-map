# Downloads New Hampshire's fatal crashes from the national FARS files (U.S. NHTSA, no account needed), years 2021-2024:
#
#   python -m pipeline.download_nh
#
# New Hampshire publishes no file with every crash (docs/nh/DATA_NOTES.md), so this is the backup: fatal crashes only.
# The years are the ones the all-states map opens on. Only the crash table is read, never the ones about people or vehicles.
# If the state gives us a file with all its crashes, this step and build_nh.py are what it replaces.
from pathlib import Path

from pipeline.download_ny import YEARS, fars

OUT = Path("data/raw/nh")
STATE = "33"  # New Hampshire's number in FARS


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    for year in YEARS:
        target = OUT / f"fars_{year}.csv.gz"
        print(f"{target.name}: {'already downloaded' if target.exists() else f'{fars(year, target, STATE):,} fatal crashes'}", flush=True)


if __name__ == "__main__":
    main()
