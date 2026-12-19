"""Stage 2: build data/processed/crashes.parquet (ONE row per crash) from the raw PennDOT zips,
and write the data quality report docs/DATA_QUALITY.md.

Run from the project folder:   python -m pipeline.build

How it works, in order:
1. Unzip everything in data/raw (skips zips already unzipped).
2. Load every year's CRASH, FLAG and ROADWAY CSVs into DuckDB, all as text (so nothing gets silently changed).
3. Remove duplicate crashes: if a CRN shows up more than once, keep the copy from the newest file.
4. Join CRASH + FLAG (1 row each per crash) + street names from ROADWAY (squashed to 1 row per crash first,
   so intersection crashes are never counted twice).
5. Turn codes into whole numbers ("03", "3" and "3.0" all become 3) and mark each crash's location as
   ok / missing / outside_pa. Crashes without a usable location stay in the file for charts.
6. Save the parquet file and the quality report.
"""

import csv
from pathlib import Path

import duckdb

from pipeline import codes
from pipeline.inspect_raw import unzip_all

RAW = Path("data/raw")
PROCESSED = Path("data/processed")
REPORT = Path("docs/DATA_QUALITY.md")
PUBLISHED = Path(__file__).with_name("published_totals.csv")

# shortcut: a rectangle around Pennsylvania, so a point just over the NJ/NY/OH/MD border still counts as "in PA".
# Checked in Stage 6 against the real Census outline: only 21 of 2.4 million located crashes are more than 1 km
# outside PA, so the rectangle is good enough. Upgrade (pipeline/places.py has the outline) if that number grows.
PA_BOX = {"lat_min": 39.71, "lat_max": 42.27, "lon_min": -80.53, "lon_max": -74.68}

# CRASH columns we keep -> our column name. Codes stay as numbers; codes.py turns them into words.
CRASH_COLUMNS = {
    "CRASH_YEAR": "year",
    "CRASH_MONTH": "month",
    "DAY_OF_WEEK": "day_of_week",
    "COUNTY": "county",
    "MUNICIPALITY": "municipality",
    "URBAN_RURAL": "urban_rural",
    "MAX_SEVERITY_LEVEL": "severity",
    "FATAL_COUNT": "fatal_count",
    "SUSP_SERIOUS_INJ_COUNT": "serious_injury_count",
    "SUSP_MINOR_INJ_COUNT": "minor_injury_count",
    "POSSIBLE_INJ_COUNT": "possible_injury_count",
    "UNK_INJ_DEG_COUNT": "unknown_severity_injury_count",
    "VEHICLE_COUNT": "vehicle_count",
    "ILLUMINATION": "illumination",
    "WEATHER1": "weather1",
    "WEATHER2": "weather2",
    "ROAD_CONDITION": "road_condition",
    "COLLISION_TYPE": "collision_type",
    "INTERSECT_TYPE": "intersect_type",
}
# Raw columns the build reads besides the ones above (tests use these lists to make small fake files).
CRASH_EXTRA = ["CRN", "HOUR_OF_DAY", "DEC_LATITUDE", "DEC_LONGITUDE"]
ROADWAY_COLUMNS = ["CRN", "RDWY_SEQ_NUM", "STREET_NAME"]

# Which codes.py table each coded column is checked against.
CODE_TABLES = {
    "day_of_week": codes.DAY_OF_WEEK,
    "county": codes.COUNTY,
    "municipality": codes.MUNICIPALITY,
    "urban_rural": codes.URBAN_RURAL,
    "severity": codes.SEVERITY,
    "illumination": codes.ILLUMINATION,
    "weather1": codes.WEATHER,
    "weather2": codes.WEATHER,
    "road_condition": codes.ROAD_CONDITION,
    "collision_type": codes.COLLISION_TYPE,
    "intersect_type": codes.INTERSECT_TYPE,
}


def _load(con, table: str, files: list[Path]) -> None:
    """Load a list of CSVs into one DuckDB table. all_varchar keeps every value as text, exactly as PennDOT wrote it;
    union_by_name lines up columns by name in case different years order them differently."""
    paths = ", ".join("'" + p.as_posix() + "'" for p in files)
    con.sql(f"create table {table} as select * from read_csv([{paths}], all_varchar=true, union_by_name=true, filename=true)")


