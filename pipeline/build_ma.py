"""Stage MA-2: build data/processed/ma_crashes.parquet (ONE row per Massachusetts crash) from the raw MassDOT
files in data/raw/ma, and write the data quality report docs/ma/DATA_QUALITY.md.

Run from the project folder:   python -m pipeline.build_ma      (python -m pipeline.build runs it too)

Column names match Pennsylvania's crashes.parquet wherever Massachusetts has the same thing (see
docs/ma/DATA_NOTES.md). The big difference: PennDOT gives number codes, MassDOT gives words. So the MA
category columns hold MassDOT's own words, and pipeline/ma_values.csv lists every word we accept.
Fields PA has but MA doesn't (or that need MassDOT's dictionary first) are simply not in this file.
"""

import csv
from pathlib import Path

import duckdb

from pipeline.inspect_ma import load

RAW = Path("data/raw/ma")
PROCESSED = Path("data/processed")
REPORT = Path("docs/ma/DATA_QUALITY.md")
VALUES = Path(__file__).with_name("ma_values.csv")

# shortcut: a rectangle around Massachusetts (Nantucket to the NH line, NY line to Provincetown), so a point
# just over a border still counts as "in MA". Only 2 of 3 million located crashes fall outside it.
# Upgrade to the real state outline if that number grows.
MA_BOX = {"lat_min": 41.18, "lat_max": 42.90, "lon_min": -73.52, "lon_max": -69.85}
# MassDOT's real coverage starts in 2002: 2000 and 2001 hold only 58 stray records (docs/ma/DATA_NOTES.md, point 3).
# They stay in the quality report but not in ma_crashes.parquet, so the site doesn't show them as years (decision 81).
FIRST_YEAR = 2002

# MassDOT often ends a street with "Rte" and no route number ("MAIN ST Rte", sometimes "MAIN ST Rte N"), and writes
# the same street without it too. Left in, one street counts as two (decision 82). \2 keeps the " / " between two
# streets. Real routes ("Rte 90 E") stay. hotspots_ma.py uses this too.
EMPTY_ROUTE, EMPTY_ROUTE_KEEP = r"\s+Rte(\s+[NSEW]B?)?(\s*/|\s*$)", r"\2"

# Category columns: our name -> MassDOT column. Values stay as MassDOT's words (spaces trimmed).
TEXT_COLUMNS = {
    "county": "CNTY_NAME",
    "municipality": "CITY_TOWN_NAME",
    "severity": "CRASH_SEVERITY_DESCR",
    "max_injury": "MAX_INJR_SVRTY_CL",  # MA only: worst injury, in words (the wording changed in 2019)
    "illumination": "AMBNT_LIGHT_DESCR",
    "road_condition": "ROAD_SURF_COND_DESCR",
    "collision_type": "MANR_COLL_DESCR",
    "intersect_type": "RDWY_JNCT_TYPE_DESCR",
    "geocode_method": "GEOCODING_METHOD_NAME",  # MA only: how MassDOT put the crash on the map (hot spots use it)
}

# Yes/no flags (1 / 0), each from MassDOT's own words. Anything else ("Unknown", "Not reported", blank)
# becomes empty (NULL) = "not known", NOT 0. Every word here must be in ma_values.csv (a test checks).
YES_NO_FLAGS = {
    "hit_run": ("HIT_RUN_DESCR", ["Yes, hit and run"], ["No hit and run"]),
    "work_zone": ("WORK_ZONE_RELD_DESCR", ["Yes"], ["No"]),
    "school_bus": ("SCHL_BUS_RELD_DESCR", ["Yes, school bus involved"], ["No, school bus not involved"]),
    "wet_road": ("ROAD_SURF_COND_DESCR", ["Wet"], ["Dry", "Ice", "Snow", "Slush", "Sand, mud, dirt, oil, gravel",
                                                    "Water (standing, moving)", "Other"]),
    "icy_road": ("ROAD_SURF_COND_DESCR", ["Ice"], ["Dry", "Wet", "Snow", "Slush", "Sand, mud, dirt, oil, gravel",
                                                   "Water (standing, moving)", "Other"]),
    "snow_slush_road": ("ROAD_SURF_COND_DESCR", ["Snow", "Slush"], ["Dry", "Wet", "Ice", "Sand, mud, dirt, oil, gravel",
                                                                     "Water (standing, moving)", "Other"]),
}
# Pedestrian / bicyclist involved: MassDOT lists people outside vehicles in NON_MTRST_TYPE_CL
# (" VU2: Pedestrian / VU3: Bicyclist") and also has "Collision with pedestrian/cyclist" as the first harmful event.
# Either one counts. A blank list means no such person was listed, so these are 0, not "not known".
PEOPLE_FLAGS = {
    "pedestrian": ("Pedestrian", "Collision with pedestrian"),
    "bicycle": ("Bicyclist", "Collision with cyclist"),
}


