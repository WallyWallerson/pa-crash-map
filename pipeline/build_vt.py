"""Vermont: data/processed/vt_crashes.parquet, one row per crash, from the raw files of pipeline/download_vt.py.

Run from the project folder:   python -m pipeline.build_vt

Column names match the other states'. pipeline/vt_values.csv lists every word Vermont uses, and the build stops on a new one. An
empty our_word means "not recorded".
What's special about Vermont (docs/vt/DATA_NOTES.md, decisions 119-122):
- Rows without a crash type are left out: nearly all are "non-reportable" incidents, without a police report.
- The data says whether a crash was fatal, not how many people died, so fatal_count and nonfatal_injury_count are 1 or 0 PER
  CRASH, like Connecticut's: the site says "fatal crashes", never "deaths".
- `crn` is our own row number, only for matching map dots to filters. Vermont's report numbers are never downloaded.
- Motorcycles aren't used: the data has none at all from August 2020 to April 2022.
"""

import csv
import re
from pathlib import Path

import duckdb

from pipeline import places_vt
from pipeline.places import CENSUS

RAW = Path("data/raw/vt")
PROCESSED = Path("data/processed/vt_crashes.parquet")
VALUES = Path(__file__).with_name("vt_values.csv")
# shortcut: a rectangle around Vermont, so a point just over a border counts as "in VT" (like the other states)
BOX = {"lat_min": 42.72, "lat_max": 45.02, "lon_min": -73.44, "lon_max": -71.46}
COLUMNS = {"severity": "InjuryType", "weather": "Weather", "illumination": "DayNight", "road_condition": "SurfaceCondition",
           "collision_type": "DirOfCollision", "place": "RoadCharacteristics", "animal": "Animal", "impairment": "Impairment", "involving": "Involving"}
FATAL, HURT = "Fatal", "Injury"

# Vermont's own list numbers for town roads and federal-aid roads, written before the name: "TH-4 (141 EAST LAKE ROAD)"
LIST_NUMBER = re.compile(r"\b(T\.?H\.?|FA[USP]?|MIN\.? ?C\w*|MC)[ #.-]*\d+\b")
MILE_MARKER = re.compile(r"\b(MM|MP|MILE ?(MARKER|POST)?)[ #.:-]*\d[\d./]*")
# A number stays only when it is a route or an exit: "US-7", "VT RT 100-C", "EXIT 16"
ROUTE_BEFORE = re.compile(r"\b(U\.? ?S\.?|V\.?T\.?|VERMONT|I|INTERSTATE|RTE?S?|ROUTE|HWY|HIGHWAY|EXIT|TOWN ROAD)[ .#-]*$")
ROAD_WORD = re.compile(r"\b(US|VT|VERMONT|I|INTERSTATE|RTE?|ROUTE|HWY|HIGHWAY|EXIT)[ .#-]*\d+|"
                       r"\b(RO?A?D|STR?|STREET|AVE?|AVENUE|HWY|HIGHWAY|(?<!^)DR|DRIVE|BYP|BYPASS|CAUSEWAY|LN|LANE|BLVD|BOULEVARD|PKWY|PARKWAY|PL|PLACE|"
                       r"CT|COURT|CIR|CIRCLE|WAY|WY|TER|TERRACE|HILL|EXT|EXTENSION|TPKE|TURNPIKE|PIKE|ROW|SQ|SQUARE|LOOP|TRL|TRAIL|BRIDGE|"
                       r"ROUNDABOUT|ROTARY|RAMP)\b")
AFTER = re.compile(r"\d*[A-Z]?\b([ -]?[A-Z]\b)?([ .,/-]*(N|S|E|W|[NSEW]B|[NSEW]/B|NORTH|SOUTH|EAST|WEST)(BOUND)?\b)?")  # the rest of a route number, a direction


