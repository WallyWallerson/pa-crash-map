"""Miles driven in each Maryland county and Baltimore City, for crash rates per 100 million miles driven (like pipeline/miles.py).

Source: Maryland's State Highway Administration, "Annual Vehicle Miles of Travel in Millions by Functional Classification, All
Systems" (free, no sign-up): https://www.roads.maryland.gov/OPPEN/Vehicle_Miles_of_Travel.pdf. One page per year.

Maryland counts miles per YEAR, in millions. Pennsylvania's are per DAY, and the website multiplies them by the days in the year
(366 in a leap year). So each number here is divided by exactly those days first: miles a day = millions x 1,000,000 / days.
The table is rounded to whole millions, so a small county (Kent: 214 million) can be off by a quarter of a percent.
Every year is checked: the 24 places must add up to the state's own total, give or take that rounding.

Run from the project folder, only when a new year is out:   python -m pipeline.miles_md        (needs pdftotext, see miles.py)
"""

import csv
import re
import subprocess
import urllib.request
from calendar import isleap
from pathlib import Path

PDF = Path("data/raw/md/miles/vmt.pdf")
CSV = Path(__file__).with_name("md_county_miles.csv")
URL = "https://www.roads.maryland.gov/OPPEN/Vehicle_Miles_of_Travel.pdf"
FIRST_YEAR = 2019  # like the crash data
SPECIAL = {"BALTIMORE CO.": "Baltimore County", "BALTIMORE CITY": "Baltimore City", "ST. MARY'S": "St. Mary's"}


def parse(text: str) -> dict[int, dict[str, int]]:
    """{year: {county: millions of miles that year}} from `pdftotext -raw`. A county's row has 17 numbers: 7 kinds of rural road and
    their total, the same for urban roads, and the grand total. Allegany's name is on a line of its own, above the headings."""
    found: dict[int, dict[str, int]] = {}
    for page in re.split(r"(?=\b20\d\d ANNUAL VEHICLE MILES OF TRAVEL IN MILLIONS)", text)[1:]:
        year, places, total = int(page[:4]), {}, None
        if year < FIRST_YEAR:  # the pages before 2017 have other headings, so they'd run together with 2017's
            continue
        for name, numbers in re.findall(r"^([A-Z][A-Z.' ]+ )?((?:[\d,]+ ){16}[\d,]+)$", page, re.M):
            n = [int(x.replace(",", "")) for x in numbers.split()]
            name = name.strip() or "ALLEGANY"
            assert abs(n[7] + n[15] - n[16]) <= 1, f"{year} {name}: rural and urban don't add up"
            if name == "GRAND TOTAL":
                total = n[16]
            else:
                assert name not in places, f"{year}: {name} is there twice"
                places[name] = n[16]
        assert len(places) == 24 and abs(sum(places.values()) - total) <= 12, f"{year}: not the table we know: {len(places)} places, total {total}"
        found[year] = {SPECIAL.get(k, k.title().replace("'S", "'s")): v for k, v in places.items()}
    return found


def daily(millions: int, year: int) -> int:
    return round(millions * 1_000_000 / (366 if isleap(year) else 365))


def main() -> None:
    PDF.parent.mkdir(parents=True, exist_ok=True)
    if not PDF.exists():
        urllib.request.urlretrieve(URL, PDF)
    found = parse(subprocess.run(["pdftotext", "-raw", str(PDF), "-"], capture_output=True, check=True).stdout.decode("utf-8", "replace").replace("\r", ""))
    years = sorted(found)
    with CSV.open("w", newline="", encoding="utf-8") as f:
        csv.writer(f).writerows([["year", "county", "daily_miles"], *([y, c, daily(n, y)] for y in years for c, n in sorted(found[y].items()))])
    print(f"Wrote {CSV}: " + ", ".join(f"{y} {sum(found[y].values()):,} million" for y in years))


if __name__ == "__main__":
    main()
