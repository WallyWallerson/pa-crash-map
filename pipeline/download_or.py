# Downloads every Oregon crash from ODOT's public files (no account needed).
#
#   python -m pipeline.download_or            # all years, skips years already downloaded
#   python -m pipeline.download_or 2025       # only this year (re-downloads it)
#
# ODOT keeps the years in two places, with the same columns (docs/or/DATA_NOTES.md):
#   2007-2021  one zip per year with an ArcGIS geodatabase, on ODOT's "GIS Data" page
#   2022 on    the "Crashes <year>" layers of TransGIS, ODOT's public map
# Only the crash table is read. The tables next to it in the zips (vehicles, occupants, non-motorists) are never opened, and
# FIELDS leaves out the day of the month, the police agency and the serial number.
# Saves data/raw/or/crashes_<YEAR>.csv.gz, after checking that the rows equal ODOT's own count for that year.
import sys
import urllib.request
import zipfile
from datetime import date
from pathlib import Path

from pipeline.download_ct import download_year
from pipeline.download_ma import get_json
from pipeline.places import _connect

ZIPS = "https://www.oregon.gov/odot/Data/GIS%20Data"
LAYERS = "https://gis.odot.state.or.us/arcgis1006/rest/services/transgis/catalog/MapServer"
FIRST, LAST_ZIP = 2007, 2021
OUT = Path("data/raw/or")
FIELDS = ["CRASH_ID", "CRASH_YR_NO", "CRASH_MO_NO", "CRASH_WK_DAY_CD", "CRASH_HR_NO", "CNTY_NM", "CITY_SECT_NM", "URB_AREA_CD", "FC_CD",
          "HWY_NO", "HWY_MED_NM", "RTE_NM", "MP_NO", "ST_FULL_NM", "ISECT_ST_FULL_NM", "RECRE_RD_NM", "ISECT_RECRE_RD_NM", "AGY_ST_NO",
          "ISECT_AGY_ST_NO", "ISECT_SEQ_NO", "RD_CHAR_CD", "OFF_RDWY_FLG", "CRASH_TYP_CD", "COLLIS_TYP_CD", "CRASH_SVRTY_CD", "WTHR_COND_CD",
          "RD_SURF_COND_CD", "LGT_COND_CD", "SCHL_ZONE_IND", "WRK_ZONE_IND", "ALCHL_INVLV_FLG", "DRUG_INVLV_FLG",
          "CRASH_SPEED_INVLV_FLG", "CRASH_HIT_RUN_FLG", "CRASH_CAUSE_1_CD", "CRASH_CAUSE_2_CD", "CRASH_CAUSE_3_CD",
          "CRASH_EVNT_1_CD", "CRASH_EVNT_2_CD", "CRASH_EVNT_3_CD", "TOT_VHCL_CNT", "TOT_FATAL_CNT", "TOT_INJ_LVL_A_CNT", "TOT_INJ_CNT",
          "TOT_PED_CNT", "TOT_PEDCYCL_CNT", "UNLOCT_FLG"]


def from_zip(year: int, folder: Path = OUT) -> int:
    """Takes the crash table out of one year's zip. Oregon's map units are feet (EPSG:2992), so points become longitude and latitude."""
    path = folder / f"crashes{year}.zip"
    if not path.exists():
        part = path.with_suffix(".part")
        request = urllib.request.Request(f"{ZIPS}/{path.name}", headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(request, timeout=120) as r, part.open("wb") as f:
            while chunk := r.read(1 << 20):
                f.write(chunk)
        part.replace(path)
    gdb, = {n.split("/")[0] for n in zipfile.ZipFile(path).namelist() if ".gdb/" in n}
    table, con = f"/vsizip/{path.as_posix()}/{gdb}", _connect()
    # The layer's own number of rows. Named exactly, so the person and vehicle tables next to it can't be read by mistake.
    layers = con.execute("select unnest(layers) from ST_Read_Meta(?)", [table]).fetchall()
    expected, = [layer["feature_count"] for (layer,) in layers if layer["name"] == f"crashes{year}"]
    out = folder / f"crashes_{year}.csv.gz"
    con.execute(f"""copy (select {', '.join(FIELDS)}, ST_X(p) as lon, ST_Y(p) as lat
        from (select *, ST_Transform(shape, 'EPSG:2992', 'EPSG:4326', always_xy := true) as p from ST_Read('{table}', layer = 'crashes{year}')))
        to '{out.as_posix()}' (header, compression gzip)""")
    saved, = con.sql(f"select count(*) from read_csv('{out.as_posix()}', all_varchar = true)").fetchall()[0]
    if saved != expected:
        out.unlink()
        raise RuntimeError(f"{year}: ODOT's file says {expected:,} crashes but we got {saved:,}")
    return saved


def layers(fetch=get_json) -> dict[int, str]:
    """{year: its layer's address}. ODOT gives the layers new numbers when it adds a year, so they are found by name."""
    return {int(la["name"].split()[-1]): f"{LAYERS}/{la['id']}" for la in fetch({}, url=LAYERS)["layers"]
            if la["name"].startswith("Crashes ") and la["name"].split()[-1].isdigit()}


def main(argv: list[str]) -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    found = layers()
    for year in [int(a) for a in argv] or range(FIRST, max(found, default=date.today().year) + 1):
        if not argv and (OUT / f"crashes_{year}.csv.gz").exists():
            print(f"{year}: already downloaded, skipping")
            continue
        # CRASH_YR_NO is text there, and the server only accepts a number after turning it into one
        rows = from_zip(year) if year <= LAST_ZIP else download_year(year, OUT, layer=found[year], year_field="CAST(CRASH_YR_NO AS INT)", fields=FIELDS)
        print(f"{year}: {rows:,} crashes", flush=True)


if __name__ == "__main__":
    main(sys.argv[1:])