def street_name(text: str | None) -> str | None:
    """The street without house numbers: "499 Canal St", "US-2 (1220 Williston Road)" and "103-109 Ethan Allen Hwy" lose them, so a
    crash card never points at someone's house. Police type this field by hand; what doesn't read like a road ("Harris Lot",
    a shop, a home, a doctor's name) is left out."""
    if not text:
        return None
    text = re.sub(r"[()\s]+", " ", text.upper())
    text = MILE_MARKER.sub(" ", LIST_NUMBER.sub(" ", text))
    parts, at = [], 0
    for m in re.finditer(r"(?<![A-Z0-9])\d[\d/.,-]*(?!\d)(?!(ST|ND|RD|TH)\b)([ -]?[A-Z]\b)?", text):  # not 5TH
        digits = re.match(r"\d+", m[0])[0]
        if ROUTE_BEFORE.search(text[:m.start()]) and len(digits) <= 3:
            continue
        parts.append(text[at:m.start()])
        at = m.start() + len(re.match(r"\d[\d/.,-]*", m[0])[0]) + (1 if re.match(r"\d[\d/.,-]*[A-Z]", m[0]) else 0)  # "12A OAK ST"
    text = "".join([*parts, text[at:]])
    text = re.sub(r"\b(BLO?C?K( OF)?|IN FRONT OF|IFO|APT|LOT|UNIT)\b\.?", " ", text)
    text = re.sub(r"\s+", " ", text).strip(" /,&@+#.;:-")
    roads = [*ROAD_WORD.finditer(text)]
    if not roads or re.search(r"\b(MD|DDS|DMD|LLC|INC)\b", text):
        return None
    return text[:roads[-1].end()] + (AFTER.match(text, roads[-1].end()) or [""])[0]  # "WILLISTON ROAD FAMILY DENTAL"


def values() -> list[tuple[str, str, str | None]]:
    """(field, Vermont's word, our word or None)."""
    with VALUES.open(encoding="utf-8", newline="") as f:
        return [(r["field"], r["vt_value"], r["our_word"] or None) for r in csv.DictReader(f)]


