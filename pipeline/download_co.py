"""Downloads Colorado's crash listings (CDOT, one Excel file per year) and their two code books into data/raw/co.

    python -m pipeline.download_co              # every year that isn't there yet
    python -m pipeline.download_co 2025 2026    # these years again (CDOT updates 2021-2026 now and then)

CDOT's files open in a web page that needs JavaScript: it shows the file's name and starts a normal download. So this
script opens the page in Chrome (or Edge), without a window and with an empty profile, and waits for that download. There
is no login and nothing is skipped. If a number below stops working, take the new one from CDOT's page (PAGE).
"""

import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

PAGE = "https://www.codot.gov/safety/traffic-safety/data-analysis/crash-data"
VIEWER = "https://oitco.hylandcloud.com/CDOTRMPop/docpop/docpop.aspx?clienttype=html&docid="
RAW = Path("data/raw/co")

FILES = {
    "2026": 66042635, "2025": 54973381, "2024": 35111742, "2023": 24805487, "2022": 17470642, "2021": 13118621,
    "2020": 9760262, "2019": 8077600, "2018": 8077599, "2017": 8077593, "2016": 8077592, "2015": 8077587,
    "2014": 8077585, "2013": 8077584, "2012": 8077581, "2011": 8077576, "2010": 8077574, "2009": 9760231,
    "2008": 9760169, "2007": 9760108,
    "dictionary_2021_2026": 17470635, "dictionary_2007_2020": 13094548,
}


def browser() -> str:
    places = [
        "C:/Program Files/Google/Chrome/Application/chrome.exe",
        "C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe",
        "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
        shutil.which("google-chrome") or "",
    ]
    found = next((place for place in places if place and Path(place).exists()), None)
    if not found:
        raise SystemExit("Colorado's files need Chrome or Edge, and neither was found.")
    return found


def finished(folder: Path) -> Path | None:
    """The downloaded file, once it is complete (Chrome calls an unfinished one .crdownload or .tmp)."""
    files = [f for f in folder.iterdir() if f.is_file()]
    if any(f.suffix in (".crdownload", ".tmp") for f in files):
        return None
    return next((f for f in files if f.stat().st_size), None)


def download(name: str, minutes: int = 15) -> None:
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as temp:
        folder, profile = Path(temp, "files"), Path(temp, "profile")
        folder.mkdir()
        Path(profile, "Default").mkdir(parents=True)
        Path(profile, "Default", "Preferences").write_text(json.dumps(
            {"download": {"default_directory": str(folder), "prompt_for_download": False}}), encoding="utf-8")
        chrome = subprocess.Popen([browser(), "--headless=new", "--no-first-run", f"--user-data-dir={profile}",
                                   "--remote-debugging-port=0", VIEWER + str(FILES[name])],
                                  stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        try:
            end = time.time() + minutes * 60
            while not (file := finished(folder)):
                if time.time() > end:
                    raise SystemExit(f"{name}: no file after {minutes} minutes. Open {VIEWER}{FILES[name]} by hand.")
                time.sleep(1)
            time.sleep(1)
            if file.read_bytes()[:2] != b"PK":
                raise SystemExit(f"{name}: got {file.name}, which isn't an Excel file.")
            RAW.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(file, RAW / f"{name}.part")
            os.replace(RAW / f"{name}.part", RAW / f"{name}.xlsx")
            print(f"{name}: {file.name}, {file.stat().st_size:,} bytes", flush=True)
        finally:
            chrome.terminate()
            chrome.wait(30)


def main(names: list[str]) -> None:
    unknown = [name for name in names if name not in FILES]
    if unknown:
        raise SystemExit(f"No file number for {unknown}. See {PAGE}")
    for name in names or [name for name in FILES if not (RAW / f"{name}.xlsx").exists()]:
        download(name)


if __name__ == "__main__":
    main(sys.argv[1:])
