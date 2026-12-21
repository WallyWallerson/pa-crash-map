# Tests for pipeline/build_ma.py and the MA lookup file pipeline/ma_values.csv,
# using tiny made-up files (NOT real crashes) that each hit one tricky case.
import csv
import gzip
from collections import Counter
from types import SimpleNamespace

import duckdb

from pipeline import build_ma

HEADER = ["CRASH_NUMB", "YEAR", "CRASH_DATE", "CRASH_TIME", "CRASH_STATUS", "CNTY_NAME", "CITY_TOWN_NAME",
          "CRASH_SEVERITY_DESCR", "MAX_INJR_SVRTY_CL", "AMBNT_LIGHT_DESCR", "ROAD_SURF_COND_DESCR",
          "MANR_COLL_DESCR", "RDWY_JNCT_TYPE_DESCR", "WEATH_COND_DESCR", "NUMB_FATAL_INJR", "NUMB_NONFATAL_INJR",
          "NUMB_VEHC", "LAT", "LON", "RDWY", "STREET_NUMB", "HIT_RUN_DESCR", "WORK_ZONE_RELD_DESCR",
          "SCHL_BUS_RELD_DESCR", "NON_MTRST_TYPE_CL", "FIRST_HRMF_EVENT_DESCR", "GEOCODING_METHOD_NAME"]


def crash(numb, **values):
    base = {"CRASH_NUMB": numb, "YEAR": "2025",
            "CRASH_DATE": "1752796800000",  # 18 Jul 2025 (a Friday), midnight UTC
            "CRASH_TIME": "1730", "CRASH_STATUS": "Open", "CNTY_NAME": "SUFFOLK", "CITY_TOWN_NAME": "BOSTON",
            "CRASH_SEVERITY_DESCR": "Non-fatal injury", "MAX_INJR_SVRTY_CL": "Possible Injury (C)",
            "AMBNT_LIGHT_DESCR": "Daylight", "ROAD_SURF_COND_DESCR": "Dry", "MANR_COLL_DESCR": "Angle",
            "RDWY_JNCT_TYPE_DESCR": "T-intersection", "WEATH_COND_DESCR": "Clear/Cloudy",
            "NUMB_FATAL_INJR": "0", "NUMB_NONFATAL_INJR": "1", "NUMB_VEHC": "2",
            "LAT": "42.35", "LON": "-71.06",  # a point in Boston
            "RDWY": "  MAIN   STREET ", "STREET_NUMB": "12", "HIT_RUN_DESCR": "No hit and run",
            "WORK_ZONE_RELD_DESCR": "No", "SCHL_BUS_RELD_DESCR": "No, school bus not involved",
            "NON_MTRST_TYPE_CL": "", "FIRST_HRMF_EVENT_DESCR": "Collision with motor vehicle in traffic",
            "GEOCODING_METHOD_NAME": "At Intersection"}
    return base | values


def build_from(tmp_path, rows_by_year):
    raw = tmp_path / "raw"
    raw.mkdir()
    for year, rows in rows_by_year.items():
        with gzip.open(raw / f"crashes_{year}.csv.gz", "wt", newline="", encoding="utf-8") as f:
            out = csv.DictWriter(f, fieldnames=HEADER)
            out.writeheader()
            out.writerows(rows)
    stats = build_ma.build(raw, tmp_path / "out", tmp_path / "report.md")
    con = duckdb.connect()
    result = con.execute(f"select * from '{(tmp_path / 'out' / 'ma_crashes.parquet').as_posix()}'")
    names = [d[0] for d in result.description]
    # {crn: row}, where a row lets us write r.hour; empty (NULL) values come back as None
    return stats, {row[1]: SimpleNamespace(**dict(zip(names, row))) for row in result.fetchall()}


def test_one_row_per_crash_with_pa_style_fields(tmp_path):
    stats, df = build_from(tmp_path, {2025: [crash("1"), crash("2")], 2024: [crash("3", YEAR="2024")]})
    assert len(df) == stats["unique_crns"] == stats["crash_rows_raw"] == 3
    r = df["1"]
    assert (r.state, r.year, r.month, r.day_of_week, r.hour) == ("MA", 2025, 7, 6, 17)  # 6 = Friday, like PA
    assert (r.county, r.municipality, r.weather1, r.weather2) == ("SUFFOLK", "BOSTON", "Clear", "Cloudy")
    assert (r.fatal_count, r.nonfatal_injury_count, r.vehicle_count) == (0, 1, 2)
    assert r.street == "MAIN STREET"  # extra spaces squeezed out
    assert r.location_status == "ok"


def test_empty_route_words_are_dropped_from_streets(tmp_path):
    streets = {"1": "MAIN ST Rte", "2": "BRIDGE ST Rte / DAMON RD Rte N", "3": "Rte 90 E", "4": "FALMOUTH RD RTE 28 Rte ", "5": ""}
    _, df = build_from(tmp_path, {2025: [crash(n, RDWY=s) for n, s in streets.items()]})
    assert [df[n].street for n in streets] == ["MAIN ST", "BRIDGE ST / DAMON RD", "Rte 90 E", "FALMOUTH RD RTE 28", None]


