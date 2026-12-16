"""Copy the municipality code list out of PennDOT's data dictionary PDF into pipeline/municipalities.csv.

Run once (and again only when PennDOT publishes a new dictionary):
    python -m pipeline.extract_municipalities

Needs the free `pdftotext` program: it comes with Git for Windows; on a Mac run `brew install poppler`.
"""

import csv
import re
import subprocess
from pathlib import Path

PDF = Path("docs/Crash_Data_Dictionary_2026.pdf")
OUT = Path("pipeline/municipalities.csv")


def parse(text: str) -> dict[str, str]:
    """Return {code: name} from the dictionary's MUNICIPALITIES section."""
    section = text[text.index("MUNICIPALITIES") : text.index("POLICE AGENCIES")]
    found = {}
    # The list is printed in 3 columns, e.g. "01201 - Berwick Township      02113 - Penn Hills Township".
    # Each entry is 5 digits, " - ", then a name that ends at 2+ spaces or the end of the line.
    for code, name in re.findall(r"(\d{5}) - (.+?)(?=\s{2,}|$)", section, flags=re.MULTILINE):
        if code in found and found[code] != name:
            raise ValueError(f"Code {code} listed twice with different names")
        found[code] = name.strip()
    return found


def main() -> None:
    # -layout keeps the 3 columns apart; -enc UTF-8 makes the output plain UTF-8 text.
    text = subprocess.run(
        ["pdftotext", "-layout", "-enc", "UTF-8", str(PDF), "-"], capture_output=True, check=True
    ).stdout.decode("utf-8")
    munis = parse(text)
    with OUT.open("w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["code", "name"])
        writer.writerows(sorted(munis.items()))
    print(f"Wrote {len(munis)} municipalities to {OUT}")


if __name__ == "__main__":
    main()
