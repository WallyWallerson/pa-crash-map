"""Maine: data/processed/me_crashes.parquet, one row per crash, from the raw files of pipeline/download_me.py.

Run from the project folder:   python -m pipeline.build_me

MaineDOT writes every code next to its word. Both must be in pipeline/me_values.csv, or the build stops.
Maine counts people: fatal_count = NO_OF_K_INJ (killed), serious_injury_count = NO_OF_A_INJ, like Pennsylvania.
What each field means: docs/me/DATA_NOTES.md.
"""

import csv
import re
from pathlib import Path

import duckdb

from pipeline import places_me
from pipeline.places import CENSUS

RAW = Path("data/raw/me")
PROCESSED = Path("data/processed/me_crashes.parquet")
VALUES = Path(__file__).with_name("me_values.csv")
# shortcut: a rectangle around Maine, so a point just over a border counts as "in Maine" (like the other states)
BOX = {"lat_min": 42.97, "lat_max": 47.46, "lon_min": -71.09, "lon_max": -66.94}
CODED = {"collision_type": "TYPE_OF_CRASH", "weather1": "WEATHER_CONDITION", "illumination": "LIGHT_CONDITION", "road_condition": "ROAD_SURF_COND",
         "place": "TYPE_OF_LOCATION", "school_bus": "SCHOOL_BUS_RELATED", "work_zone": "WORKZONE_IN_OR_NEAR"}
YES_NO = {"pedestrian": "PED_YN", "bicycle": "BICYCLE_YN", "motorcycle": "MOTORCYCLE_YN"}
FATAL = "Fatal Injury (K)"
ANIMALS = ("Deer", "Moose", "Bear", "Turkey", "All Other Animal")
CROSSINGS = ("Three Leg Intersection", "Four Leg Intersection", "Five or More Leg Intersection", "Traffic Circle/Roundabout")
SPEEDING = ("Exceeded Posted Speed Limit", "Drove Too Fast For Conditions")
ACTIONS = [f"DRIVER_ACTION{a}_UNIT{u}_DESCR" for u in (1, 2) for a in (1, 2)]

# One crash each, and the map point lies in another county than the township MaineDOT names: they count for the county, for no town
NO_TOWN = {("021", "T1 R10 WELS"), ("021", "T10 R10 WELS")}

# Not a street people know: ramps, inventory numbers, and private entrances ("Z RD", "ENTRANCE TO ...")
NO_STREET = re.compile(r"^(UNNAMED|(RD )?INV |RD (INV )?\d)|\bRAMP\b|\bZ RD\b|^ENT(RANCE)? |\bTO\b")


def street(road: str | None, node: str | None) -> str | None:
    """The street on the crash card. At an intersection the names come from MaineDOT's node: "Int of ELM ST  MAIN ST" -> "ELM ST & MAIN ST",
    with the road the crash was coded to first. Neither list has house numbers."""
    names = []
    if node and " of " in node:
        names = re.split(r"\s{2,}", node.split("Int of ", 1)[-1].strip())
        if len(node) >= 80:  # MaineDOT cuts its text at 80 letters, so the last name can be half a name
            names = names[:-1]
    if road:
        names = [road, *(n for n in names if n != road)]
    names = [n.strip() for n in names if not NO_STREET.search(n)]
    if len(names) == 1 and node and "RAMP" in node:
        names.append("RAMP")
    return " & ".join(names[:2]) or None


def values() -> list[tuple[str, str, str, str]]:
    """(field, code, MaineDOT's word, our word)"""
    with VALUES.open(encoding="utf-8", newline="") as f:
        return [tuple(r.values()) for r in csv.DictReader(f)]