def _sql_list(words: list[str]) -> str:
    return ", ".join("'" + w.replace("'", "''") + "'" for w in words)


def build(raw: Path = RAW, processed: Path = PROCESSED, report: Path | None = REPORT) -> dict:
    if not list(raw.glob("crashes_*.csv.gz")):
        raise SystemExit(f"No MassDOT files in {raw}. Run: python -m pipeline.download_ma")
    con = duckdb.connect()
    con.execute("SET enable_progress_bar = false")
    load(con, raw)  # table "ma": every raw column, all as text

    text_cols = ",\n".join(f"nullif(trim({src}), '') as {dst}" for dst, src in TEXT_COLUMNS.items())
    yes_no = ",\n".join(
        f"case when trim({src}) in ({_sql_list(yes)}) then 1 when trim({src}) in ({_sql_list(no)}) then 0 end as {name}"
        for name, (src, yes, no) in YES_NO_FLAGS.items())
    people = ",\n".join(
        f"case when coalesce(NON_MTRST_TYPE_CL, '') like '%{word}%' or FIRST_HRMF_EVENT_DESCR = '{event}' "
        f"then 1 else 0 end as {name}" for name, (word, event) in PEOPLE_FLAGS.items())
    b = MA_BOX
    con.execute(f"""create table crashes as
        select *,
            case when lat is null or lon is null then 'missing'
                 when lat between {b['lat_min']} and {b['lat_max']} and lon between {b['lon_min']} and {b['lon_max']} then 'ok'
                 else 'outside_ma' end as location_status
        from (
            select 'MA' as state,
                CRASH_NUMB as crn,
                cast(YEAR as integer) as year,
                -- CRASH_DATE is milliseconds since 1970 for the crash date at midnight UTC
                month(d) as month,
                dayofweek(d) + 1 as day_of_week,  -- 1 = Sunday ... 7 = Saturday, same numbering as PA
                -- CRASH_TIME is HHMM (1730 = 5:30 pm); anything that isn't a real time becomes NULL = unknown hour
                case when try_cast(CRASH_TIME as integer) between 0 and 2359
                      and try_cast(CRASH_TIME as integer) % 100 < 60
                     then try_cast(CRASH_TIME as integer) // 100 end as hour,
                {text_cols},
                -- two weather conditions in one column: "Clear/Cloudy"
                nullif(trim(split_part(WEATH_COND_DESCR, '/', 1)), '') as weather1,
                nullif(trim(split_part(WEATH_COND_DESCR, '/', 2)), '') as weather2,
                try_cast(NUMB_FATAL_INJR as integer) as fatal_count,
                try_cast(NUMB_NONFATAL_INJR as integer) as nonfatal_injury_count,  -- MA only (all non-fatal together)
                try_cast(NUMB_VEHC as integer) as vehicle_count,
                try_cast(LAT as double) as lat,
                try_cast(LON as double) as lon,
                nullif(trim(regexp_replace(regexp_replace(RDWY, '{EMPTY_ROUTE}', '{EMPTY_ROUTE_KEEP}', 'g'), '\\s+', ' ', 'g')), '') as street,  -- never STREET_NUMB (house numbers)
                {yes_no},
                {people},
                CRASH_STATUS as crash_status  -- MA only: "Closed" years are final, "Open" years still change
            from (select *, cast(epoch_ms(cast(CRASH_DATE as bigint)) as date) as d from ma)
        )""")

    # One row per crash, like Pennsylvania. A crash in two files (say, one year re-downloaded later, after MassDOT
    # moved its date into the next year) would be counted twice, so stop instead.
    dupes = con.execute("select crn, count(*) from crashes group by 1 having count(*) > 1 limit 5").fetchall()
    if dupes:
        raise SystemExit(f"The same MassDOT crash number is in the data more than once, e.g. {dupes}. "
                         "Download all years again (python -m pipeline.download_ma <years>) so they match.")

    processed.mkdir(parents=True, exist_ok=True)
    out = processed / "ma_crashes.parquet"
    con.execute(f"""copy (select * from crashes where year is null or year >= {FIRST_YEAR} order by year, crn)
                    to '{out.as_posix()}' (format parquet, compression zstd)""")

    stats = quality_stats(con)
    stats["parquet_mb"] = out.stat().st_size / 1e6
    if report:
        report.write_text(report_markdown(stats), encoding="utf-8")
    print(f"Wrote {out} ({stats['crashes'] - stats['before_first_year']:,} crashes, {stats['parquet_mb']:.1f} MB)")
    if report:
        print(f"Report: {report}")
    return stats


def allowed_values() -> dict[str, set[str]]:
    """ma_values.csv as {field: {MassDOT words}}."""
    allowed: dict[str, set[str]] = {}
    with VALUES.open(encoding="utf-8", newline="") as f:
        for row in csv.DictReader(f):
            allowed.setdefault(row["field"], set()).add(row["massdot_value"])
    return allowed


