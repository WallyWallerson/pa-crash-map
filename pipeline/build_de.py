"""Delaware: data/processed/de_crashes.parquet, one row per crash, from the raw files of pipeline/download_de.py.

Run from the project folder:   python -m pipeline.build_de

Column names match the other states'. pipeline/de_values.csv turns the state's codes into the state's own words, and the build
stops on a code that isn't there. An empty word means "blank": NA, and a few typing mistakes like "3.".
What's special about Delaware (docs/de/DATA_NOTES.md, decision 102):
- "Non-Reportable" crashes are left out: little damage, or on private property.
- The data says whether a crash was fatal, not how many people died, so fatal_count and nonfatal_injury_count are 1 or 0 PER
  CRASH, like Connecticut's: the site says "fatal crashes", never "deaths".
- There is no crash number. `crn` is our own row number, only for matching map dots to filters; the site never shows it.
- There is no town: it comes from the map point (pipeline/places_de.py).
"""

import csv
from pathlib import Path

import duckdb

from pipeline import places_de
from pipeline.places import CENSUS

RAW = Path("data/raw/de")
PROCESSED = Path("data/processed/de_crashes.parquet")
VALUES = Path(__file__).with_name("de_values.csv")
# 2009, the first year, is left out: 91% of its crashes have no cause, and nearly all its Non-Reportable crashes are missing.
FIRST_YEAR = 2010
# shortcut: a rectangle around Delaware, so a point just over a border counts as "in DE" (like the other states)
BOX = {"lat_min": 38.44, "lat_max": 39.85, "lon_min": -75.80, "lon_max": -75.04}
COLUMNS = {"severity": "CRASH_CLASS", "weather": "WEATHER_1", "illumination": "LIGHT_COND", "road_condition": "ROAD_SURFACE",
           "collision_type": "IMPACT", "cause": "PRI_CONTRIB_CIRCUM", "school_bus": "SCHOOL_BUS_INVOLVED", "county": "COUNTY"}
YES_NO = {"pedestrian": "PED_INVOLVED", "bicycle": "BIKE_INVOLVED", "motorcycle": "MC_INVOLVED", "alcohol_related": "ALCOHOL_INVOLVED",
          "drug_related": "DRUG_INVOLVED", "work_zone": "WORK_ZONE"}
FATAL, HURT = "Fatality Crash", "Personal Injury Crash"
REPORTABLE = "('02', '03', '04')"  # everything but '01', Non-Reportable, and 7 crashes whose class is a typing mistake


def flag(column: str, yes: list[str]) -> str:
    """1 for these words, 0 for any other word, empty for "Unknown" or blank."""
    words = ", ".join(f"'{w}'" for w in yes)
    return f"case when {column} is null or {column} = 'Unknown' then null when {column} in ({words}) then 1 else 0 end"


def values() -> dict[str, dict[str, str]]:
    """{field: {code: word}} from de_values.csv."""
    found: dict[str, dict[str, str]] = {}
    with VALUES.open(encoding="utf-8", newline="") as f:
        for row in csv.DictReader(f):
            found.setdefault(row["field"], {})[row["code"]] = row["de_value"]
    return found


