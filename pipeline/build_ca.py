"""California: data/processed/ca_crashes.parquet, one row per crash, from the raw files of pipeline/download_ca.py.

Run from the project folder:   python -m pipeline.build_ca

The data is the California Highway Patrol's CCRS (docs/ca/DATA_NOTES.md). It counts people: NumberKilled and NumberInjured.
How badly someone was hurt is only in the file about people, which we don't download, so there is no "seriously injured" here.
Every code and its word is in pipeline/ca_values.csv; the build stops on a code that isn't in it.

`crn` is our own row number, only for matching map dots to filters: California's crash and report numbers aren't kept.

Left out: crashes on private property (parking lots), which California's own yearly totals leave out too, and a second
copy of the same report (same police, minute, streets, distance, type, killed and injured).
"""

import csv
import re
from pathlib import Path

import duckdb

from pipeline import places_ca
from pipeline.build_va import street_name
from pipeline.places import CENSUS
from pipeline.places_de import outside

RAW = Path("data/raw/ca")
PROCESSED = Path("data/processed/ca_crashes.parquet")
VALUES = Path(__file__).with_name("ca_values.csv")
FATAL, INJURY, NO_INJURY, UNKNOWN = "Fatal", "Injury", "Property Damage Only", "Not recorded"
CODED = {"collision_type": "Collision Type Code", "illumination": "LightingCode", "road_condition": "RoadwaySurfaceCode",
         "involved": "MotorVehicleInvolvedWithCode", "pedestrian_action": "PedestrianActionCode", "hit_run": "HitRun"}
# "Cities" that are really the police of a campus, a park, a harbor or an airport, or of a place outside every city (Kensington).
# Their crashes go to the city around the map point; without a point, only the county is known.
OWN_POLICE = re.compile(r"^(UC|CSU|Cal Poly|SF Intl|San Diego (State|Harbor|Pk)|San Jose (State|Evergrn)|San Francisco State|Sonoma State|Santa Rosa Campus|"
                        r"SJ Delta|SLO Cst|Port Of|Oakland Intl|Hollister Hills|Colorado Desert|China Lake|Kensington$|Broadmoor$|Bear Valley Springs|"
                        r"San Joaquin Vly|Northern Butte)|\b(Pk Dist|Pk|Dist)$", re.I)
NEAR = 0.03  # degrees, about 3 km: a map point farther than this from its own county is a wrong point
# Numbers that are a road's name, not a house: "AVENUE 392" and "ROAD 80" in the Central Valley, "HWY 111", "29 PALMS HWY", "6 1/2 AVE"
# ("MAIN ST 1234" is a house: "ST" isn't at the start)
NUMBERED = re.compile(r"(?:^(?:[NSEW]\.? |(?:NORTH|SOUTH|EAST|WEST) )?(?:AVENUE|AVE|ROAD|RD|STREET|LANE|DRIVE)|\b(?:COUNTY ROAD|COUNTY RD|CO RD|CR|HWY|UNITED STATES|OLD|FAS|FS))"
                      r"[ .#-]*\d+\b(?! ?BLO?C?K)|\b(?:\d{1,3} HWY|29 PALMS|\d+ 1/2)\b")
HIDE, SHOW = str.maketrans("0123456789", "\ue000\ue001\ue002\ue003\ue004\ue005\ue006\ue007\ue008\ue009"), {0xE000 + d: str(d) for d in range(10)}


def clean_street(text: str | None) -> str | None:
    """The road without house and block numbers ("MONA BLVD (11600 BLOCK)" -> "MONA BLVD"), with build_va.street_name().
    A crash card must not point at someone's house. The numbers it must keep are hidden from it first."""
    if not text or not text.strip():
        return None
    name = street_name(NUMBERED.sub(lambda m: m[0].translate(HIDE), re.sub(r"\s+", " ", text.upper()).strip()), None)
    return name.translate(SHOW) if name else None


def values() -> list[tuple[str, str, str | None]]:
    """(field, California's code or word, our word)."""
    with VALUES.open(encoding="utf-8", newline="") as f:
        return [(r["field"], r["code"], r["our_word"] or None) for r in csv.DictReader(f)]


def load(con, raw: Path) -> None:
    """Table `raw`: every downloaded row, with our short names next to California's."""
    con.sql(f"""create table raw as select *, parse_filename(filename)[9:12]::int as file_year,
            strptime("Crash Date Time", '%m/%d/%Y %I:%M:%S %p') as moment, "Crash Time Description" as clock,
            "NumberKilled"::int as killed, "NumberInjured"::int as injured, coalesce("Special Condition", '') as special,
            "Collision Id"::bigint as id, trim("City Name") as city, "Latitude"::double as lat, "Longitude"::double as lon
        from read_csv('{(raw / "crashes_*.csv.gz").as_posix()}', all_varchar = true, header = true, filename = true)""")