def quality_stats(con) -> dict:
    one = lambda sql: con.execute(sql).fetchone()[0]  # noqa: E731
    stats = {
        "crash_rows_raw": one("select count(*) from ma"),
        "crashes": one("select count(*) from crashes"),
        "unique_crns": one("select count(distinct crn) from crashes"),
        "no_year": one("select count(*) from crashes where year is null"),
        "before_first_year": one(f"select count(*) from crashes where year < {FIRST_YEAR}"),
        "no_date": one("select count(*) from crashes where month is null"),
        "unknown_hour": one("select count(*) from crashes where hour is null"),
        "no_street": one("select count(*) from crashes where street is null"),
        "no_town": one("select count(*) from crashes where municipality is null"),
        "towns": one("select count(distinct municipality) from crashes"),
    }
    stats["by_year"] = con.execute("""
        select year, count(*) as crashes,
               count(*) filter (where location_status = 'missing') as missing,
               count(*) filter (where location_status = 'outside_ma') as outside,
               count(*) filter (where location_status = 'ok') as on_map,
               sum(fatal_count) as deaths,
               count(*) filter (where severity = 'Fatal injury') as fatal_crashes,
               count(*) filter (where crash_status like 'Open%') as still_open
        from crashes group by year order by year""").fetchall()
    # Words not in ma_values.csv: either MassDOT added a new one, or something went wrong.
    allowed = allowed_values()
    unknown = {}
    for field in [*(f for f in TEXT_COLUMNS if f in allowed), "weather1", "weather2"]:
        words = allowed["weather" if field.startswith("weather") else field]
        for value, n in con.execute(f"select {field}, count(*) from crashes where {field} is not null group by 1").fetchall():
            if value not in words:
                unknown.setdefault(field, []).append((value, n))
    stats["unknown_values"] = unknown
    stats["flags_not_known"] = {f: one(f"select count(*) from crashes where {f} is null") for f in YES_NO_FLAGS}
    stats["flags_yes"] = {f: one(f"select count(*) from crashes where {f} = 1") for f in [*YES_NO_FLAGS, *PEOPLE_FLAGS]}
    return stats


def _pct(part, whole) -> str:
    return f"{100 * part / whole:.2f}%" if whole else "-"


def report_markdown(s: dict) -> str:
    lines = [
        "# Massachusetts data quality report",
        "",
        "Made automatically by `python -m pipeline.build_ma`. Don't edit by hand: rebuild instead.",
        "",
        "Source: MassDOT crash map service (see docs/ma/DATA_NOTES.md). \"Still open\" crashes (MassDOT's",
        "CRASH_STATUS \"Open\" or \"Open Fatal\") are still being updated by MassDOT and will change.",
        "",
        "## Crashes per year",
        "",
        "| Year | Crashes | Still open | On the map | No location | Outside MA | Deaths | Fatal crashes |",
        "|---|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for year, crashes, missing, outside, on_map, deaths, fatal, still_open in s["by_year"]:
        lines.append(f"| {year} | {crashes:,} | {still_open:,} | {on_map:,} "
                     f"| {missing:,} ({_pct(missing, crashes)}) | {outside:,} ({_pct(outside, crashes)}) "
                     f"| {deaths:,} | {fatal:,} |")
    lines += [
        "",
        "\"Outside MA\" means outside a rectangle around Massachusetts. These crashes stay in the data for charts",
        "but are left off the map, like crashes with no location.",
        "",
        "## Checks",
        "",
        f"- Raw rows: {s['crash_rows_raw']:,}. Crashes: {s['crashes']:,}; "
        f"unique crash numbers: {s['unique_crns']:,} (all three must be equal).",
        f"- Left out of ma_crashes.parquet: {s['before_first_year']:,} stray crashes from before {FIRST_YEAR} "
        "(decision 81).",
        f"- Crashes with no year: {s['no_year']:,}. No date: {s['no_date']:,}. No town: {s['no_town']:,}.",
        f"- Different towns: {s['towns']:,}.",
        f"- Unknown hour (blank or not a real time): {s['unknown_hour']:,}.",
        f"- Crashes with no street: {s['no_street']:,}.",
        f"- Words not in pipeline/ma_values.csv: {s['unknown_values'] or 'none'}.",
        "- Yes/no flags, crashes marked yes: " + ", ".join(f"{k} {v:,}" for k, v in s["flags_yes"].items()) + ".",
        "- Yes/no flags left empty because MassDOT says unknown / not reported: "
        + ", ".join(f"{k} {v:,}" for k, v in s["flags_not_known"].items()) + ".",
        f"- ma_crashes.parquet size: {s['parquet_mb']:.1f} MB.",
        "",
    ]
    return "\n".join(lines)


if __name__ == "__main__":
    build()
