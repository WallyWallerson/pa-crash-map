"""Miles driven in each California county, for crash rates per 100 million miles driven.

Source: Caltrans' yearly "California Public Road Data" (Highway Performance Monitoring System), Table 6: every road in a county,
state highways included. "Daily vehicle miles of travel (DVMT) [1,000]" = thousands of miles on an average day, so times 1,000 here.
https://dot.ca.gov/programs/research-innovation-system-information/highway-performance-monitoring-system

Like Pennsylvania's (miles.py), the numbers are read ONCE into a small CSV in git, pipeline/ca_county_miles.csv.
Every year is checked: all 58 counties must be there and add up to Caltrans' own statewide total in the same report, within 0.1%
(in 2018 the report's counties add up to 540,840 miles a day less than its total, 0.06%; in every other year it's under 100 miles).
It starts in 2018: the text of the 2017 report's table comes out scrambled for 18 counties.

Run from the project folder, only when a new year is out:   python -m pipeline.miles_ca        (needs pdftotext)
The reports are PDFs: save each year's as data/raw/ca/miles/prd_<year>.pdf (links on the page above).
"""

import csv
import re
import subprocess
from pathlib import Path

FOLDER = Path("data/raw/ca/miles")
CSV = Path(__file__).with_name("ca_county_miles.csv")
YEARS = range(2018, 2025)
NUMBER = r"[\d,]+\.\d+"


def parse(text: str) -> tuple[dict[str, int], int]:
    """The report's text (pdftotext -raw) -> ({"Alameda": miles a day}, the statewide total)."""
    miles, lines = {}, text.splitlines()
    for i, line in enumerate(lines):
        if not (m := re.fullmatch(rf"([A-Z ]+?) TOTAL((?: {NUMBER})+)", line)):
            continue
        # Usually one line: road miles (rural, urban, both), then miles driven (rural, urban, both). In some years the miles driven
        # come in lines of their own right after it, one per road owner, and the county's total is the last
        numbers = re.findall(NUMBER, m[2])
        if len(numbers) <= 3 and "." in lines[i + 1] + lines[i + 2]:
            for after in lines[i + 1:]:
                if re.fullmatch(rf"{NUMBER}(?: {NUMBER})*", after):
                    numbers = re.findall(NUMBER, after)
                elif after != "RURAL URBANIZED TOTAL":
                    break
        miles[m[1].title()] = round(float(numbers[-1].replace(",", "")) * 1000)
    return miles, round(miles.pop("Statewide", 0))


def main() -> None:
    rows = []
    for year in YEARS:
        text = subprocess.run(["pdftotext", "-raw", str(FOLDER / f"prd_{year}.pdf"), "-"], capture_output=True, check=True).stdout.decode("utf-8", "replace")
        miles, total = parse(text)
        assert len(miles) == 58, f"{year}: {len(miles)} counties instead of 58"
        assert abs(sum(miles.values()) - total) < total / 1000, f"{year}: the counties add up to {sum(miles.values()):,}, Caltrans says {total:,}"
        print(f"{year}: {len(miles)} counties, {total:,} miles a day in all")
        rows += [[year, county, miles[county]] for county in sorted(miles)]
    with CSV.open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["year", "county", "daily_miles"])
        w.writerows(rows)
    print(f"Wrote {CSV}")


if __name__ == "__main__":
    main()
