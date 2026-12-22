"""Maryland: data/processed/md_crashes.parquet, one row per crash, from the files downloaded by hand (docs/md/DATA_NOTES.md says how).

Run from the project folder:   python -m pipeline.build_md

Column names match the other states'. What's special about Maryland (docs/md/DATA_NOTES.md, decisions 124-127):
- Police switched to a new crash report on January 1, 2024. The two kinds of file have other columns and other words, so each has
  its own list in pipeline/md_values.csv (`from_year` 2019 or 2024). The build stops on a word that isn't there.
- The data says whether a crash was fatal, not how many people died, so fatal_count and nonfatal_injury_count are 1 or 0 PER CRASH,
  like Connecticut's and Delaware's: the site says "fatal crashes", never "deaths".
- The only crash number is the police report number. It is used to find repeated crashes and then dropped: `crn` is our own.
- There is no town: it comes from the map point (pipeline/places_md.py).
"""

import csv
import re
from pathlib import Path

import duckdb

from pipeline import build_va, places_md
from pipeline.places import CENSUS

RAW = Path("data/raw/md")
PROCESSED = Path("data/processed/md_crashes.parquet")
VALUES = Path(__file__).with_name("md_values.csv")
FATAL, HURT = "Fatal Crash", "Injury Crash"
# shortcut: a rectangle around Maryland, only used when the Census borders aren't there (the tests)
BOX = {"lat_min": 37.88, "lat_max": 39.73, "lon_min": -79.49, "lon_max": -74.98}
NEAR = 0.02  # degrees, about 2 km: a map point farther than this from the crash's own county is wrong
# Two points stand for "place unknown": each was used for crashes in 20 or more of the 24 counties. The first is in Virginia.
DEFAULT_POINTS = "((38.953, -77.338), (39.219, -76.665))"
# our name -> (column until 2023, column since 2024)
COLUMNS = {"severity": ("Reporttype", "Crash Severity Description"), "county": ("CountyOfCrash", "Crash County Description"),
           "illumination": ("Lighting", "Light Description"), "road_condition": ("Surfacecondition", "Surface Description"),
           "collision_type": ("Collisiontype", "CollisionImpact Description"), "school_bus": ("Schoolbusinvolvement", "SchoolBusRelated"),
           "work_zone": ("MaintenanceZone", "Work Zone Crash"), "harm": ("Harmfuleventone", "FirstHarmEvent Description"),
           "harm2": ("Harmfuleventtwo", "SecondHarmEvent Description")}
OTHER = {"id": ("Reportnumber", "Reportnumber"), "day": ("Crashdate", "Crashdate"), "time": ("Timeofcrash", "Crashtime"),
         "lat": ("Latitude", "Latitude"), "lon": ("Longitude", "Longitude"), "road": ("Road Name", "RoadName"),
         "route": ("Route Number", "Route Number"), "route_type": ("Route Type", "RouteType Description")}
ROUTES = {"interstate route": "I-", "united states route": "US ", "united state route": "US ", "maryland route": "MD "}
# "CRAIN HWY (SB/L)": the southbound lanes. "BALTO BELTWAY (INNER LOOP)", "I 95 (NB LOCAL)"
DIRECTION = re.compile(r" *\((?:[NSEW]B(?:/L| LOCAL)?|INNER LOOP|OUTER LOOP)\)")


def road_name(road: str | None, route: str | None, route_type: str | None) -> str | None:
    """The road without its direction or house numbers: "6500 EASTERN AVE" -> "EASTERN AVE" (a crash card must not point at someone's
    house). A road without a name gets its route number: "NO NAME" on Interstate 95 -> "I-95"."""
    number = route if route and route.isdigit() and int(route) else None
    text = DIRECTION.sub("", (road or "").upper())
    # build_va.street_name() knows which numbers are routes, but not Maryland's "MD 450" and "IS695"
    text = re.sub(r"\bMD ?(?=\d)", "S.R ", re.sub(r"\bIS ?(?=\d)", "I-", text))
    text = (build_va.street_name(text, f"US{int(number):05d}" if number else None) or "").replace("S.R ", "MD ")
    if text and text != "NO NAME":
        return text
    prefix = ROUTES.get((route_type or "").lower())
    return f"{prefix}{int(number)}" if prefix and number else None


def values() -> list[tuple[str, int, str, str | None]]:
    """(field, first year of that kind of file, Maryland's word, our word). An empty word means "not recorded"."""
    with VALUES.open(encoding="utf-8", newline="") as f:
        return [(r["field"], int(r["from_year"]), r["md_word"], r["our_word"] or None) for r in csv.DictReader(f)]