def check(con) -> None:
    known = {}
    for field, code, _ in values():
        known.setdefault(field, []).append(code)
    for field, column in CODED.items():
        if new := con.execute(f'select distinct "{column}" from raw where "{column}" not in (select unnest(?))', [known[field]]).fetchall():
            raise SystemExit(f"New codes in California's {column}: {new}. Check what they mean, then add them to {VALUES}.")
    if new := con.execute("""select distinct s from (select trim(unnest(string_split(special, ' / '))) as s from raw)
                             where s <> '' and s not in (select unnest(?))""", [known["special"]]).fetchall():
        raise SystemExit(f"New kinds of report in California's Special Condition: {new}. Check if they are crashes we count, then add them to {VALUES}.")
    if dupes := con.sql("select id from raw group by 1 having count(*) > 1 limit 5").fetchall():
        raise SystemExit(f"The same California crash number is in the data more than once, e.g. {dupes}. Download all years again.")
    wrong, deleted, clock = con.sql("""select count(*) filter (year(moment) <> file_year), count(*) filter ("IsDeleted" <> 'False'),
        count(*) filter (not regexp_matches(clock, '^(([01][0-9]|2[0-3])[0-5][0-9]|25[0-9][0-9])$')) from raw""").fetchall()[0]
    if wrong or deleted or clock:
        raise SystemExit(f"California: {wrong} crashes outside their file's year, {deleted} deleted ones, {clock} impossible times. Look at them first.")


def match_places(con, census: Path) -> None:
    """Tables `county` (code, name, geom) and `city` (city, town: our name for it, null = its own police), and `point_town` (id, town)."""
    shapes = places_ca.shapes(census)
    con.load_extension("spatial")
    towns = shapes.sql("select name, ST_AsWKB(geom) as g from towns").df()
    counties = shapes.sql("select fips::int as fips, name, ST_AsWKB(geom) as g from counties").df()
    con.register("t", towns)
    con.register("c", counties)
    con.sql("create table town_shape as select name, ST_GeomFromWKB(g) as geom from t")
    # California numbers its counties 1 to 58 from A to Z; the Census uses the odd numbers in the same order
    con.sql("create table county as select (fips + 1) // 2 as code, name, ST_GeomFromWKB(g) as geom from c")
    by_key = {places_ca.city_key(n): n for n in towns.name}
    con.execute("create table city (city text, town text)")
    unknown = []
    for (name,) in con.sql("select distinct city from raw where city is not null and city <> 'Unincorporated'").fetchall():
        town = by_key.get(places_ca.city_key(name))
        if not town and not OWN_POLICE.search(name) and name not in places_ca.NEW_CITIES.values():
            unknown.append(name)
        con.execute("insert into city values (?, ?)", [name, town])
    if unknown:
        raise SystemExit(f"California cities with no Census match: {sorted(unknown)}. Fix them in places_ca.py, or add their police to OWN_POLICE.")


