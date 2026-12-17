# Tests for pipeline/inspect_raw.py (Stage 1).
import os
import zipfile

from pipeline.inspect_raw import guess_encoding, table_name, unzip_all


def test_table_name_strips_year():
    assert table_name("CRASH_2024.csv") == "CRASH"
    assert table_name("FLAGS_2024.csv") == "FLAGS"  # PennDOT's file says FLAGS, the dictionary says FLAG


def test_guess_encoding():
    assert guess_encoding("Clear road".encode("utf-8")) == "utf-8"
    assert guess_encoding(b"\xef\xbb\xbfCRN") == "utf-8-sig"  # UTF-8 with a byte order mark
    assert guess_encoding("café".encode("cp1252")) == "cp1252"  # é as a single Windows byte isn't valid UTF-8


def _zip(path, files: dict[str, str], mtime: int) -> None:
    with zipfile.ZipFile(path, "w") as zf:
        for name, text in files.items():
            zf.writestr(name, text)
    os.utime(path, (mtime, mtime))


def test_a_new_download_of_a_year_is_unzipped_again(tmp_path):
    _zip(tmp_path / "Statewide_2025.zip", {"CRASH_2025.csv": "old", "EXTRA_2025.csv": "old"}, 1_000_000)
    folder = unzip_all(tmp_path) / "Statewide_2025"
    assert (folder / "CRASH_2025.csv").read_text() == "old"
    # PennDOT updates the preliminary year; the new zip replaces the old one under the same name
    _zip(tmp_path / "Statewide_2025.zip", {"CRASH_2025.csv": "new"}, 2_000_000)
    unzip_all(tmp_path)
    assert (folder / "CRASH_2025.csv").read_text() == "new"
    assert not (folder / "EXTRA_2025.csv").exists()  # nothing left over from the old download
    (folder / "CRASH_2025.csv").write_text("touched")  # an unchanged zip is skipped (no slow re-unzip)
    unzip_all(tmp_path)
    assert (folder / "CRASH_2025.csv").read_text() == "touched"
