# Stage MA-1: what's really inside MassDOT's crash files (data/raw/ma/crashes_<YEAR>.csv.gz).
#
#   python -m pipeline.inspect_ma
#
# Writes two files that docs/ma/DATA_NOTES.md is based on:
#   docs/ma/field_aliases.csv  MassDOT's own short description ("alias") of each column, from its map service
#   docs/ma/RAW_FACTS.md       per year: rows, missing locations; per column: how often filled, top values
import csv
import json
import urllib.request
from pathlib import Path

import duckdb

RAW = Path("data/raw/ma")
DOCS = Path("docs/ma")
# The per-year service has readable aliases; the all-years layer we download from has the same column names
# but no aliases. 2025 is the newest complete year.
ALIASES_URL = ("https://gis.crashdata.dot.mass.gov/arcgis/rest/services/MassDOT/"
               "MASSDOT_ODP_OPEN_2025/FeatureServer/0?f=json")
TOP = 12  # how many most-common values to list per column


def save_aliases(folder: Path = DOCS) -> None:
    with urllib.request.urlopen(ALIASES_URL, timeout=60) as resp:
        fields = json.load(resp)["fields"]
    with open(folder / "field_aliases.csv", "w", newline="", encoding="utf-8") as f:
        out = csv.writer(f)
        out.writerow(["column", "massdot_alias", "type"])
        for fld in fields:
            out.writerow([fld["name"], fld.get("alias", ""), fld["type"].replace("esriFieldType", "")])


def load(con: duckdb.DuckDBPyConnection, folder: Path = RAW) -> None:
    """All years as one table 'ma', every column as text so nothing is silently changed."""
    files = str(folder / "crashes_*.csv.gz").replace("\\", "/")
    # quote/escape set by hand: DuckDB guesses from the first file only, and the tiny 2000 file has no
    # quotes inside values, so it guessed wrong for later years (e.g. a LANDMARK of: OF "ATTRACTIONS SIGN").
    con.execute(f"""CREATE TABLE ma AS SELECT * FROM read_csv('{files}', all_varchar=true, header=true,
                    quote='"', escape='"')""")


def year_table(con) -> list[tuple]:
    """(year, crashes, no lat/lon, % no lat/lon) per YEAR value."""
    return con.execute("""
        SELECT YEAR, count(*) AS n,
               count(*) FILTER (WHERE LAT IS NULL OR LON IS NULL) AS no_loc,
               round(100.0 * count(*) FILTER (WHERE LAT IS NULL OR LON IS NULL) / count(*), 1)
        FROM ma GROUP BY YEAR ORDER BY YEAR""").fetchall()


def column_facts(con) -> list[tuple]:
    """(column, % filled, distinct values, top values) for every column."""
    total = con.execute("SELECT count(*) FROM ma").fetchone()[0]
    facts = []
    for (col,) in con.execute("SELECT column_name FROM (DESCRIBE ma)").fetchall():
        q = f'"{col}"'
        filled, distinct = con.execute(f"SELECT count({q}), count(DISTINCT {q}) FROM ma").fetchone()
        top = con.execute(f"SELECT {q}, count(*) c FROM ma WHERE {q} IS NOT NULL "
                          f"GROUP BY 1 ORDER BY c DESC, 1 LIMIT {TOP}").fetchall()
        facts.append((col, round(100 * filled / total, 1), distinct, top))
    return facts


def write_report(con, folder: Path = DOCS) -> None:
    years = year_table(con)
    total = sum(y[1] for y in years)
    dupes = con.execute("SELECT count(*) FROM (SELECT CRASH_NUMB FROM ma GROUP BY 1 HAVING count(*) > 1)").fetchone()[0]
    lines = ["# MassDOT raw facts (made by `python -m pipeline.inspect_ma`, do not edit by hand)", "",
             f"All files together: **{total:,} crashes**, {len(years)} values of `YEAR`. "
             f"CRASH_NUMB values that appear more than once: **{dupes:,}**.", "",
             "| YEAR | crashes | no LAT/LON | % no LAT/LON |", "|---|---:|---:|---:|"]
    lines += [f"| {y} | {n:,} | {m:,} | {p} |" for y, n, m, p in years]
    lines += ["", "## Columns", "", "Top values are the most common, with how many crashes have them. "
              "Long values are cut at 80 characters.", ""]
    for col, pct, distinct, top in column_facts(con):
        shown = "; ".join(f"`{str(v)[:80]}` ({c:,})" for v, c in top)
        more = "" if distinct <= TOP else f" … ({distinct:,} different values)"
        lines.append(f"- **{col}**: filled {pct}%. {shown}{more}")
    (folder / "RAW_FACTS.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


if __name__ == "__main__":
    DOCS.mkdir(parents=True, exist_ok=True)
    save_aliases()
    con = duckdb.connect()
    load(con)
    write_report(con)
    print("Wrote", DOCS / "field_aliases.csv", "and", DOCS / "RAW_FACTS.md")