def build(raw: Path = RAW, out: Path = PROCESSED, census: Path | None = CENSUS) -> int:
    """Returns the number of crashes. census=None: no towns, and only a rough check of the map points (the tests use that)."""
    files = {2019: raw / "reports_2019_2023.csv", 2024: raw / "reports_202[4-9].csv"}
    if not files[2019].exists() or not list(raw.glob(files[2024].name)):
        raise SystemExit(f"The Maryland files aren't in {raw}. docs/md/DATA_NOTES.md says how to download them.")
    con = places_md.shapes(census) if census else duckdb.connect()
    con.create_function("road_name", road_name, ["VARCHAR"] * 3, "VARCHAR", null_handling="special")
    parts = []
    for i, (since, path) in enumerate(files.items()):
        picked = ", ".join(f'"{both[i]}" as {name}' for name, both in {**COLUMNS, **OTHER}.items())
        # only since 2024 does "Intersection or Related" come with the cross street's name (pipeline/hotspots_md.py)
        cross = ('case when "JunctionRelated Description" = \'Intersection or Related\' then "IntersectingRoadName" end' if since == 2024 else "null::text")
        parts.append(f"""select {since} as since, {picked}, {cross} as cross_road
                         from read_csv('{path.as_posix()}', all_varchar = true, header = true, nullstr = '', union_by_name = true)""")
    con.execute("create table raw as " + " union all ".join(parts))
    if dupes := con.execute("select id, count(*) from raw group by 1 having count(*) > 1 limit 5").fetchall():
        raise SystemExit(f"{len(dupes)} or more Maryland crashes are in the files twice. Download the years again, without overlapping dates.")
    con.execute("create table word (field text, since int, code text, word text)")
    con.executemany("insert into word values (?, ?, ?, ?)", values())
    for name in COLUMNS:
        field = "harm" if name == "harm2" else name
        if new := con.execute(f"""select distinct since, {name} from raw where {name} is not null
                                  and (since, {name}) not in (select (since, code) from word where field = '{field}')""").fetchall():
            raise SystemExit(f"New words in Maryland's {name}: {new}. Check what they mean, then add them to {VALUES}.")
    looked_up = " ".join(f"left join word {n}_w on {n}_w.field = '{'harm' if n == 'harm2' else n}' and {n}_w.since = raw.since and {n}_w.code = raw.{n}"
                         for n in COLUMNS)
    con.execute(f"""create table words as select strptime(day, '%m/%d/%Y')::date as day, id, time, lat::double as lat, lon::double as lon,
                        road_name(road, route, route_type) as street, cross_road, {", ".join(f"{n}_w.word as {n}" for n in COLUMNS)}
                    from raw {looked_up}""")
    con.execute("create table spot (lat double, lon double, county text, status text, town text)")
    if census:
        places_md.locate(con, NEAR)  # fills `spot` for every map point
    else:
        con.execute(f"""insert into spot select distinct lat, lon, county, case when lat between {BOX['lat_min']} and {BOX['lat_max']}
                        and lon between {BOX['lon_min']} and {BOX['lon_max']} then 'ok' else 'wrong_place' end, null from words where lat is not null""")
    has = lambda what: f"(coalesce(harm, '') = '{what}' or coalesce(harm2, '') = '{what}')::int"  # noqa: E731
    con.execute(f"""create table crashes as select 'MD' as state,
            -- numbered in a mixed-up order, so a number doesn't tell when in the year a crash was
            year(day) || '-' || lpad((row_number() over (partition by year(day) order by md5(id)))::text, 6, '0') as crn, year(day)::int as year,
            month(day)::int as month, (dayofweek(day) + 1)::int as day_of_week, -- 1 = Sunday, like the other states
            -- 99:99 = unknown. 00:00 is a real midnight: none of those crashes were in daylight
            case when time <> '99:99' then time[1:2]::int end as hour, w.county, s.town as municipality,
            severity, null::text as weather1, -- the crash table has no weather since 2024
            illumination, road_condition, collision_type,
            (severity = '{FATAL}')::int as fatal_count, (severity = '{HURT}')::int as nonfatal_injury_count, w.lat, w.lon, street,
            {has("pedestrian")} as pedestrian, {has("bicycle")} as bicycle,
            {has("animal")} as deer_related, -- any animal: Maryland doesn't say which (the site calls it "Animal")
            {has("overturned")} as overturned, (work_zone = 'yes')::int as work_zone, (school_bus = 'yes')::int as school_bus,
            (road_condition = 'Wet')::int as wet_road, (road_condition = 'Ice/Frost')::int as icy_road,
            (road_condition in ('Snow', 'Slush'))::int as snow_slush_road,
            case when w.lat is null or w.lon is null then 'missing' when (w.lat, w.lon) in {DEFAULT_POINTS} then 'default_point'
                 else s.status end as location_status, cross_road, day
        from words w left join spot s on s.lat = w.lat and s.lon = w.lon and s.county = w.county""")
    con.execute("update crashes set municipality = null where location_status <> 'ok'")
    if wrong := con.execute("select count(*) from crashes where hour > 23 or severity is null or county is null or location_status is null").fetchall()[0][0]:
        raise SystemExit(f"{wrong} Maryland crashes have an impossible hour, or no severity, county or map check.")
    out.parent.mkdir(parents=True, exist_ok=True)
    con.execute(f"copy (select * exclude (day) from crashes order by year, crn) to '{out.as_posix()}' (format parquet, compression zstd)")
    last, = con.execute("select max(day) from crashes").fetchall()[0]
    out.with_suffix(".last_day.txt").write_text(last.isoformat(), encoding="utf-8")  # the newest year stops here (summaries_md.py)
    return con.execute("select count(*) from crashes").fetchall()[0][0]


if __name__ == "__main__":
    print(f"Wrote {PROCESSED} ({build():,} crashes)")