def build(raw: Path = RAW, out: Path = PROCESSED, census: Path | None = CENSUS) -> dict[str, int]:
    """Returns what was kept and left out. census=None: no towns (the tests use that)."""
    if not list(raw.glob("crashes_*.csv.gz")):
        raise SystemExit(f"No Delaware files in {raw}. Run: python -m pipeline.download_de")
    con = places_de.shapes(census) if census else duckdb.connect()
    con.execute(f"""create table raw as select * from read_csv('{(raw / "crashes_*.csv.gz").as_posix()}', all_varchar = true, header = true)
                    where YEAR::int >= {FIRST_YEAR}""")
    con.execute(f"create table counted as select * from raw where CRASH_CLASS in {REPORTABLE}")

    words = values()
    for field, column in COLUMNS.items():
        found = {v for (v,) in con.execute(f"select distinct {column} from counted where {column} is not null").fetchall()}
        if new := found - set(words[field]):
            raise SystemExit(f"New codes in Delaware's {column}: {sorted(new)}. Check what they mean, then add them to {VALUES}.")
    for column in YES_NO.values():
        if odd := con.execute(f"select distinct {column} from counted where {column} is null or {column} not in ('Y', 'N')").fetchall():
            raise SystemExit(f"Delaware's {column} should only say Y or N, but it also has {odd}.")
    con.execute("create table word (field text, code text, word text)")
    con.executemany("insert into word values (?, ?, ?)", [(f, c, w or None) for f, d in words.items() for c, w in d.items()])

    # The same crash twice: rows where everything is equal, down to the minute, the map point and every code
    same = ", ".join(c for (c, *_) in con.execute("describe counted").fetchall() if c != "OBJECTID")
    con.execute(f"create table once as select distinct {same} from counted")
    looked_up = ", ".join(f"(select word from word where field = '{f}' and code = {c}) as {f}" for f, c in COLUMNS.items())
    con.execute(f"create table words as select row_number() over (partition by YEAR order by CRASH_DATETIME, {same}) as n, * exclude (COUNTY), {looked_up} from once")

    # Which town each point is in; "Outside a town" when none
    con.execute("create table town_of (lon text, lat text, town text)")
    if census:
        con.execute("""insert into town_of select p.lon, p.lat, min(t.name) from (select distinct lon, lat from words) p
                       join towns t on ST_Contains(t.geom, ST_Point(p.lon::double, p.lat::double)) group by all""")
    yes_no = ", ".join(f"({column} = 'Y')::int as {name}" for name, column in YES_NO.items())
    con.execute(f"""create table crashes as select 'DE' as state, YEAR || '-' || lpad(n::text, 5, '0') as crn, YEAR::int as year,
            month(make_timestamp_ms(CRASH_DATE::bigint - 14400000))::int as month, -- saved as midnight in Delaware, which is 4 or 5 AM in UTC
            DAY_OF_WEEK::int as day_of_week, -- 1 = Sunday, like the other states
            -- 0000 mostly means "no time recorded": 49% of those crashes were in daylight, against 1% of the ones from 00:01 to 00:59
            case when CRASH_TIME <> '0000' then CRASH_TIME[1:2]::int end as hour, county, coalesce(town, '{places_de.OUTSIDE} (' || county || ')') as municipality,
            severity, weather as weather1, illumination, road_condition, collision_type,
            (severity = '{FATAL}')::int as fatal_count, (severity = '{HURT}')::int as nonfatal_injury_count,
            w.lat::double as lat, w.lon::double as lon, null::text as street, -- the data has no street names
            {yes_no}, -- no seat belts: SEATBELT_USED is 'N' in only 23 of 1,731 fatal crashes, so it can't be right (decision 102)
            {flag("school_bus", ["Yes, School Bus Directly Involved", "Yes, School Bus Indirectly Involved"])} as school_bus,
            {flag("cause", ["Animal in Roadway - Deer"])} as deer_related, -- only when a deer was the MAIN cause
            {flag("road_condition", ["Wet"])} as wet_road, {flag("road_condition", ["Ice/Frost"])} as icy_road,
            {flag("road_condition", ["Snow", "Slush"])} as snow_slush_road,
            case when w.lat is null or w.lon is null then 'missing'
                 when w.lat::double between {BOX['lat_min']} and {BOX['lat_max']} and w.lon::double between {BOX['lon_min']} and {BOX['lon_max']}
                 then 'ok' else 'outside_de' end as location_status
        from words w left join town_of t on t.lon = w.lon and t.lat = w.lat""")
    out.parent.mkdir(parents=True, exist_ok=True)
    con.execute(f"copy (select * from crashes order by year, crn) to '{out.as_posix()}' (format parquet, compression zstd)")
    count = lambda sql: con.execute(f"select count(*) from {sql}").fetchall()[0][0]  # noqa: E731
    return {"crashes": count("crashes"), "non_reportable": count("raw where CRASH_CLASS = '01'"),
            "unknown_class": count(f"raw where CRASH_CLASS <> '01' and CRASH_CLASS not in {REPORTABLE}"),
            "repeated": count("counted") - count("once")}


if __name__ == "__main__":
    print(f"Wrote {PROCESSED}: {build()}")
