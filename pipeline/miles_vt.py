"""Miles driven in each Vermont county, for crash rates per 100 million miles driven (the same idea as pipeline/miles_de.py).

Source: VTrans, "Miles and Annual Vehicle Miles Traveled (AVMT) By County and Functional Class", one PDF a year (free, no sign-up):
https://vtrans.vermont.gov/operations/OSB/data/traffic. The numbers are read once into pipeline/vt_county_miles.csv, which is in git.
A row has two numbers that are easy to mix up: the length of the roads (miles), then the miles driven on them in a YEAR, in
millions. Three checks per year: a county's rows add up to its total, for both numbers, and the counties add up to the state's.

Run from the project folder, only when a new year is out:   python -m pipeline.miles_vt        (needs pdftotext, see miles.py)
"""

import csv
import re
import subprocess
import urllib.request
from calendar import isleap
from pathlib import Path

from pipeline.places_vt import COUNTIES

FOLDER = Path("data/raw/vt/miles")
CSV = Path("pipeline/vt_county_miles.csv")
BASE = "https://vtrans.vermont.gov/sites/aot/files/highway/documents/data%26analysis/"
FILES = {year: f"VT_VMT_FC_County_{year}.pdf" for year in (2021, 2022, 2024, 2025)} | {2023: "VT_VMT_FC_COUNTY_2023_0.pdf"}


def parse(raw: str) -> dict[str, float]:
    """{county: millions of miles driven in the year}, from the PDF's text (pdftotext -raw)."""
    found, rows = {}, []
    for line in raw.splitlines():
        if m := re.fullmatch(r"(?:Rural|Urban) (\D+?) \d ([\d,.]+) ([\d,.]+)", line.strip()):
            rows.append((m[1], float(m[2].replace(",", "")), float(m[3].replace(",", ""))))
        elif m := re.fullmatch(r"(?:County TOTALS: )?([\d,]+\.\d{3}) ([\d,]+\.\d{3})", line.strip()):
            length, driven = (float(n.replace(",", "")) for n in m.groups())
            # not exact: the 2023 PDF rounds four of Caledonia's numbers to one decimal, and Essex's road lengths are 0.09 miles off
            names = {name for name, _, _ in rows}
            assert len(names) == 1 and abs(sum(r[1] for r in rows) - length) < 0.1 and abs(sum(r[2] for r in rows) - driven) < 0.21, \
                f"{names}: the rows don't add up to {length} and {driven}"
            found[names.pop()] = driven
            rows = []
    state = float(re.search(r"Annual VMT \(millions\)\s+[\d,]+ ([\d,.]+)", raw)[1].replace(",", ""))
    # in 2024 they are 0.9 million apart (0.01%), in the other years the same
    assert sorted(found) == COUNTIES and abs(sum(found.values()) - state) < 1, f"the counties don't add up to the state's {state}: {found}"
    return found


def main() -> None:
    FOLDER.mkdir(parents=True, exist_ok=True)
    rows = []
    for year, file in sorted(FILES.items()):
        path = FOLDER / f"{year}.pdf"
        if not path.exists():
            urllib.request.urlretrieve(BASE + file, path)
        found = parse(subprocess.run(["pdftotext", "-raw", str(path), "-"], capture_output=True, check=True).stdout.decode("utf-8", "replace"))
        print(f"{year}: {sum(found.values()):,.1f} million miles in all")
        # the site's files hold miles a DAY, like the other states'
        rows += [[year, county, round(driven * 1e6 / (366 if isleap(year) else 365))] for county, driven in sorted(found.items())]
    with CSV.open("w", newline="") as f:
        csv.writer(f).writerows([["year", "county", "daily_miles"], *rows])
    print(f"Wrote {CSV}")


if __name__ == "__main__":
    main()
