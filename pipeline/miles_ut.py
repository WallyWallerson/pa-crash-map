"""Miles driven in each Utah county, for crash rates per 100 million miles driven (the same idea as pipeline/miles_vt.py).

Source: UDOT, "Annual Vehicle Miles Traveled", a public Google Sheet linked from UDOT's Traffic Statistics page (free, no sign-up):
https://connect.udot.utah.gov/business/traffic-data/traffic-statistics/. It has one yearly number per county. Columns that say "Est" are
estimates UDOT hasn't counted yet, so they are left out. Check: the 29 counties add up to the sheet's own "Cumulative Total" row.
The numbers are read once into pipeline/ut_county_miles.csv, which is in git.

Run from the project folder, only when a new year is out:   python -m pipeline.miles_ut
"""

import csv
import io
import urllib.request
from calendar import isleap
from pathlib import Path

FIRST_YEAR = 2018  # the first year with crashes
CSV = Path("pipeline/ut_county_miles.csv")
SHEET = "https://docs.google.com/spreadsheets/d/1XGWtTkC1h9U1Vfbq5TvFCa4w6fwf4hjSOOdWgtfGgYc/export?format=csv"


def parse(text: str) -> dict[tuple[int, str], int]:
    """{(year, county): miles driven in the year}."""
    rows = [[cell.strip() for cell in row] for row in csv.reader(io.StringIO(text))]
    top = next(i for i, row in enumerate(rows) if row[0] == "County")
    years = {i: int(name[3:]) for i, name in enumerate(rows[top]) if name.startswith("VMT") and name[3:].isdigit() and int(name[3:]) >= FIRST_YEAR}
    number = lambda text: float(text.replace(",", ""))  # noqa: E731
    counties = [row for row in rows[top + 1:top + 30]]
    total = next(row for row in rows if row[0] == "Cumulative Total")
    assert len({row[0] for row in counties}) == 29 and all(row[0] for row in counties), "Utah has 29 counties"
    found = {(year, row[0]): number(row[i]) for i, year in years.items() for row in counties}
    for i, year in years.items():
        assert abs(sum(number(row[i]) for row in counties) - number(total[i])) < 30, f"{year}: the counties don't add up to {total[i]}"
    return found


def main() -> None:
    with urllib.request.urlopen(SHEET) as answer:
        found = parse(answer.read().decode("utf-8"))
    with CSV.open("w", newline="") as f:  # the site's files hold miles a DAY, like the other states'
        csv.writer(f).writerows([["year", "county", "daily_miles"],
                                 *([year, county, round(miles / (366 if isleap(year) else 365))] for (year, county), miles in sorted(found.items()))])
    print(f"Wrote {CSV}: {min(found)[0]} to {max(found)[0]}")


if __name__ == "__main__":
    main()
