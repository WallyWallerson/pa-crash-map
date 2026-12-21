"""Connecticut: data/processed/ct_crashes.parquet, one row per crash, from the raw files of pipeline/download_ct.py.

Run from the project folder:   python -m pipeline.build_ct

Column names match the other states'. The values are Connecticut's own words; pipeline/ct_values.csv lists every word we
accept, and the build stops on a new one. The data says whether a crash was fatal, not how many people died, so
fatal_count and nonfatal_injury_count are 1 or 0 PER CRASH here: a fatal crash, or a crash whose worst injury wasn't fatal.
The site calls them "fatal crashes" and "injury crashes", never "deaths" (web/src/usStates.ts, decision 91).
"""

import csv
from pathlib import Path

import duckdb

from pipeline import places_ct
from pipeline.places import CENSUS

RAW = Path("data/raw/ct")
PROCESSED = Path("data/processed/ct_crashes.parquet")
VALUES = Path(__file__).with_name("ct_values.csv")
# shortcut: a rectangle around Connecticut, so a point just over a border counts as "in CT" (like the other states)
BOX = {"lat_min": 40.95, "lat_max": 42.06, "lon_min": -73.74, "lon_max": -71.78}
TEXT_COLUMNS = {"severity": "MostSevereInjury", "weather1": "WeatherCondition", "illumination": "LightCondition",
                "road_condition": "TrafficSurfaceCondition", "collision_type": "MannerOfCrashCollisionImpact",
                "intersect_type": "TypeOfIntersection", "first_event": "FirstHarmfulEvent",
                "school_bus": "SchoolBusRelated", "work_zone": "IsCrashRelatedToAWorkZone"}
FATAL, HURT = "Fatal Injury (K)", ("Suspected Serious Injury (A)", "Suspected Minor Injury (B)", "Possible Injury (C)")
# Mashantucket (a tribal reservation) isn't a Census town: its land, and nearly every crash there, is inside Ledyard.
TOWN = "case CrashTownName when 'Mashantucket' then 'Ledyard' else CrashTownName end"
NOT_RECORDED = "Not recorded"  # our word for a blank worst injury


def flag(column: str, yes: list[str], unknown: str = "Unknown") -> str:
    """1 for these words, 0 for any other word, empty for "Unknown" or blank."""
    words = ", ".join(f"'{w}'" for w in yes)
    return f"case when {column} is null or {column} = '{unknown}' then null when {column} in ({words}) then 1 else 0 end"


FLAGS = {
    # Only the FIRST thing hit is in this data, so a pedestrian or cyclist hit later in a crash isn't counted
    "pedestrian": flag("first_event", ["Pedestrian"]), "bicycle": flag("first_event", ["Pedalcycle/Pedalcyclist"]),
    "deer_related": flag("first_event", ["Deer"]), "overturned": flag("first_event", ["Overturn/Rollover"]),
    "school_bus": flag("school_bus", ["Yes, School Bus Directly Involved", "Yes, School Bus Indirectly Involved"]),
    "work_zone": flag("work_zone", ["Yes"]),
    "wet_road": flag("road_condition", ["Wet"]), "icy_road": flag("road_condition", ["Ice / Frost"]),
    "snow_slush_road": flag("road_condition", ["Snow", "Slush"]),
}


def allowed_values() -> dict[str, set[str]]:
    allowed: dict[str, set[str]] = {}
    with VALUES.open(encoding="utf-8", newline="") as f:
        for row in csv.DictReader(f):
            allowed.setdefault(row["field"], set()).add(row["ct_value"])
    return allowed


def build(raw: Path = RAW, out: Path = PROCESSED, census: Path | None = CENSUS) -> int:
    """Returns the number of crashes. census=None leaves the county empty (the tests use that)."""
    if not list(raw.glob("crashes_*.csv.gz")):
        raise SystemExit(f"No Connecticut files in {raw}. Run: python -m pipeline.download_ct")
    con = duckdb.connect()
    con.execute("create table counties (town text, county text)")
    if census:
        con.executemany("insert into counties values (?, ?)", [(r[1], r[8]) for r in places_ct.town_places(census)[0] if r[0] == "town"])
    words = ", ".join(f"nullif(trim({src}), '') as {name}" for name, src in TEXT_COLUMNS.items())
    con.execute(f"""create table words as select *, {words}
        from read_csv('{(raw / "crashes_*.csv.gz").as_posix()}', all_varchar = true, header = true)""")

    allowed = allowed_values()
    for field in TEXT_COLUMNS:
        found = {v for (v,) in con.execute(f"select distinct {field} from words where {field} is not null").fetchall()}
        if new := found - allowed[field]:
            raise SystemExit(f"New words in Connecticut's {field}: {sorted(new)}. Check what they mean, then add them to {VALUES}.")
    if dupes := con.execute("select CrashID from words group by 1 having count(*) > 1 limit 5").fetchall():
        raise SystemExit(f"The same Connecticut crash number is in the data more than once, e.g. {dupes}. Download all years again.")

    flags = ", ".join(f"{sql} as {name}" for name, sql in FLAGS.items())
    con.execute(f"""create table crashes as select 'CT' as state, CrashID as crn, CrashDateYear::int as year,
            CrashDateMonth::int as month, DayofWeekNumeric::int as day_of_week, -- 1 = Sunday, like the other states
            try_cast(CrashTimeHour as int) as hour, county, {TOWN} as municipality,
            coalesce(severity, '{NOT_RECORDED}') as severity, weather1, illumination, road_condition, collision_type, intersect_type,
            (coalesce(severity, '') = '{FATAL}')::int as fatal_count, (coalesce(severity, '') in {HURT})::int as nonfatal_injury_count,
            try_cast(lat as double) as lat, try_cast(lon as double) as lon,
            nullif(trim(concat_ws(' & ', nullif(trim(NameOfRoadway), ''), nullif(trim(NameOfIntersectingRoadway), ''))), '') as street,
            {flags},
            case when lat is null or lon is null then 'missing'
                 when lat::double between {BOX['lat_min']} and {BOX['lat_max']} and lon::double between {BOX['lon_min']} and {BOX['lon_max']}
                 then 'ok' else 'outside_ct' end as location_status
        from words left join counties on town = {TOWN}""")
    if census and (odd := con.execute("select distinct municipality from crashes where county is null and municipality is not null").fetchall()):
        raise SystemExit(f"Connecticut towns with no Census match: {odd}")
    out.parent.mkdir(parents=True, exist_ok=True)
    con.execute(f"copy (select * from crashes order by year, crn) to '{out.as_posix()}' (format parquet, compression zstd)")
    return con.execute("select count(*) from crashes").fetchall()[0][0]


if __name__ == "__main__":
    print(f"Wrote {PROCESSED} ({build():,} crashes)")
