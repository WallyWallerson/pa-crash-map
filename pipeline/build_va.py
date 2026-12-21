"""Virginia: data/processed/va_crashes.parquet, one row per crash, from the raw files of pipeline/download_va.py.

Run from the project folder:   python -m pipeline.build_va

VDOT writes 2009-2016 in words ("1. Rear End") and 2017 on in codes ("1"). Both start with the same code, so both go through one
list, pipeline/va_values.csv: VDOT's words and the ones we show. The build stops on a code that isn't in it.
Virginia counts people: fatal_count = K_PEOPLE (killed), serious_injury_count = A_PEOPLE, like Pennsylvania.
What each field means, in VDOT's own words: docs/va/DATA_NOTES.md.
"""

import csv
import re
from pathlib import Path

import duckdb

from pipeline import places_va
from pipeline.places import CENSUS

RAW = Path("data/raw/va")
PROCESSED = Path("data/processed/va_crashes.parquet")
VALUES = Path(__file__).with_name("va_values.csv")
# shortcut: a rectangle around Virginia, so a point just over a border counts as "in Virginia" (like the other states)
BOX = {"lat_min": 36.53, "lat_max": 39.47, "lon_min": -83.68, "lon_max": -75.16}
CODED = {"severity": "CRASH_SEVERITY", "collision_type": "COLLISION_TYPE", "weather1": "WEATHER_CONDITION", "illumination": "LIGHT_CONDITION",
         "road_condition": "ROADWAY_SURFACE_COND", "alignment": "ROADWAY_ALIGNMENT", "place": "coalesce(PHYSICAL_JURIS, JURIS_CODE)"}
FATAL = "Fatal Injury"
# our name -> (VDOT's column, codes for yes, codes for no). Anything else: not recorded (empty), or a stop if it's new.
FLAGS = {name: (column, ["1"], ["0"]) for name, column in {
    "pedestrian": "PED_NONPED", "bicycle": "BIKE_NONBIKE", "motorcycle": "MOTOR_NONMOTOR", "hvy_truck_related": "LGTRUCK_NONLGTRUCK",
    "young_driver": "YOUNG_NOTYOUNG", "mature_driver": "SENIOR_NOTSENIOR", "speeding_related": "SPEED_NOTSPEED",
    "alcohol_related": "ALCOHOL_NOTALCOHOL", "drug_related": "DRUG_NODRUG", "distracted": "DISTRACTED_NOTDISTRACTED",
    "drowsy": "DROWSY_NOTDROWSY", "unbelted": "BELTED_UNBELTED", "hit_run": "HITRUN_NOT_HITRUN", "urban": "AREA_TYPE"}.items()}
FLAGS |= {"work_zone": ("WORK_ZONE_RELATED", ["1"], ["2"]), "school_zone": ("SCHOOL_ZONE", ["1", "2"], ["3"]),
          "interstate": ("SYSTEM", ["1"], ["2", "3", "4", "5"]), "intersection": ("INTERSECTION_ANALYSIS", ["1", "2"], ["0"])}
UNKNOWN = ["0", "99", "-"]  # "Not Provided", "Not Applicable", and the "-" in VDOT's own yes/no list
# The older years' words for the same codes, where the words don't start with the code
WORDS = {"Yes": "1", "No": "0", "Unbelted": "1", "Belted": "0", "Urban": "1", "Rural": "0", "Not Provided": "0", "Not Applicable": "99",
         "VDOT Interstate": "1", "VDOT Primary": "2", "VDOT Secondary": "3", "NonVDOT primary": "4", "NonVDOT secondary": "5",
         "Not Intersection": "0", "VDOT Intersection": "1", "Urban Intersection": "2", "PDO. Property Damage Only": "O"}


def code(column: str) -> str:
    """SQL for a field's code: "1. Rear End", "1" -> "1"; "000. Arlington County" -> "0"; "K. Fatal Crash" -> "K"."""
    # 2016 has words that start with a space (" VDOT Interstate"), so everything is trimmed
    words = " ".join(f"when '{w}' then '{c}'" for w, c in WORDS.items())
    return f"case trim({column}) {words} else regexp_extract(trim({column}), '^0*([0-9]+|[A-Z-])', 1) end"


# A number stays when it is written as a route, an exit or a mile marker: "RT 620", "I-95", "EXIT 114", "460 WEST", "187 MM"
ROUTE_BEFORE = re.compile(r"(\b(RO?U?TE?|RUTE|ROTUE|R\.?T|S\.?R|T\.?R|F\.?R|P\.?R|S\.?C|S/R|S R|U\.?S|US HWA?Y|VA|I|INTER\w*|HI?GH?WA?Y|HYW|STATE( ROAD)?|SECONDARY|"
                          r"EXIT|MM|MILE( ?MARKER| ?POST)?|[NSEW]/?B|(NORTH|SOUTH|EAST|WEST) ?BOUND)[ .,#(/-]*)$")