def test_no_private_columns(tmp_path):
    _, df = build_from(tmp_path, {2025: [crash("1")]})
    columns = {c.upper() for c in vars(df["1"])}
    assert "STREET_NUMB" not in columns
    assert not any("RPT" in c or "DOC" in c for c in columns)


def test_bad_time_and_one_weather(tmp_path):
    _, df = build_from(tmp_path, {2025: [crash("1", CRASH_TIME="9999"), crash("2", CRASH_TIME="1275"),
                                         crash("3", CRASH_TIME="5", WEATH_COND_DESCR="Rain")]})
    assert df["1"].hour is None
    assert df["2"].hour is None  # minute 75 isn't a real time
    assert df["3"].hour == 0  # 0005 = 12:05 am
    assert df["3"].weather1 == "Rain" and df["3"].weather2 is None


def test_locations(tmp_path):
    stats, df = build_from(tmp_path, {2025: [crash("1", LAT="", LON=""), crash("2", LAT="40.27", LON="-76.88")]})
    assert df["1"].location_status == "missing"
    assert df["2"].location_status == "outside_ma"  # Harrisburg, PA
    assert stats["by_year"][0][2:4] == (1, 1)


def test_flags_yes_no_and_unknown(tmp_path):
    _, df = build_from(tmp_path, {2025: [
        crash("1", HIT_RUN_DESCR="Yes, hit and run", ROAD_SURF_COND_DESCR="Wet", WORK_ZONE_RELD_DESCR="Not reported"),
        crash("2", ROAD_SURF_COND_DESCR="Unknown", SCHL_BUS_RELD_DESCR="Yes, school bus involved"),
        crash("3", ROAD_SURF_COND_DESCR="Slush"),
    ]})
    assert (df["1"].hit_run, df["1"].wet_road, df["1"].icy_road) == (1, 1, 0)
    assert df["1"].work_zone is None  # "Not reported" -> empty, not 0
    assert df["2"].wet_road is None and df["2"].school_bus == 1
    assert df["3"].snow_slush_road == 1 and df["3"].hit_run == 0


def test_pedestrian_and_bicycle_from_either_column(tmp_path):
    _, df = build_from(tmp_path, {2025: [
        crash("1", NON_MTRST_TYPE_CL=" VU2: Pedestrian"),
        crash("2", FIRST_HRMF_EVENT_DESCR="Collision with cyclist"),
        crash("3"),
    ]})
    assert (df["1"].pedestrian, df["1"].bicycle) == (1, 0)
    assert (df["2"].pedestrian, df["2"].bicycle) == (0, 1)
    assert (df["3"].pedestrian, df["3"].bicycle) == (0, 0)


def test_new_words_are_reported(tmp_path):
    stats, _ = build_from(tmp_path, {2025: [crash("1", AMBNT_LIGHT_DESCR="Moonlight")]})
    assert stats["unknown_values"] == {"illumination": [("Moonlight", 1)]}
    assert "Moonlight" in (tmp_path / "report.md").read_text(encoding="utf-8")



def test_stray_early_years_left_out(tmp_path):
    stats, df = build_from(tmp_path, {2025: [crash("1")], 2001: [crash("2", YEAR="2001")]})
    assert set(df) == {"1"} and stats["before_first_year"] == 1  # still counted in the report


def test_duplicate_crash_numbers_stop_the_build(tmp_path):
    try:
        build_from(tmp_path, {2025: [crash("1")], 2024: [crash("1", YEAR="2024")]})
    except SystemExit as err:
        assert "more than once" in str(err)
    else:
        raise AssertionError("a crash in two files must stop the build")

# --- the lookup file ---

def test_lookup_file_has_no_duplicates_or_blanks():
    with build_ma.VALUES.open(encoding="utf-8", newline="") as f:
        rows = list(csv.DictReader(f))
    keys = Counter((r["field"], r["massdot_value"]) for r in rows)
    assert all(n == 1 for n in keys.values())
    assert all(r["massdot_value"].strip() == r["massdot_value"] != "" for r in rows)
    # each field comes from exactly one MassDOT column
    assert all(len({r["massdot_column"] for r in rows if r["field"] == f}) == 1 for f in {r["field"] for r in rows})


def test_every_word_the_build_uses_is_a_massdot_word():
    allowed = build_ma.allowed_values()
    column_of = {dst: src for dst, src in build_ma.TEXT_COLUMNS.items()}
    for name, (src, yes, no) in build_ma.YES_NO_FLAGS.items():
        field = next(f for f, c in column_of.items() if c == src) if src in column_of.values() else name
        assert set(yes + no) <= allowed[field], name
    for word, event in build_ma.PEOPLE_FLAGS.values():
        assert word in {"Pedestrian", "Bicyclist"} and event.startswith("Collision with")