def build(raw: Path = RAW, out: Path = PROCESSED, census: Path | None = CENSUS) -> int:
    """Returns the number of crashes. census=None: no borders, so the city names stay as they are and no point is checked (the tests use that)."""
    if not list(raw.glob("crashes_*.csv.gz")):
        raise SystemExit(f"No California files in {raw}. Run: python -m pipeline.download_ca")
    con = duckdb.connect()
    con.sql("set enable_progress_bar = false")
    con.sql("set preserve_insertion_order = false")
    con.execute("create table word (field text, code text, word text)")
    con.executemany("insert into word values (?, ?, ?)", values())
    load(con, raw)
    check(con)
    con.create_function("clean_street", clean_street, ["VARCHAR"], "VARCHAR", null_handling="special")
    con.create_function("outside", outside, ["VARCHAR"], "VARCHAR")
    con.sql("""create table road as select r, clean_street(r) as name from
               (select distinct "PrimaryRoad" as r from raw union select distinct "SecondaryRoad" from raw) where r is not null""")
    if census:
        con.install_extension("spatial")
        match_places(con, census)
    else:
        con.sql("create table city as select distinct city, city as town from raw where city <> 'Unincorporated'")
        con.sql("create table county as select distinct \"County Code\"::int as code, 'County ' || \"County Code\" as name from raw")

    # One copy of each report. Only when the time is known: two crashes with an unknown time can really be two
    con.sql("""create table keep as select id from (select id, special, clock, row_number() over (partition by "NCIC Code", moment, clock, "PrimaryRoad",
            "SecondaryRoad", "SecondaryDistance", "Collision Type Code", killed, injured order by id) as copy from raw)
        where not contains(special, 'Private Property') and (copy = 1 or coalesce(clock, '0000') = '0000' or clock >= '2400')""")
    word = lambda field: f"(select word from word w where w.field = '{field}' and w.code = \"{CODED[field]}\")"  # noqa: E731
    # typed words ("SMOKE", "HAIL") are what the guide calls "F - Other"
    weather = lambda c: f"""case when "{c}" is null then null when upper("{c}") in (select code from word where field = 'weather')
                            then (select word from word where field = 'weather' and code = upper("{c}")) else 'Other' end"""  # noqa: E731
    text = """concat_ws(' ', "Road Condition 1", "Road Condition 2")"""
    violation = """regexp_extract(coalesce("Primary Collision Factor Violation", ''), '(^|[^0-9])(2[0-9]{4})([^0-9]|$)', 2)"""
    con.sql(f"""create table crashes as select 'CA' as state, file_year || '-' || lpad((row_number() over (partition by file_year order by raw.id))::text, 6, '0') as crn, file_year as year, month(moment)::int as month,
            (dayofweek(moment) + 1)::int as day_of_week, -- 1 = Sunday, like the other states
            -- 2500 = unknown in California's files. 0000 means midnight OR unknown: a quarter of those crashes were in daylight,
            -- against 1 or 2% of the ones at 0:01-0:59 (docs/ca/DATA_NOTES.md). So it counts as unknown, like Virginia's
            case when clock between '0001' and '2359' then clock[1:2]::int end as hour,
            county.name as county, case when raw.city in ('Unincorporated', {", ".join(f"'{c}'" for c in places_ca.NEW_CITIES.values())}) then outside(county.name) else city.town end as municipality,
            case when killed > 0 then '{FATAL}' when injured > 0 then '{INJURY}' when killed = 0 and injured = 0 then '{NO_INJURY}' else '{UNKNOWN}' end as severity,
            killed as fatal_count, injured as nonfatal_injury_count,
            {word('collision_type')} as collision_type, {weather('Weather 1')} as weather1, {weather('Weather 2')} as weather2,
            {word('illumination')} as illumination, {word('road_condition')} as road_condition, {word('involved')} as involved,
            raw.lat, raw.lon, road.name as street, cross_road.name as cross_street, left("NCIC Code", 1) = '9' as highway_patrol,
            "NCIC Code" as police,
            case when "MotorVehicleInvolvedWithCode" = 'B' or "PedestrianActionCode" > 'A' or "Collision Type Code" = 'G' then 1
                 when coalesce("MotorVehicleInvolvedWithCode", "PedestrianActionCode", "Collision Type Code") is not null then 0 end as pedestrian,
            ("MotorVehicleInvolvedWithCode" = 'G')::int as bicycle, ("MotorVehicleInvolvedWithCode" = 'H')::int as animal_related,
            ("HitRun" is not null)::int as hit_run, ("Collision Type Code" = 'F')::int as overturned,
            ({violation} in ('22349', '22350'))::int as speeding_related, ({violation} in ('23152', '23153'))::int as alcohol_related,
            contains(upper(concat_ws(' ', "Weather 1", "Weather 2")), 'FOG')::int as fog, contains({text}, 'CONSTRUCTION')::int as work_zone, ("IsHighwayRelated" = 'True')::int as highway,
            ("IsFreeway" = 'True')::int as freeway, -- only the Highway Patrol fills this in
            ("RoadwaySurfaceCode" = 'B')::int as wet_road, ("RoadwaySurfaceCode" = 'C')::int as snow_slush_road,
            case when raw.lat is null or raw.lon is null then 'missing' else 'ok' end as location_status, moment::date as day
        from raw join keep on keep.id = raw.id left join city on city.city = raw.city left join county on county.code = "County Code"::int
        left join road on road.r = "PrimaryRoad" left join road cross_road on cross_road.r = "SecondaryRoad" """)
    if census:
        con.sql(f"""create table near as select crn from crashes join county on county.name = crashes.county
                    where location_status = 'ok' and ST_DWithin(geom, ST_Point(lon, lat), {NEAR})""")
        con.sql("update crashes set location_status = 'wrong_point' where location_status = 'ok' and crn not in (select crn from near)")
        con.sql("""create table by_point as select c.crn, any_value(t.name) as town, any_value(outside(c.county)) as rest from crashes c
                   left join town_shape t on ST_Contains(t.geom, ST_Point(c.lon, c.lat))
                   where municipality is null and location_status = 'ok' group by 1""")
        con.sql("update crashes set municipality = coalesce(town, rest) from by_point where by_point.crn = crashes.crn")
    out.parent.mkdir(parents=True, exist_ok=True)
    con.sql("set preserve_insertion_order = true")
    con.sql(f"copy (select * exclude (day) from crashes order by year, crn) to '{out.as_posix()}' (format parquet, compression zstd)")
    last, = con.sql("select max(day) from crashes").fetchall()[0]
    out.with_suffix(".last_day.txt").write_text(last.isoformat(), encoding="utf-8")  # the newest year stops here (summaries_ca.py)
    return con.sql("select count(*) from crashes").fetchall()[0][0]


if __name__ == "__main__":
    print(f"Wrote {PROCESSED} ({build():,} crashes)")