ROUTE_AFTER = re.compile(r"[ /]*((NORTH|SOUTH|EAST|WEST)( ?BOUND)?|[NSEW]/?B|[NSEW]|BYP\w*|BUS\w*|EX[NSEW]?|EXT\w*|ALT|RAMP|MM|MILES?)?[ .]*($|(RAMP|ON|OFF|TO|AT|BYP\w*|BUS\w*)\b)")


def street_name(text: str | None, route: str | None) -> str | None:
    """The street without house and block numbers: "321 OLD STAGE RD", "2400 BLOCK OF PACIFIC AVE", "FORRESTER LN 1572" lose them.
    A crash card must not point at someone's house (Massachusetts leaves them out too, build_ma.py). Police type this field by
    hand, so the crash's own route in VDOT's list ("R-VA   US00460EB") tells whether a number is a road's."""
    if not text:
        return None
    text = re.sub(r"\s+", " ", text.upper()).strip()
    own = re.search(r"(?:IS|US|SR|SC|FR)(\d{5})", route or "")
    # not 38TH, 4TH; a one- or two-digit number is only a house number at the start ("12 OAK ST")
    parts, at = [], 0
    for m in re.finditer(r"\d+(-\d+)?\+?(?!\d|(ST|ND|RD|TH)\b)", text):
        n, before, after = m[0].split("-")[0].rstrip("+"), text[:m.start()], text[m.end():]
        short = len(n) < 3 and (before.strip(" B/") != "" or re.match(r" ?(TH|ST|ND|RD|MILES?)\b", after))
        if short or (own and int(n) == int(own[1])) or ROUTE_BEFORE.search(before) or (ROUTE_AFTER.match(after) and before.strip(" /@-") == ""):
            continue
        parts.append(text[at:m.start()])
        at = m.end()
    if parts:
        text = "".join([*parts, text[at:]])
        text = re.sub(r"[ -]*\b(BLO?CKS?|BLL?K|BLD)\b\.?( OF\b)?", " ", text)
        text = re.sub(r"\( *\)|^ *B */", " ", text)
        text = re.sub(r"\s+", " ", text).strip(" /,&@+#-")
    return text or None


def values() -> list[tuple[str, str, str | None]]:
    """(field, code, our word). An empty word means VDOT's "Not Provided" or "Not Applicable"."""
    with VALUES.open(encoding="utf-8", newline="") as f:
        return [(r["field"], r["code"], r["our_word"] or None) for r in csv.DictReader(f)]


