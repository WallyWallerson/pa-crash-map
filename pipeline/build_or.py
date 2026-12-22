"""Oregon: data/processed/or_crashes.parquet, one row per crash, from the raw files of pipeline/download_or.py.

Run from the project folder:   python -m pipeline.build_or

ODOT writes codes. pipeline/or_values.csv has what they mean, in ODOT's words and in ours. The build stops on a code that isn't in it.
Oregon counts people: fatal_count = TOT_FATAL_CNT (killed), serious_injury_count = TOT_INJ_LVL_A_CNT, like Pennsylvania and Virginia.
What each field means, and what changed over the years: docs/or/DATA_NOTES.md.
"""

import csv
import re
from pathlib import Path

import duckdb

RAW = Path("data/raw/or")
PROCESSED = Path("data/processed/or_crashes.parquet")
VALUES = Path(__file__).with_name("or_values.csv")
# shortcut: a rectangle around Oregon, so a point just over a border counts as "in Oregon" (like the other states)
BOX = {"lat_min": 41.99, "lat_max": 46.30, "lon_min": -124.71, "lon_max": -116.46}
CODED = {"severity": "CRASH_SVRTY_CD || if(CRASH_SVRTY_CD = '4' and TOT_INJ_LVL_A_CNT::int > 0, 'A', '')", "collision_type": "COLLIS_TYP_CD",
         "weather1": "WTHR_COND_CD", "illumination": "LGT_COND_CD", "road_condition": "RD_SURF_COND_CD"}
FATAL = "Fatal Injury"
# our name -> (ODOT's column, codes for yes, codes for no). Empty, or a "0" or "9" in
# neither list, means unknown; any other code stops the build.
# In 2017 ODOT wrote yes as -1.
FLAGS = {name: (column, ["1", "-1"], ["0"]) for name, column in {
    "speeding_related": "CRASH_SPEED_INVLV_FLG", "alcohol_related": "ALCHL_INVLV_FLG", "drug_related": "DRUG_INVLV_FLG",
    "hit_run": "CRASH_HIT_RUN_FLG", "school_zone": "SCHL_ZONE_IND", "work_zone": "WRK_ZONE_IND", "unlocated": "UNLOCT_FLG"}.items()}
FLAGS |= {"intersection": ("RD_CHAR_CD", ["1"], list("23456789")), "curved_road": ("RD_CHAR_CD", ["5"], list("12346789")),
          "urban": ("FC_CD", ["11", "12", "14", "16", "17", "18", "19"], ["01", "02", "03", "06", "07", "08", "09"])}
UNKNOWN = ["0", "9"]
# Names in the street columns that aren't a street
NO_STREET = re.compile(r"^(.*\bUNKNOWN NAME|DIAGRAM \d+|ZONE \d+)?$")


def street_name(text: str | None) -> str | None:
    """ODOT's street name without the county's road number after it: "S REDLAND RD /33018", "SE KELSO RD-OLD 23006"."""
    text = re.sub(r"\s+", " ", text or "").strip()
    return None if NO_STREET.match(text) else re.sub(r" ?[-/]? ?(- ?)?(OLD ?)?\d{5}$", "", text) or None


def route_name(text: str | None) -> str | None:
    """One spelling for each route. ODOT wrote "IS 205", "I-205", "213", "OR 213" and "OR569", depending on the year."""
    text = re.sub(r"^IS ", "I-", (text or "").strip())
    return re.sub(r"^(OR)? ?(\d)", r"OR \2", text) or None


def road(street: str | None, cross: str | None, at_intersection: int | None, highway: str | None, route: str | None, forest: str | None) -> str | None:
    """The words on a crash's card. At an intersection both streets ("NE 82ND AVE & NE GLISAN ST", as in Pennsylvania's data: the hot
    spots need it). On a rural highway ODOT has no street name, so the highway's own: "OREGON COAST HWY (US 101)"."""
    street, cross, route = street_name(street), street_name(cross), route_name(route)
    if street:
        return f"{street} & {cross}" if at_intersection and cross and cross != street else street
    if highway := (highway or "").strip():
        name = highway if re.search(r"\b(HIGHWAY|HWY|FREEWAY)\b", highway) else f"{highway} HWY"
        return f"{name} ({route})" if route else name
    # "NF46": a national forest road. The other codes in this column aren't names.
    return route or (forest if re.match(r"NF\d+$", forest or "") else None)


def city(text: str | None) -> str | None:
    """Portland comes in ten parts ("Portland NE", "Portland Bridges"). Damascus stopped being a city: its crashes count for the county."""
    return "Portland" if (text or "").startswith("Portland") else None if text == "Damascus" else text


def values() -> list[tuple[str, str, str | None]]:
    """(field, code, our word). An empty word means ODOT's "Unknown"."""
    with VALUES.open(encoding="utf-8", newline="") as f:
        return [(r["field"], r["code"], r["our_word"] or None) for r in csv.DictReader(f)]


