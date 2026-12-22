# Downloads New York's crash data from three public sources (no accounts needed), years 2021-2024:
#
#   python -m pipeline.download_ny
#
# New York State publishes no map location, so one source isn't enough (docs/ny/DATA_NOTES.md):
# 1. dmv_<YEAR>.csv.gz: every crash in the state, with its town (NYS DMV, data.ny.gov e8ky-4vqe). For the shaded towns.
# 2. nyc_<YEAR>.csv.gz: New York City crashes with a map point (NYPD, data.cityofnewyork.us h9gi-nx95). For dots.
# 3. fars_<YEAR>.csv.gz: deadly crashes with a map point (U.S. NHTSA, FARS). For dots outside the city. The zip also holds
#    a table about people; only the crash table (accident.csv) is read, and the zip isn't kept.
import csv
import gzip
import io
import json
import tempfile
import urllib.parse
import urllib.request
import zipfile
from pathlib import Path

OUT = Path("data/raw/ny")
YEARS = range(2021, 2025)  # the four years the DMV file has
DMV = "https://data.ny.gov/resource/e8ky-4vqe"
DMV_COLUMNS = "county_name,municipality,accident_descriptor,time,road_surface_conditions"
NYC = "https://data.cityofnewyork.us/resource/h9gi-nx95"
# Left out: contributing factors (the officer's opinion about blame) and off_street_name (house numbers).
NYC_COLUMNS = ("collision_id,date_extract_m(crash_date) as month,date_extract_dow(crash_date) as dow,crash_time,borough,"
               "latitude,longitude,on_street_name,cross_street_name,number_of_persons_killed,number_of_persons_injured,"
               "vehicle_type_code1,vehicle_type_code2,vehicle_type_code_3,vehicle_type_code_4,vehicle_type_code_5")
FARS = "https://static.nhtsa.gov/nhtsa/downloads/FARS/{year}/National/FARS{year}NationalCSV.zip"
FARS_COLUMNS = ["ST_CASE", "COUNTY", "COUNTYNAME", "MONTH", "DAY_WEEK", "HOUR", "LATITUDE", "LONGITUD", "TWAY_ID", "TWAY_ID2",
                "FATALS", "VE_TOTAL", "LGT_CONDNAME", "WEATHERNAME", "MAN_COLLNAME"]


def socrata(address: str, columns: str, where: str, target: Path) -> int:
    """Saves every row that fits `where`, after checking them against the site's own count."""
    ask = lambda kind, **q: urllib.request.urlopen(  # noqa: E731
        f"{address}.{kind}?" + urllib.parse.urlencode({f"${k}": v for k, v in {**q, "where": where}.items()}), timeout=600)
    expected = int(json.load(ask("json", select="count(*) as n"))[0]["n"])
    text = ask("csv", select=columns, limit=2_000_000).read().decode("utf-8")
    saved = sum(1 for _ in csv.reader(io.StringIO(text))) - 1
    if saved != expected:
        raise RuntimeError(f"{target.name}: the site says {expected:,} crashes but we got {saved:,}")
    target.write_bytes(gzip.compress(text.encode("utf-8")))
    return saved


def fars(year: int, target: Path, state: str = "36") -> int:
    """`state`: the Census number of the state to keep. 36 = New York; New Hampshire uses this too (download_nh.py)."""
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / "fars.zip"
        urllib.request.urlretrieve(FARS.format(year=year), path)
        with zipfile.ZipFile(path) as z:
            name = next(n for n in z.namelist() if n.lower().endswith("accident.csv"))
            rows = [r for r in csv.DictReader(io.TextIOWrapper(z.open(name), encoding="utf-8-sig", errors="replace")) if r["STATE"] == state]
    with gzip.open(target, "wt", newline="", encoding="utf-8") as f:
        out = csv.DictWriter(f, FARS_COLUMNS, extrasaction="ignore")
        out.writeheader()
        out.writerows(rows)
    return len(rows)


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    for year in YEARS:
        dates = f"crash_date between '{year}-01-01T00:00:00' and '{year}-12-31T23:59:59'"
        for name, get in {"dmv": lambda t: socrata(DMV, DMV_COLUMNS, f"year = {year}", t),
                          "nyc": lambda t: socrata(NYC, NYC_COLUMNS, dates, t), "fars": lambda t: fars(year, t)}.items():
            target = OUT / f"{name}_{year}.csv.gz"
            print(f"{target.name}: {'already downloaded' if target.exists() else f'{get(target):,} crashes'}", flush=True)


if __name__ == "__main__":
    main()
