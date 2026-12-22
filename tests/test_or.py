"""Oregon: the rules that turn ODOT's raw files into the site's (small made-up files, no downloads)."""

import json

import duckdb
import pytest

from pipeline import borders, build_or, download_or, places_or, summaries_or
from tests.test_ct_ny import write

ROW = {f: "" for f in download_or.FIELDS} | {
    "CRASH_ID": "1", "CRASH_YR_NO": "2024", "CRASH_MO_NO": "07", "CRASH_WK_DAY_CD": "5", "CRASH_HR_NO": "17", "CNTY_NM": "Multnomah",
    "CITY_SECT_NM": "Portland NE", "FC_CD": "14", "HWY_MED_NM": "", "ST_FULL_NM": "NE GLISAN ST", "ISECT_ST_FULL_NM": "NE 82ND AVE", "RD_CHAR_CD": "1",
    "CRASH_TYP_CD": "E", "COLLIS_TYP_CD": "3", "CRASH_SVRTY_CD": "5", "WTHR_COND_CD": "3", "RD_SURF_COND_CD": "2", "LGT_COND_CD": "1",
    "ALCHL_INVLV_FLG": "0", "DRUG_INVLV_FLG": "0", "CRASH_SPEED_INVLV_FLG": "0", "CRASH_HIT_RUN_FLG": "0", "TOT_VHCL_CNT": "2", "TOT_FATAL_CNT": "0",
    "TOT_INJ_LVL_A_CNT": "0", "TOT_INJ_CNT": "0", "TOT_PED_CNT": "0", "TOT_PEDCYCL_CNT": "0", "UNLOCT_FLG": "0", "lon": "-122.579", "lat": "45.5264"}


def build(tmp_path, *changes):
    write(tmp_path / "crashes_2024.csv.gz", [{**ROW, "CRASH_ID": str(i), **c} for i, c in enumerate(changes)], [*download_or.FIELDS, "lon", "lat"])
    build_or.build(tmp_path, tmp_path / "or.parquet")
    rel = duckdb.sql(f"select * from '{(tmp_path / 'or.parquet').as_posix()}' order by crn")
    return [dict(zip(rel.columns, r)) for r in rel.fetchall()]


def test_codes_become_words_and_people_are_counted(tmp_path):
    plain, fatal, serious, hurt = build(tmp_path, {}, {"CRASH_SVRTY_CD": "2", "TOT_FATAL_CNT": "2"},
                                        {"CRASH_SVRTY_CD": "4", "TOT_INJ_LVL_A_CNT": "1"}, {"CRASH_SVRTY_CD": "4"})
    assert [r["severity"] for r in (plain, fatal, serious, hurt)] == ["Property Damage Only", "Fatal Injury", "Serious Injury", "Non-Fatal Injury"]
    assert (fatal["fatal_count"], serious["serious_injury_count"]) == (2, 1)
    assert (plain["month"], plain["day_of_week"], plain["hour"], plain["weather1"], plain["road_condition"]) == (7, 5, 17, "Rain", "Wet")
    assert (plain["municipality"], plain["urban"], plain["interstate"], plain["work_zone"], plain["wet_road"]) == ("Portland", 1, 0, None, 1)


def test_midnight_is_a_time_and_99_is_unknown(tmp_path):
    midnight, unknown = build(tmp_path, {"CRASH_HR_NO": "00"}, {"CRASH_HR_NO": "99"})
    assert (midnight["hour"], unknown["hour"]) == (0, None)


def test_yes_was_minus_one_in_2017(tmp_path):
    new, old, no_place = build(tmp_path, {"ALCHL_INVLV_FLG": "1"}, {"ALCHL_INVLV_FLG": "-1"}, {"UNLOCT_FLG": "-1"})
    assert (new["alcohol_related"], old["alcohol_related"], new["drug_related"]) == (1, 1, 0)
    assert no_place["location_status"] == "not_located"


def test_a_crash_odot_could_not_place_has_no_point_anywhere(tmp_path):
    build(tmp_path, {}, {"UNLOCT_FLG": "1"})
    summaries_or.write_all(tmp_path / "or.parquet", tmp_path / "web", census=None)
    rows = duckdb.sql(f"select crn, lat, lon, r7 from '{(tmp_path / 'web/crashes/2024.parquet').as_posix()}' order by crn").fetchall()
    assert rows[0][1] and rows[1][1:] == (None, None, None)
    spot, = json.loads((tmp_path / "web/hotspots.json").read_text())["spots"]
    assert spot["crashes"] == 1
    by_year = json.loads((tmp_path / "web/by_year.json").read_text())
    assert dict(zip(by_year["columns"], by_year["rows"][0])) == {"year": 2024, "crashes": 2, "deaths": 0, "serious_injuries": 0, "fatal_crashes": 0, "not_on_map": 1}


