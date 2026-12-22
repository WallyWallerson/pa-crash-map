# Downloads Rhode Island's fatal crashes from the national FARS files (U.S. NHTSA, no account needed), years 2021-2024:
#
#   python -m pipeline.download_ri
#
# Rhode Island has no official crash data page yet (docs/ri/DATA_NOTES.md), so this is the backup: fatal crashes only.
# Only the crash table is read, never the ones about people or vehicles.
from pathlib import Path

from pipeline.download_ny import YEARS, fars

OUT = Path("data/raw/ri")
STATE = "44"  # Rhode Island's number in FARS


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    for year in YEARS:
        target = OUT / f"fars_{year}.csv.gz"
        print(f"{target.name}: {'already downloaded' if target.exists() else f'{fars(year, target, STATE):,} fatal crashes'}", flush=True)


if __name__ == "__main__":
    main()