def build(raw: Path = RAW, out: Path = PROCESSED, census: Path | None = CENSUS) -> int:
    """Returns the number of crashes. census=None leaves a town's county empty (the tests use that)."""
    if not list(raw.glob("crashes_*.csv.gz")):
        raise SystemExit(f"No Virginia files in {raw}. Run: python -m pipeline.download_va")
    con = duckdb.connect()
    con.create_function("street_name", street_name, ["VARCHAR", "VARCHAR"], "VARCHAR", null_handling="special")
    con.execute("create table word (field text, code text, word text)")
    con.executemany("insert into word values (?, ?, ?)", values())
    codes = ", ".join(f"{code(column)} as {name}_code" for name, column in {**CODED, **{n: c for n, (c, _, _) in FLAGS.items()}}.items())
    con.execute(f"""create table raw as select *, {codes}
        from read_csv('{(raw / "crashes_*.csv.gz").as_posix()}', all_varchar = true, header = true)""")

    for name in CODED:
        if new := con.execute(f"select distinct {name}_code from raw where {name}_code not in (select code from word where field = '{name}')").fetchall():
            raise SystemExit(f"New codes in Virginia's {name}: {new}. Check what they mean, then add them to {VALUES}.")
    for name, (column, yes, no) in FLAGS.items():
        if new := con.execute(f"select distinct {name}_code from raw where {name}_code not in {tuple(yes + no + UNKNOWN)}").fetchall():
            raise SystemExit(f"New codes in Virginia's {column}: {new}. Check what they mean, then add them to build_va.py.")
    if dupes := con.execute("select DOCUMENT_NBR from raw group by 1 having count(*) > 1 limit 5").fetchall():
        raise SystemExit(f"The same Virginia crash number is in the data more than once, e.g. {dupes}. Download all years again.")

    flags = ", ".join(f"case when {n}_code in ({', '.join(map(repr, yes))}) then 1 when {n}_code in ({', '.join(map(repr, no))}) then 0 end as {n}"
                      for n, (_, yes, no) in FLAGS.items())
    looked_up = " ".join(f"left join word {n}_w on {n}_w.field = '{n}' and {n}_w.code = {n}_code" for n in CODED)
    # The date is midnight in Virginia, so 4 or 5 AM in the server's time (UTC): the same day either way.
    # Time 0 means midnight OR unknown: 47% of those crashes were in daylight, against 1% of the ones at 0:01-0:59
    # (docs/va/DATA_NOTES.md). So it counts as unknown.
    con.execute(f"""create table crashes as select 'VA' as state, DOCUMENT_NBR as crn, CRASH_YEAR::int as year,
            month(day)::int as month, (dayofweek(day) + 1)::int as day_of_week, -- 1 = Sunday, like the other states
            case when CRASH_MILITARY_TM::int > 0 then CRASH_MILITARY_TM::int // 100 end as hour,
            case when place_w.word similar to '.* (County|City)' then place_w.word end as county,
            case when place_w.word like '% (town)' then left(place_w.word, -7) end as municipality,
            severity_w.word as severity, weather1_w.word as weather1, illumination_w.word as illumination,
            road_condition_w.word as road_condition, collision_type_w.word as collision_type,
            K_PEOPLE::int as fatal_count, A_PEOPLE::int as serious_injury_count, VEH_COUNT::int as vehicle_count,
            try_cast(lat as double) as lat, try_cast(lon as double) as lon, street_name(ROUTE_OR_STREET_NM, RTE_NM) as street, RTE_NM as route,
            {flags},
            (collision_type_w.word = 'Deer')::int as deer_related, (alignment_w.word like '%Curve%')::int as curved_road,
            (road_condition_w.word = 'Wet')::int as wet_road, (road_condition_w.word = 'Icy')::int as icy_road,
            (road_condition_w.word in ('Snowy', 'Slush'))::int as snow_slush_road,
            -- VDOT's number for the nearest intersection, kept only when the crash is an "intersection crash" within its 250 feet
            case when intersection_code <> '0' and OFFSET_FT <= 250 then NODE::double::bigint end as node, OFFSET_FT as node_feet,
            case when lat is null or lon is null then 'missing'
                 when lat::double between {BOX['lat_min']} and {BOX['lat_max']} and lon::double between {BOX['lon_min']} and {BOX['lon_max']}
                 then 'ok' else 'outside_va' end as location_status, day
        from (select *, make_timestamp(CRASH_DT::bigint * 1000)::date as day, "OFFSET"::double as OFFSET_FT from raw) {looked_up}""")
    if wrong := con.execute("select count(*) from crashes where year(day) <> year or hour > 23").fetchall()[0][0]:
        raise SystemExit(f"{wrong} Virginia crashes have a date outside their year or an impossible hour.")
    if census:
        add_counties(con, census)
    out.parent.mkdir(parents=True, exist_ok=True)
    con.execute(f"copy (select * exclude (day) from crashes order by year, crn) to '{out.as_posix()}' (format parquet, compression zstd)")
    last, = con.execute("select max(day) from crashes").fetchall()[0]
    out.with_suffix(".last_day.txt").write_text(last.isoformat(), encoding="utf-8")  # the newest year stops here (summaries_va.py)
    return con.execute("select count(*) from crashes").fetchall()[0][0]


def add_counties(con, census: Path) -> None:
    """Fills in the county of every crash in a town, or in a place VDOT lists that isn't a county, city or town."""
    shapes = places_va.open_shapes(census)
    _, people, inside = places_va.population(census)
    name_of = {places_va.county_key(w): w for f, _, w in values() if f == "place" and w and w.endswith((" County", " City"))}
    towns = [t for (t,) in con.execute("select distinct municipality from crashes where municipality is not null").fetchall()]
    # Not towns any more (Columbia, St. Charles): their crashes count for the county only
    gone = [t for t in towns if places_va.town_key(t) not in people]
    if odd := set(gone) - {"Columbia", "St. Charles"}:
        raise SystemExit(f"Virginia towns with no Census match: {sorted(odd)}")
    con.execute("update crashes set municipality = null where municipality in (select unnest(?))", [gone])
    con.execute("create table main (town text, county text, split bool)")
    con.executemany("insert into main values (?, ?, ?)", [(t, name_of[k[0]], len(k) > 1) for t in towns if t not in gone
                                                          for k in [inside[places_va.town_key(t)]]])
    unsure = con.execute("""select crn, lon, lat from crashes left join main on town = municipality
                            where crashes.county is null and coalesce(split, true) and location_status = 'ok'""").df()
    shapes.register("unsure", unsure)
    found = shapes.sql("select crn, any_value(key) as key from unsure join county_shapes on ST_Contains(geom, ST_Point(lon, lat)) group by crn").fetchall()
    con.execute("create table by_point (crn text, county text)")
    con.executemany("insert into by_point values (?, ?)", [(crn, name_of[k]) for crn, k in found])
    con.execute("update crashes set county = b.county from by_point b where crashes.crn = b.crn and crashes.county is null")
    con.execute("update crashes set county = m.county from main m where m.town = municipality and crashes.county is null")


if __name__ == "__main__":
    print(f"Wrote {PROCESSED} ({build():,} crashes)")
