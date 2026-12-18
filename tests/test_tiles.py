# Tests for pipeline/tiles.py (the parts that don't need tippecanoe), using test_build.py's made-up crashes.
import csv
import platform
from pathlib import Path

import pytest

from pipeline import build, tiles
from tests.test_build import make_raw


def test_points_only_on_map_and_fatal_last(tmp_path):
    build.build(raw=make_raw(tmp_path), processed=tmp_path / "processed", report=None)
    [path] = tiles.export_points(tmp_path / "processed" / "crashes.parquet", tmp_path / "points")
    rows = list(csv.DictReader(path.open()))
    assert [r["crn"] for r in rows] == ["A", "D"]  # B has no location, C is outside PA
    assert rows[-1]["severity"] == "1"  # fatal crash D is last, so it's drawn on top
    assert [r["stories"] for r in rows] == ["", ""]  # neither matches a story (daylight, no flags)


@pytest.mark.skipif(platform.system() != "Windows", reason="C:\\ paths and WSL only exist on Windows")
def test_linux_path():
    assert tiles.linux_path(Path("C:/Users/x/tiles/2024.pmtiles"), True) == "/mnt/c/Users/x/tiles/2024.pmtiles"