def build(raw: Path = RAW, out: Path = PROCESSED, census: Path | None = CENSUS) -> dict[str, int]:
    """Returns what was kept and left out. census=None: Vermont's own town names, unchecked (the tests use that)."""
    if not list(raw.glob("crashes_*.csv.gz")):
        raise SystemExit(f"No Vermont files in {raw}. Run: python -m pipeline.download_vt")
    con = duckdb.connect()
    con.create_function("street_name", street_name, ["VARCHAR"], "VARCHAR", null_handling="special")
    con.execute(f"""create table raw as select *, regexp_extract(filename, '(\\d{{4}})\\.csv', 1)::int as year,
                        make_timestamp(ACCIDENTDATE::bigint * 1000) as t -- Vermont's clock time, saved as if it were UTC
                    from read_csv('{(raw / "crashes_*.csv.gz").as_posix()}', all_varchar = true, header = true, filename = true)""")
    con.execute(f"""create table pairs as select regexp_extract(filename, '(\\d{{4}})\\.csv', 1)::int as year, pair, OBJECTID::varchar as id
                    from read_csv('{(raw / "repeats_*.csv").as_posix()}', header = true, filename = true, columns = {{'pair': 'int', 'OBJECTID': 'bigint'}})""")
    if con.execute("select count(*) - count(distinct (year, OBJECTID)) from raw").fetchall()[0][0]:
        raise SystemExit("The same Vermont row is in the data more than once. Download that year again.")
    if wrong := con.execute("select count(*) from raw where year(t) <> year").fetchall()[0][0]:
        raise SystemExit(f"{wrong} Vermont crashes have a date outside their year.")
    con.execute("create table counted as select * from raw where coalesce(InjuryType, '') <> ''")

    con.execute("create table word (field text, vt text, word text)")
    con.executemany("insert into word values (?, ?, ?)", values())
    for field, column in COLUMNS.items():
        if new := con.execute(f"""select distinct {column} from counted where coalesce({column}, '') <> ''
                                  and {column} not in (select vt from word where field = '{field}')""").fetchall():
            raise SystemExit(f"New words in Vermont's {column}: {new}. Check what they mean, then add them to {VALUES}.")

    # The same crash twice: one report number, on one day in one town (nearly all are from late 2019 and early 2020)
    con.execute("""create table once as select c.* from counted c left join pairs p on p.year = c.year and p.id = c.OBJECTID
                   qualify p.pair is null or row_number() over (partition by c.year, p.pair, c.t::date, c.CITYORTOWNid order by c.t desc, c.OBJECTID) = 1""")

    towns = con.execute("select distinct CITYORTOWN, CITYORTOWNid from once where CITYORTOWN is not null").fetchall()
    found = (places_vt.match(places_vt.shapes(census), towns) if census
             else {t: (t, places_vt.COUNTIES[int(code.zfill(4)[:2]) - 1]) for t, code in towns})
    con.execute("create table town (vt text, name text, county text)")
    con.executemany("insert into town values (?, ?, ?)", [(t, *place) for t, place in found.items()])

    looked_up = ", ".join(f"(select word from word where field = '{f}' and vt = {c}) as {f}" for f, c in COLUMNS.items())
    # Vermont gives each place twice, as columns and as a map point. They differ for 2,590 crashes; the columns are in the named town more often
    con.execute(f"""create table words as select * exclude (lat, lon), coalesce(try_cast(LATITUDE as double), try_cast(lat as double)) as y,
        coalesce(try_cast(LONGITUDE as double), try_cast(lon as double)) as x, {looked_up} from once""")
    is_ = lambda column, *yes: f"({column} in ({', '.join(map(repr, yes))}))::int"  # noqa: E731  (empty stays empty)
    con.execute(f"""create table crashes as select 'VT' as state,
            year || '-' || lpad(row_number() over (partition by year order by t, OBJECTID::bigint)::text, 5, '0') as crn,
            year, month(t)::int as month, (dayofweek(t) + 1)::int as day_of_week, -- 1 = Sunday, like the other states
            -- 0:00 is midnight only when Vermont's own Day/Night field is filled in; it is blank when the time is unknown
            case when not (hour(t) = 0 and minute(t) = 0 and illumination is null) then hour(t)::int end as hour,
            county, name as municipality, severity, weather as weather1, illumination, road_condition, collision_type,
            (severity = '{FATAL}')::int as fatal_count, (severity = '{HURT}')::int as nonfatal_injury_count,
            y as lat, x as lon, street_name(STREETADDRESS) as street,
            street_name(INTERSECTIONWITH) as cross_street,
            {is_("involving", "Pedestrian")} as pedestrian, {is_("involving", "Bicycle")} as bicycle, {is_("involving", "Heavy Truck")} as hvy_truck_related,
            {is_("impairment", "Alcohol", "Alcohol and Drugs")} as alcohol_related, {is_("impairment", "Drugs", "Alcohol and Drugs")} as drug_related,
            {is_("animal", "Deer")} as deer_related, {is_("animal", "Moose")} as moose_related, {is_("place", "yes")} as intersection,
            {is_("road_condition", "Wet")} as wet_road, {is_("road_condition", "Ice")} as icy_road, {is_("road_condition", "Snow", "Slush")} as snow_slush_road,
            case when y is null or x is null then 'missing'
                 when y between {BOX['lat_min']} and {BOX['lat_max']} and x between {BOX['lon_min']} and {BOX['lon_max']}
                 then 'ok' else 'outside_vt' end as location_status
        from words left join town on town.vt = CITYORTOWN""")
    out.parent.mkdir(parents=True, exist_ok=True)
    con.execute(f"copy (select * from crashes order by year, crn) to '{out.as_posix()}' (format parquet, compression zstd)")
    last, = con.execute("select max(t)::date from counted").fetchall()[0]
    out.with_suffix(".last_day.txt").write_text(last.isoformat(), encoding="utf-8")  # the newest year stops here (summaries_vt.py)
    count = lambda sql: con.execute(f"select count(*) from {sql}").fetchall()[0][0]  # noqa: E731
    return {"crashes": count("crashes"), "no_type": count("raw") - count("counted"), "repeated": count("counted") - count("once")}


if __name__ == "__main__":
    print(f"Wrote {PROCESSED}: {build()}")
