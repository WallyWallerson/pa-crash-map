"""Miles driven in each Delaware county, for crash rates per 100 million miles driven (the same idea as pipeline/miles.py).

Source: DelDOT's yearly report for the federal HPMS program, table "Daily Vehicle Miles Traveled" (free, no sign-up):
https://deldot.gov/Publications/reports/hpms/index.shtml. The numbers are read once into pipeline/de_county_miles.csv, which is in
git. Every year is checked: the 3 counties' rural and urban miles must add up to the state's total.
2016 to 2025 share one table layout. Reports for 2012-2015 exist too, in another layout, and aren't read; 2010 and 2011 have no counties.

Run from the project folder, only when a new year is out:   python -m pipeline.miles_de        (needs pdftotext, see miles.py)
"""

import csv
import re
import subprocess
import urllib.request
from pathlib import Path

FOLDER = Path("data/raw/de/miles")
CSV = Path("pipeline/de_county_miles.csv")
BASE = "https://deldot.gov/Publications/reports/hpms/pdfs/"
FILES = {year: f"{year}/DVMT{year}.pdf" for year in range(2016, 2020)} | {
    2020: "2020/DailyVehicle-Miles-Traveled.pdf", 2021: "2021/Daily%20Vehicle%20Miles%20Traveled.pdf"} | {
    year: f"{year}/HPMS%20{year}%20DVMT.pdf" for year in range(2022, 2026)}
NAMES = {"newcastle": "New Castle", "kent": "Kent", "sussex": "Sussex", "delaware": "Delaware"}


def parse(raw: str, layout: str) -> dict[str, float]:
    """{county, or "Delaware": miles a day}. `raw` and `layout`: the PDF's text from pdftotext -raw and -layout. The first has whole
    rows, the second has the tables' headings in order. Each table has 3 rows "Total Mileage": rural, urban, both. A row has
    miles, lane miles and miles driven for 4 kinds of owner."""
    names = [NAMES[n.lower()] for n in re.findall(r"(?i)(newcastle|kent|sussex|delaware) (?:county|totals)", layout)]
    number = lambda text: 0 if text == "-" else float(text.replace(",", ""))  # noqa: E731
    rows = [line.split()[2:] for line in raw.splitlines() if line.startswith("Total Mileage")]
    assert sorted(names) == sorted(NAMES.values()) and [len(r) for r in rows] == [12] * 12, f"not the table we know: {names}, {rows}"
    driven = [sum(map(number, row[2::3])) for row in rows]
    found = {}
    for i, name in enumerate(names):
        rural, urban, both = driven[3 * i:3 * i + 3]
        # New Castle's own total row in the 2022 report is 115,254 too low, but rural + urban match the state's total
        found[name] = both if name == "Delaware" else rural + urban
    assert abs(2 * found["Delaware"] - sum(found.values())) < 1, "the counties don't add up to the state"
    return found


def main() -> None:
    FOLDER.mkdir(parents=True, exist_ok=True)
    rows = []
    for year, file in FILES.items():
        path = FOLDER / f"{year}.pdf"
        if not path.exists():
            urllib.request.urlretrieve(BASE + file, path)
        text = lambda how: subprocess.run(["pdftotext", how, str(path), "-"], capture_output=True, check=True).stdout.decode("utf-8", "replace")  # noqa: E731
        found = parse(text("-raw"), text("-layout"))
        print(f"{year}: {found.pop('Delaware'):,.0f} miles a day in all")
        rows += [[year, county, round(miles)] for county, miles in sorted(found.items())]
    with CSV.open("w", newline="") as f:
        csv.writer(f).writerows([["year", "county", "daily_miles"], *rows])
    print(f"Wrote {CSV}")


if __name__ == "__main__":
    main()