def build(raw: Path = RAW, processed: Path = PROCESSED, report: Path | None = REPORT) -> dict:
    unzipped = unzip_all(raw)
    crash_files = sorted(unzipped.rglob("CRASH_*.csv"))
    flag_files = sorted(unzipped.rglob("FLAG*_*.csv"))  # the file is FLAGS_2024.csv; the dictionary says FLAG
    road_files = sorted(unzipped.rglob("ROADWAY_*.csv"))
    if not crash_files or not flag_files or not road_files:
        raise SystemExit(f"Missing CRASH, FLAG or ROADWAY files in {unzipped}. Did you put the zips in {raw}?")

    con = duckdb.connect()  # an in-memory database: nothing is saved except what we write out at the end
    # num(): "03", "3", " 3.0" -> 3; blank or not-a-number -> NULL (empty).
    con.sql("create macro num(x) as try_cast(try_cast(trim(x) as double) as integer)")
    _load(con, "crash_raw", crash_files)
    _load(con, "flag_raw", flag_files)
    _load(con, "road_raw", road_files)

    # Keep one copy of each CRN: the one from the newest file (file names sort by year, e.g. CRASH_2024 > CRASH_2023).
    for table in ["crash", "flag"]:
        con.sql(f"""create table {table} as select * from {table}_raw
                    qualify row_number() over (partition by CRN order by filename desc) = 1""")

    # Street names: ROADWAY has 1+ rows per crash. Keep the first 2 different names (by sequence number)
    # and join them with " & ", so an intersection crash reads "MAIN ST & 2ND ST". Result: 1 row per crash.
    con.sql("""create table streets as
        select CRN, string_agg(name, ' & ' order by seq, name) as street from (
            select CRN, trim(STREET_NAME) as name, min(num(RDWY_SEQ_NUM)) as seq
            from road_raw where trim(STREET_NAME) <> '' group by CRN, trim(STREET_NAME)
            qualify row_number() over (partition by CRN order by seq, name) <= 2
        ) group by CRN""")

    code_cols = ",\n".join(f"num(c.{src}) as {dst}" for src, dst in CRASH_COLUMNS.items())
    flag_cols = ",\n".join(f"num(f.{flag}) as {flag.lower()}" for flag in codes.FLAGS)
    b = PA_BOX
    con.sql(f"""create table crashes as
        select *,
            case when lat is null or lon is null then 'missing'
                 when lat between {b['lat_min']} and {b['lat_max']} and lon between {b['lon_min']} and {b['lon_max']} then 'ok'
                 else 'outside_pa' end as location_status
        from (
            select c.CRN as crn, {code_cols},
                -- PennDOT allows hours 00-23; 99 (not in the dictionary) and blanks become NULL = "Unknown hour"
                case when num(c.HOUR_OF_DAY) between 0 and 23 then num(c.HOUR_OF_DAY) end as hour,
                try_cast(c.DEC_LATITUDE as double) as lat,
                try_cast(c.DEC_LONGITUDE as double) as lon,
                s.street,
                {flag_cols}
            from crash c
            left join flag f on f.CRN = c.CRN
            left join streets s on s.CRN = c.CRN
        )""")

    processed.mkdir(parents=True, exist_ok=True)
    out = processed / "crashes.parquet"
    con.sql(f"copy (select * from crashes order by year, crn) to '{out.as_posix()}' (format parquet, compression zstd)")

    stats = _quality_stats(con)
    stats["files"] = [p.name for p in crash_files]
    stats["parquet_mb"] = out.stat().st_size / 1e6
    if report:
        report.write_text(_report_markdown(stats), encoding="utf-8")
    _print_summary(stats, out, report)
    return stats


def _quality_stats(con) -> dict:
    one = lambda sql: con.sql(sql).fetchall()[0][0]  # noqa: E731  (run a query that returns a single number)
    stats = {
        "crash_rows_raw": one("select count(*) from crash_raw"),
        "crash_duplicates": one("select count(*) - count(distinct CRN) from crash_raw"),
        "flag_duplicates": one("select count(*) - count(distinct CRN) from flag_raw"),
        "crashes": one("select count(*) from crashes"),
        "unique_crns": one("select count(distinct crn) from crashes"),
        "crashes_without_flags": one("select count(*) from crash c anti join flag f on f.CRN = c.CRN"),
        "flags_without_crash": one("select count(*) from flag f anti join crash c on c.CRN = f.CRN"),
        "no_year": one("select count(*) from crashes where year is null"),
        "unknown_hour": one("select count(*) from crashes where hour is null"),
        "no_street": one("select count(*) from crashes where street is null"),
    }
    stats["by_year"] = con.sql("""
        select year, count(*) as crashes,
               count(*) filter (where location_status = 'missing') as missing,
               count(*) filter (where location_status = 'outside_pa') as outside_pa,
               count(*) filter (where location_status = 'ok') as on_map,
               sum(fatal_count) as deaths,
               count(*) filter (where severity = 1) as fatal_crashes
        from crashes group by year order by year""").fetchall()

    # Codes the dictionary doesn't list (blank values are counted separately).
    unknown = {}
    for col, table in CODE_TABLES.items():
        for value, n in con.sql(f"select {col}, count(*) from crashes group by 1 order by 1").fetchall():
            if value is not None and value not in table:
                unknown.setdefault(col, []).append((value, n))
    stats["unknown_codes"] = unknown
    stats["blank_codes"] = {
        col: n for col in CODE_TABLES if (n := one(f"select count(*) from crashes where {col} is null")) > 0
    }
    # Every flag should be exactly 0 or 1.
    stats["bad_flags"] = {
        f.lower(): n for f in codes.FLAGS
        if (n := one(f"select count(*) from crashes where {f.lower()} is null or {f.lower()} not in (0, 1)")) > 0
    }
    with PUBLISHED.open(encoding="utf-8") as fh:
        stats["published"] = {int(r["year"]): r for r in csv.DictReader(fh)}
    return stats