def test_hit_and_run_only_where_someone_was_hurt(tmp_path):
    damage, hurt, stayed = build(tmp_path, {"CRASH_HIT_RUN_FLG": "1"}, {"CRASH_SVRTY_CD": "4", "CRASH_HIT_RUN_FLG": "1"}, {"CRASH_SVRTY_CD": "4"})
    assert (damage["hit_run"], hurt["hit_run"], stayed["hit_run"]) == (None, 1, 0)


def test_deer_and_rollover_can_be_a_later_event(tmp_path):
    deer, rolled, first, tunnel = build(tmp_path, {"CRASH_EVNT_2_CD": "035"}, {"CRASH_EVNT_3_CD": "010"}, {"CRASH_TYP_CD": "&"}, {"RD_CHAR_CD": "9"})
    assert [(r["deer_related"], r["overturned"]) for r in (deer, rolled, first)] == [(1, 0), (0, 1), (0, 1)]
    assert (deer["intersection"], tunnel["intersection"], tunnel["curved_road"]) == (1, 0, 0)  # 9 is a tunnel here, not "unknown"


def test_stops_on_a_new_code_or_a_repeated_crash(tmp_path):
    with pytest.raises(SystemExit, match="New codes in Oregon's weather1"):
        build(tmp_path, {"WTHR_COND_CD": "X"})
    with pytest.raises(SystemExit, match="New codes in Oregon's WRK_ZONE_IND"):
        build(tmp_path, {"WRK_ZONE_IND": "7"})
    with pytest.raises(SystemExit, match="more than once"):
        build(tmp_path, {"CRASH_ID": "7"}, {"CRASH_ID": "7"})


def test_street_names():
    road = build_or.road
    assert road("NE GLISAN ST", "NE 82ND AVE", 1, None, None, None) == "NE GLISAN ST & NE 82ND AVE"
    assert road("NE GLISAN ST", "NE 82ND AVE", 0, None, None, None) == "NE GLISAN ST"  # near it, not at it
    assert road("S REDLAND RD /33018", None, 0, None, None, None) == "S REDLAND RD"
    assert road("SE KELSO RD-OLD 23006", "SW STAFFORD RD- 30013", 1, None, None, None) == "SE KELSO RD & SW STAFFORD RD"
    assert road("   ", " ", 1, "OREGON COAST", "US 101", None) == "OREGON COAST HWY (US 101)"
    assert road("00305 UNKNOWN NAME", None, 0, "EAST PORTLAND FREEWAY", "IS 205", None) == "EAST PORTLAND FREEWAY (I-205)"
    assert road(None, None, 0, None, None, "NF46") == "NF46" and road(None, None, 0, None, None, "04107") is None
    assert [build_or.route_name(r) for r in ("213", "OR569", "OR 99W", "I-5", "")] == ["OR 213", "OR 569", "OR 99W", "I-5", None]
    assert [build_or.city(c) for c in ("Portland Bridges", "Damascus", "Salem", None)] == ["Portland", None, "Salem", None]


def test_city_names_match_the_census():
    assert places_or.city_key("Mt. Angel") == places_or.city_key("Mount Angel city")
    assert places_or.city_key("St. Helens") == places_or.city_key("St. Helens city")
    assert places_or.city_key("Salem city (pt.)") == places_or.city_key("Salem")


def test_only_the_crash_table_is_read_and_nothing_personal():
    for name in download_or.FIELDS:
        assert name not in ("CRASH_DAY_NO", "CRASH_DT", "SER_NO", "POLICE_AGY_CD") and not any(w in name for w in ("AGE", "SEX", "PARTIC", "DRVR")), name
    layers = {"layers": [{"name": "Crashes 2024", "id": 186}, {"name": "Crashes 2025", "id": 187}, {"name": "Crash Participants", "id": 5}]}
    assert download_or.layers(lambda *_, **__: layers) == {2024: f"{download_or.LAYERS}/186", 2025: f"{download_or.LAYERS}/187"}


def test_oregon_has_borders():
    assert borders.STATES["41"] == "or" and "41" in borders.CUTS["or/hexcuts"] and "41" in borders.CUTS["hexcuts_all"]
