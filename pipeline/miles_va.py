"""Miles driven in each Virginia county and independent city, for crash rates per 100 million miles driven.

Source: VDOT's yearly traffic report 1206, "Daily Vehicle Miles Traveled (DVMT) by Physical Jurisdiction, with Towns
Combined into Counties", all public roads (data.virginia.gov, no account). Towns are already inside their counties there,
the same way this site counts crashes (pipeline/places_va.py).

Like Pennsylvania's (miles.py), the numbers are read ONCE into a small CSV in git, pipeline/va_county_miles.csv.
Every year is checked: all 95 counties and 38 cities must be there, and add up to VDOT's own statewide total.
Years before 2019 are old .xls files that DuckDB can't read, so they're left out.

Run from the project folder, only when a new year is out:   python -m pipeline.miles_va
"""

import csv
import json
import subprocess
import urllib.parse
import urllib.request
from pathlib import Path

import duckdb

FOLDER = Path("data/raw/va/miles")
CSV = Path(__file__).with_name("va_county_miles.csv")
YEARS = range(2019, 2026)
SEARCH = "https://data.virginia.gov/api/3/action/package_search?"


def download(folder: Path = FOLDER) -> None:
    folder.mkdir(parents=True, exist_ok=True)
    for year in YEARS:
        path = folder / f"vmt_1206_{year}.xlsx"
        if path.exists():
            continue
        name = f"{year} Report 1206"
        with urllib.request.urlopen(SEARCH + urllib.parse.urlencode({"q": f'title:"{name}"'}), timeout=60) as r:
            found = [d for d in json.load(r)["result"]["results"] if d["title"].startswith(name)]
        # curl, because Python's own downloader gets "403 Forbidden" after this site forwards it to its file storage
        subprocess.run(["curl", "-sfL", "-o", str(path), found[0]["resources"][0]["url"]], check=True)


def parse(rows: list[tuple]) -> tuple[dict[str, int], float]:
    """The sheet's rows -> ({"Fairfax County": miles a day}, statewide total). Third column: VDOT's jurisdiction number,
    fourth: its name; the "All Roads" DVMT is column 28. The total is the only row with a number there but no name."""
    miles, total, other = {}, None, 0.0
    for r in rows:
        code, name, daily = (r[2] or "").strip(), (r[3] or "").strip(), r[27]
        try:
            daily = float(daily)
        except (TypeError, ValueError):
            continue
        if code.isdigit() and "Maintenance Area" not in name:
            miles[name] = round(daily)
        elif name:
            other += daily  # Virginia roads in North Carolina or West Virginia, and 64 miles VDOT put in an old "Maintenance Area" in 2019
        else:
            total = daily
    assert total is not None, "no statewide total row"
    assert abs(sum(miles.values()) + other - total) < 200, f"the places add up to {sum(miles.values()) + other:,.0f}, VDOT says {total:,.0f}"
    return miles, total


def main() -> None:
    download()
    con = duckdb.connect()
    con.install_extension("excel")
    con.load_extension("excel")
    rows = []
    for year in YEARS:
        sheet = con.sql(f"""select * from read_xlsx('{(FOLDER / f"vmt_1206_{year}.xlsx").as_posix()}', header = false,
                            all_varchar = true, stop_at_empty = false)""").fetchall()
        miles, total = parse(sheet)
        assert len(miles) == 133, f"{year}: {len(miles)} counties and cities instead of 133"
        print(f"{year}: {len(miles)} counties and cities, {total:,.0f} miles a day in all")
        rows += [[year, name, miles[name]] for name in sorted(miles)]
    with CSV.open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["year", "county", "daily_miles"])
        w.writerows(rows)
    print(f"Wrote {CSV}")


if __name__ == "__main__":
    main()