def _pct(part, whole) -> str:
    return f"{100 * part / whole:.2f}%" if whole else "-"


def _report_markdown(s: dict) -> str:
    lines = [
        "# Data quality report",
        "",
        "Made automatically by `python -m pipeline.build`. Don't edit by hand: rebuild instead.",
        "",
        f"Input files: {', '.join(s['files'])}",
        "",
        "## Crashes per year",
        "",
        "| Year | Crashes | On the map | No location | Outside PA | Deaths | Fatal crashes |",
        "|---|---:|---:|---:|---:|---:|---:|",
    ]
    for year, crashes, missing, outside, on_map, deaths, fatal in s["by_year"]:
        lines.append(f"| {year} | {crashes:,} | {on_map:,} | {missing:,} ({_pct(missing, crashes)}) "
                     f"| {outside:,} ({_pct(outside, crashes)}) | {deaths:,} | {fatal:,} |")
    lines += [
        "",
        "\"Outside PA\" means outside a rectangle around Pennsylvania (a rough check for now).",
        "These crashes stay in the data for charts but are left off the map.",
        "",
        "## Compared with PennDOT's published numbers",
        "",
        "Differences over 1% are marked ⚠️. Small differences are normal: PennDOT's booklet is made at a different",
        "time than the data download, and late reports keep arriving.",
        "",
        "| Year | Our crashes | Published | Difference | Our deaths | Published | Difference |",
        "|---|---:|---:|---:|---:|---:|---:|",
    ]
    for year, crashes, _m, _o, _ok, deaths, _f in s["by_year"]:
        pub = s["published"].get(year)
        if not pub:
            lines.append(f"| {year} | {crashes:,} | not found yet | | {deaths:,} | | |")
            continue
        pc, pd = int(pub["crashes"]), int(pub["deaths"])
        flag = lambda ours, theirs: " ⚠️" if abs(ours - theirs) > 0.01 * theirs else ""  # noqa: E731
        lines.append(f"| {year} | {crashes:,} | {pc:,} | {crashes - pc:+,} ({_pct(crashes - pc, pc)}){flag(crashes, pc)} "
                     f"| {deaths:,} | {pd:,} | {deaths - pd:+,}{flag(deaths, pd)} |")
    lines += ["", "Sources: " + "; ".join(sorted({r["source"] for r in s["published"].values()})), ""]
    lines += [
        "## Checks",
        "",
        f"- Raw CRASH rows: {s['crash_rows_raw']:,}. Duplicate CRNs removed: **{s['crash_duplicates']:,}** "
        f"(FLAG duplicates: {s['flag_duplicates']:,}).",
        f"- Rows in crashes.parquet: {s['crashes']:,}; unique CRNs: {s['unique_crns']:,} (must be equal).",
        f"- Crashes with no FLAG row: {s['crashes_without_flags']:,}. FLAG rows with no crash: {s['flags_without_crash']:,}.",
        f"- Crashes with no year: {s['no_year']:,}.",
        f"- Unknown hour (PennDOT code 99 or blank): {s['unknown_hour']:,}.",
        f"- Crashes with no street name: {s['no_street']:,}.",
        f"- Flags that aren't 0 or 1: {s['bad_flags'] or 'none'}.",
        f"- Blank codes: {s['blank_codes'] or 'none'}.",
        f"- Codes not in the data dictionary: {s['unknown_codes'] or 'none'}.",
        f"- crashes.parquet size: {s['parquet_mb']:.1f} MB.",
        "",
    ]
    return "\n".join(lines)


def _print_summary(s: dict, out: Path, report: Path | None) -> None:
    print(f"Wrote {out} ({s['crashes']:,} crashes, {s['parquet_mb']:.1f} MB)")
    for year, crashes, missing, outside, on_map, deaths, _f in s["by_year"]:
        print(f"  {year}: {crashes:,} crashes, {on_map:,} on the map, {missing:,} no location, "
              f"{outside:,} outside PA, {deaths:,} deaths")
    print(f"  duplicates removed: {s['crash_duplicates']:,}")
    if report:
        print(f"Report: {report}")


if __name__ == "__main__":
    build()
    from pipeline import build_ma  # Massachusetts: data/processed/ma_crashes.parquet (needs pipeline.download_ma first)
    build_ma.build()
    from pipeline import summaries  # Stage 3: small files for the website
    summaries.main()
    from pipeline import tiles  # Stage 4: map tiles (needs tippecanoe)
    tiles.main()
    from pipeline import summaries_ma, tiles_ma  # Massachusetts: the same website files, in data/ma and tiles/ma
    summaries_ma.main()
    tiles_ma.main()