def build(raw: Path = RAW, out: Path = PROCESSED) -> int:
    """Returns the number of crashes."""
    if not list(raw.glob("crashes_*.csv.gz")):
        raise SystemExit(f"No Oregon files in {raw}. Run: python -m pipeline.download_or")
    con = duckdb.connect()
    con.create_function("road", road, ["VARCHAR", "VARCHAR", "INTEGER", "VARCHAR", "VARCHAR", "VARCHAR"], "VARCHAR", null_handling="special")
    con.create_function("city", city, ["VARCHAR"], "VARCHAR", null_handling="special")
    con.execute("create table word (field text, code text, word text)")
    con.executemany("insert into word values (?, ?, ?)", values())
    codes = ", ".join(f"{column} as {name}_code" for name, column in {**CODED, **{n: c for n, (c, _, _) in FLAGS.items()}}.items())
    con.execute(f"""create table raw as select *, {codes}
        from read_csv('{(raw / "crashes_*.csv.gz").as_posix()}', all_varchar = true, header = true)""")

    for name in CODED:
        if new := con.execute(f"select distinct {name}_code from raw where {name}_code not in (select code from word where field = '{name}')").fetchall():
            raise SystemExit(f"New codes in Oregon's {name}: {new}. Check what they mean, then add them to {VALUES}.")
    for name, (column, yes, no) in FLAGS.items():
        if new := con.execute(f"select distinct {name}_code from raw where {name}_code not in {tuple(yes + no + UNKNOWN)}").fetchall():
            raise SystemExit(f"New codes in Oregon's {column}: {new}. Check what they mean, then add them to build_or.py.")
    if dupes := con.execute("select CRASH_ID from raw group by 1 having count(*) > 1 limit 5").fetchall():
        raise SystemExit(f"The same Oregon crash number is in the data more than once, e.g. {dupes}. Download all years again.")

    flags = ", ".join(f"case when {n}_code in ({', '.join(map(repr, yes))}) then 1 when {n}_code in ({', '.join(map(repr, no))}) then 0 end as {n}"
                      for n, (_, yes, no) in FLAGS.items() if n not in ("unlocated", "hit_run"))
    looked_up = " ".join(f"left join word {n}_w on {n}_w.field = '{n}' and {n}_w.code = {n}_code" for n in CODED)
    event = lambda n: f"'{n}' in (coalesce(CRASH_EVNT_1_CD, ''), coalesce(CRASH_EVNT_2_CD, ''), coalesce(CRASH_EVNT_3_CD, ''))"  # noqa: E731
    located = "unlocated_code = '0'"  # ODOT puts the crashes it couldn't place at a made-up spot: those points are thrown away here
    con.execute(f"""create table crashes as select 'OR' as state, CRASH_ID as crn, CRASH_YR_NO::int as year, CRASH_MO_NO::int as month,
            CRASH_WK_DAY_CD::int as day_of_week, -- 1 = Sunday, like the other states
            case when CRASH_HR_NO <> '99' then CRASH_HR_NO::int end as hour, -- "00" is midnight, "99" unknown
            CNTY_NM as county, city(CITY_SECT_NM) as municipality,
            severity_w.word as severity, weather1_w.word as weather1, illumination_w.word as illumination,
            road_condition_w.word as road_condition, collision_type_w.word as collision_type,
            TOT_FATAL_CNT::int as fatal_count, TOT_INJ_LVL_A_CNT::int as serious_injury_count, TOT_VHCL_CNT::int as vehicle_count,
            case when {located} then lat::double end as lat, case when {located} then lon::double end as lon,
            road(ST_FULL_NM, ISECT_ST_FULL_NM, (RD_CHAR_CD = '1')::int, HWY_MED_NM, RTE_NM, RECRE_RD_NM) as street, HWY_MED_NM as highway,
            (TOT_PED_CNT::int > 0)::int as pedestrian, (TOT_PEDCYCL_CNT::int > 0)::int as bicycle, {flags},
            -- since 2016 ODOT doesn't record hit and run for crashes without injuries, so no year counts them here
            case when CRASH_SVRTY_CD <> '5' then (hit_run_code <> '0')::int end as hit_run,
            ({event('035')})::int as deer_related, (CRASH_TYP_CD = '&' or {event('010')})::int as overturned,
            (FC_CD in ('01', '11'))::int as interstate, (RD_SURF_COND_CD = '2')::int as wet_road, (RD_SURF_COND_CD = '4')::int as icy_road,
            (RD_SURF_COND_CD = '3')::int as snow_slush_road,
            case when not {located} then 'not_located'
                 when lat::double between {BOX['lat_min']} and {BOX['lat_max']} and lon::double between {BOX['lon_min']} and {BOX['lon_max']}
                 then 'ok' else 'outside_or' end as location_status
        from raw {looked_up}""")
    if wrong := con.execute("select count(*) from crashes where month not between 1 and 12 or day_of_week not between 1 and 7 or hour > 23").fetchall()[0][0]:
        raise SystemExit(f"{wrong} Oregon crashes have an impossible month, weekday or hour.")
    out.parent.mkdir(parents=True, exist_ok=True)
    con.execute(f"copy (select * from crashes order by year, crn) to '{out.as_posix()}' (format parquet, compression zstd)")
    return con.execute("select count(*) from crashes").fetchall()[0][0]


if __name__ == "__main__":
    print(f"Wrote {PROCESSED} ({build():,} crashes)")
