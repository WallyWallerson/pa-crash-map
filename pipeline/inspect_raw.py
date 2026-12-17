"""Stage 1: look at the raw PennDOT files without assuming anything.

Run from the project folder:   python -m pipeline.inspect_raw

What it does:
1. Lists every file in data/raw.
2. Unzips each zip into data/raw/unzipped/<zip name>/.
3. For every CSV: file name, which table it is, text encoding, row count,
   column names, and the first 3 rows.
"""

import csv
import io
import re
import shutil
import zipfile
from pathlib import Path

RAW = Path("data/raw")


def guess_encoding(data: bytes) -> str:
    """Return the text encoding: UTF-8 if every byte is valid UTF-8, else Windows-1252."""
    if data.startswith(b"\xef\xbb\xbf"):
        return "utf-8-sig"  # UTF-8 with a "byte order mark" at the very start
    try:
        data.decode("utf-8")
        return "utf-8"
    except UnicodeDecodeError:
        # Windows-1252 can decode any byte, so it's the safe fallback for old Windows exports.
        return "cp1252"


def table_name(file_name: str) -> str:
    """'CRASH_2024.csv' -> 'CRASH'. Everything before the last _<digits>."""
    return re.sub(r"_\d+$", "", Path(file_name).stem).upper()


def inspect_csv(path: Path) -> None:
    data = path.read_bytes()
    encoding = guess_encoding(data)
    # csv.reader handles commas and line breaks inside "quoted" values; splitting lines would not.
    rows = csv.reader(io.StringIO(data.decode(encoding), newline=""))
    header = next(rows)
    samples, count = [], 0
    for row in rows:
        if count < 3:
            samples.append(row)
        count += 1

    print(f"\n=== {path.relative_to(RAW)}")
    print(f"table: {table_name(path.name)} | encoding: {encoding} | rows: {count:,} | columns: {len(header)}")
    print("columns:", ", ".join(header))
    for i, row in enumerate(samples, 1):
        # Show each sample as column=value pairs so it's readable.
        print(f"sample {i}:", "; ".join(f"{h}={v}" for h, v in zip(header, row)))


def unzip_all(raw: Path = RAW) -> Path:
    """Unzip every zip in raw/ into raw/unzipped/<zip name>/. A zip that changed since it was last unzipped
    (say, a fresh download of the preliminary year) is unzipped again, so the build never quietly uses old files."""
    unzipped = raw / "unzipped"
    for z in sorted(raw.glob("*.zip")):
        target = unzipped / z.stem
        stamp = target / ".from-zip"  # the zip's size and time when it was unzipped
        info = f"{z.stat().st_size} {z.stat().st_mtime_ns}"
        if stamp.exists() and stamp.read_text() == info:
            continue
        shutil.rmtree(target, ignore_errors=True)  # files from the old download go, so none are left over
        with zipfile.ZipFile(z) as zf:
            zf.extractall(target)  # extractall refuses names like ../ that would escape the folder
        stamp.write_text(info)
    return unzipped


def main() -> None:
    print("Files in data/raw:")
    for f in sorted(RAW.iterdir()):
        if f.is_file():
            print(f"  {f.name}  ({f.stat().st_size / 1e6:.1f} MB)")

    for csv_path in sorted(unzip_all().rglob("*.csv")):
        inspect_csv(csv_path)


if __name__ == "__main__":
    main()
