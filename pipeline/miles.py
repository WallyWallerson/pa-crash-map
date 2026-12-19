"""Stage 11: miles driven in each county, for crash rates per 100 million miles driven.

Source: PennDOT, Pennsylvania Highway Statistics, table "Travel by jurisdiction" (free, no sign-up). For each county
it gives the average DAILY vehicle miles traveled (DVMT) on all public roads: PennDOT, Turnpike, toll bridges,
other agencies and local roads. One PDF per year. PennDOT publishes this for counties only, not towns.

The PDFs are small but PDF text is hard to read reliably, so the numbers are read ONCE (with the free `pdftotext -raw`
tool) into pipeline/county_miles.csv, which is checked into git. The site build only reads that CSV.
Every year is checked: each row must add up to its total, and the 67 counties to PennDOT's statewide total.

Run from the project folder, only when a new year is out:   python -m pipeline.miles
(needs pdftotext: Mac `brew install poppler`; Windows it comes with Git for Windows)
"""

import csv
import re
import subprocess
import urllib.request
from pathlib import Path

from pipeline import codes

FOLDER = Path("data/raw/penndot_miles")
CSV = Path("pipeline/county_miles.csv")
YEARS = range(2021, 2026)
# The table for year Y is in the report published the next year.
URL = "https://gis.penndot.pa.gov/BPR_PDF_FILES/Documents/Traffic/Highway_Statistics/Annual_Report/{next}/11_12_travel_jurisdiction_{year}.pdf"


def download(folder: Path = FOLDER) -> None:
    """Download one PDF per year (about 130-190 KB each), skipping any we already have."""
    folder.mkdir(parents=True, exist_ok=True)
    for year in YEARS:
        path = folder / f"travel_jurisdiction_{year}.pdf"
        if not path.exists():
            url = URL.format(next=year + 1, year=year)
            print(f"Downloading {url}")
            urllib.request.urlretrieve(url, path)


def parse(text: str) -> tuple[dict[int, int], int]:
    """pdftotext -raw text -> ({PennDOT county code: total daily miles}, statewide total).
    A row looks like "02 ALLEGHENY 14,703,651 5,416 1,043,075 0 4,898,593 20,650,735": county code and name, the
    miles on roads owned by PennDOT, other agencies, the Turnpike, toll bridges and towns, then the total.
    The county codes are the same ones the crash data uses."""
    found, total = {}, None
    for line in text.splitlines():
        m = re.fullmatch(r"(?:(\d\d) ([A-Z .']+)|TOTAL) ((?:[\d,]+ ){5}[\d,]+)", line.strip())
        if not m:
            continue
        *owners, row_total = [int(n.replace(",", "")) for n in m[3].split()]
        assert sum(owners) == row_total, f"row doesn't add up: {line}"
        if m[1] is None:
            total = row_total
            continue
        code = int(m[1])
        assert codes.COUNTY[code].upper() == m[2], f"county {code} is {codes.COUNTY[code]} in the crash data: {line}"
        found[code] = row_total
    return found, total


def main() -> None:
    download()
    rows = []
    for year in YEARS:
        text = subprocess.run(["pdftotext", "-raw", str(FOLDER / f"travel_jurisdiction_{year}.pdf"), "-"],
                              capture_output=True, text=True, check=True).stdout
        found, total = parse(text)
        missing = sorted(set(codes.COUNTY) - set(found))
        assert not missing, f"{year}: couldn't read these counties from the PDF: {missing}"
        assert total is not None, f"{year}: couldn't find the statewide total row"
        assert sum(found.values()) == total, f"{year}: counties add up to {sum(found.values()):,}, PDF total {total:,}"
        print(f"{year}: 67 counties, {total:,} miles a day in all")
        rows += [[year, code, found[code]] for code in sorted(found)]
    with CSV.open("w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["year", "county", "daily_miles"])
        w.writerows(rows)
    print(f"Wrote {CSV}")


if __name__ == "__main__":
    main()