def build(raw: Path = RAW, out: Path = PROCESSED, census: Path | None = CENSUS) -> int:
    """Returns the number of crashes. census=None keeps MaineDOT's own town names (the tests use that)."""
    if not list(raw.glob("crashes_*.csv.gz")):
        raise SystemExit(f"No Maine files in {raw}. Run: python -m pipeline.download_me")
    con = duckdb.connect()
    con.create_function("street", street, ["VARCHAR", "VARCHAR"], "VARCHAR", null_handling="special")
    con.execute("create table word (field text, code text, theirs text, word text)")
    con.executemany("insert into word values (?, ?, ?, ?)", values())
    for table, files in {"raw": "crashes_*", "nodes": "nodes", "roads": "roads"}.items():
        con.execute(f"create table {table} as select * from read_csv('{(raw / f'{files}.csv.gz').as_posix()}', all_varchar = true, header = true)")

    for name, column in CODED.items():
        if new := con.execute(f"""select distinct {column}, {column}_DESCR from raw where {column} is not null and not exists
                (from word where field = '{name}' and code = {column}::double::int::text and theirs = {column}_DESCR)""").fetchall():
            raise SystemExit(f"New codes in Maine's {column}: {new}. Check what they mean, then add them to {VALUES}.")
    if new := con.execute("select distinct INJURY_LEVEL from raw where INJURY_LEVEL is null or INJURY_LEVEL not in (select code from word where field = 'severity')").fetchall():
        raise SystemExit(f"New codes in Maine's INJURY_LEVEL: {new}. Check what they mean, then add them to {VALUES}.")
    for column, known in {**{c: ("Y", "N") for c in YES_NO.values()}, "STATE_URBAN_RURAL": ("1", "2")}.items():
        if new := con.execute(f"select distinct {column} from raw where {column} not in {known}").fetchall():
            raise SystemExit(f"New codes in Maine's {column}: {new}. Check what they mean, then add them to build_me.py.")
    if dupes := con.execute("select CRASH_ID from raw group by 1 having count(*) > 1 limit 5").fetchall():
        raise SystemExit(f"The same Maine crash number is in the data more than once, e.g. {dupes}. Download all years again.")

    looked_up = " ".join(f"left join word {n}_w on {n}_w.field = '{n}' and {n}_w.code = {c}::double::int::text" for n, c in CODED.items())
    is_ = lambda what: f"coalesce(({what})::int, 0)"  # noqa: E731
    one_of = lambda words: "('" + "', '".join(words) + "')"  # noqa: E731
    con.execute(f"""create table crashes as
        with located as (select *, coalesce(try_cast(r.LATITUDE as double), try_cast(r.lat as double)) as y,
                                coalesce(try_cast(r.LONGITUDE as double), try_cast(r.lon as double)) as x, -- newest crashes have no shape yet, but do have these
                                make_timestamp(ACCIDENT_DATE::bigint * 1000)::date as day -- midnight in Maine = 4 or 5 AM in UTC: the same day
                         from raw r),
             -- the piece of road the crash is on: the last one that starts at or before its milepoint
             on_road as (select l.*, w.strtname from located l asof left join (select * from roads where prim_bmp is not null) w
                         on l.PRIMARY_ROUTE_NUMBER = w.prirtecode and l.PRIMARY_ROUTE_MP::double >= w.prim_bmp::double)
        select 'ME' as state, CRASH_ID as crn, ACCIDENT_YEAR::int as year, ACCIDENT_MONTH_NUM::int as month,
            ACCIDENT_DAY_OF_WEEK_NUM::int as day_of_week, -- 1 = Sunday, like the other states
            ACCIDENT_HOUR::int as hour, COUNTY_NAME as county, TOWN_NAME as municipality, COUNTY_CODE as county_code,
            severity_w.word as severity, weather1_w.word as weather1, illumination_w.word as illumination,
            road_condition_w.word as road_condition, collision_type_w.word as collision_type,
            NO_OF_K_INJ::int as fatal_count, NO_OF_A_INJ::int as serious_injury_count,
            y as lat, x as lon, street(strtname, n.NODE_DESCR) as street,
            {", ".join(f"({c} = 'Y')::int as {f}" for f, c in YES_NO.items())},
            case when school_bus_w.code in ('1', '2') then 1 when school_bus_w.code = '3' then 0 end as school_bus,
            case work_zone_w.code when '1' then 1 when '2' then 0 end as work_zone,
            {is_(" or ".join(f"coalesce({a} in {one_of(SPEEDING)}, false)" for a in ACTIONS))} as speeding_related,
            {is_("collision_type_w.word = 'Deer'")} as deer_related, {is_("collision_type_w.word = 'Moose'")} as moose_related,
            {is_(f"collision_type_w.word in {one_of(ANIMALS)}")} as animal_related,
            {is_(f"place_w.word in {one_of(CROSSINGS)}")} as intersection, {is_("place_w.word = 'Curved Road'")} as curved_road,
            place_w.word as place, -- only for a story (tours_me.py), not in the site's files
            {is_("PRIMARY_ROUTE_NAME like 'INT %'")} as interstate, (STATE_URBAN_RURAL = '2')::int as urban,
            {is_("road_condition_w.word = 'Wet'")} as wet_road, {is_("road_condition_w.word = 'Ice/Frost'")} as icy_road,
            {is_("road_condition_w.word in ('Snow', 'Slush')")} as snow_slush_road,
            case when n.NODE_DESCR like '%Int of %' then r.NODE_ID::bigint end as node,
            case when y is null or x is null or y = 0 then 'missing'
                 when y between {BOX['lat_min']} and {BOX['lat_max']} and x between {BOX['lon_min']} and {BOX['lon_max']} then 'ok' else 'outside_me' end as location_status, day
        from on_road r left join nodes n on n.NODE_ID = r.NODE_ID left join word severity_w on severity_w.field = 'severity' and severity_w.code = INJURY_LEVEL {looked_up}""")
    if wrong := con.execute("""select count(*) from crashes where year(day) <> year or month(day) <> month or dayofweek(day) + 1 <> day_of_week
                               or hour is null or hour not between 0 and 23 or (fatal_count > 0) <> (severity = ?)""", [FATAL]).fetchall()[0][0]:
        raise SystemExit(f"{wrong} Maine crashes have a date, hour or number of deaths that contradicts another field.")
    if census:
        name_towns(con, census)
    out.parent.mkdir(parents=True, exist_ok=True)
    con.execute(f"copy (select * exclude (day, county_code) from crashes order by year, crn) to '{out.as_posix()}' (format parquet, compression zstd)")
    last, = con.execute("select max(day) from crashes").fetchall()[0]
    out.with_suffix(".last_day.txt").write_text(last.isoformat(), encoding="utf-8")  # the newest year stops here (summaries_me.py)
    return con.execute("select count(*) from crashes").fetchall()[0][0]


def name_towns(con, census: Path) -> None:
    """MaineDOT's town and township names -> the Census area they are or lie in (places_me.py)."""
    towns = con.execute("select distinct '0' || county_code, municipality from crashes").fetchall()
    points = con.execute("select '0' || county_code as fp, municipality as town, lon, lat from crashes where location_status = 'ok'").df()
    found = places_me.match_towns(towns, points, census)
    if lost := sorted(set(towns) - set(found) - NO_TOWN):
        raise SystemExit(f"Maine towns with no Census area: {lost}. Check pipeline/places_me.py.")
    con.execute("create table area (fp text, town text, name text)")
    con.executemany("insert into area values (?, ?, ?)", [[*t, found.get(t)] for t in towns])
    con.execute("update crashes set municipality = a.name from area a where a.fp = '0' || county_code and a.town = municipality")


if __name__ == "__main__":
    print(f"Wrote {PROCESSED} ({build():,} crashes)")
