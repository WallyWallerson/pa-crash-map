"""Utah: data/processed/ut_crashes.parquet, one row per crash, from the raw files of pipeline/download_ut.py.

Run from the project folder:   python -m pipeline.build_ut

UDOT writes words, not codes. Every word must be in pipeline/ut_values.csv, or the build stops.
Utah counts people: fatal_count = NUMBER_FATALITIES (killed), serious_injury_count = NUMBER_FOUR_INJURIES, like Pennsylvania.
What each field means, and the proof for level "four": docs/ut/DATA_NOTES.md.
"""

import csv
import re
from pathlib import Path

import duckdb

from pipeline import places_de
from pipeline.hotspots_va import SHORT
from pipeline.places import CENSUS

RAW = Path("data/raw/ut")
PROCESSED = Path("data/processed/ut_crashes.parquet")
VALUES = Path(__file__).with_name("ut_values.csv")
# shortcut: a rectangle around Utah, so a point just over a border counts as "in Utah" (like the other states)
BOX = {"lat_min": 36.99, "lat_max": 42.01, "lon_min": -114.06, "lon_max": -109.03}
WORDS = {"severity": "CRASH_SEVERITY_DESC", "weather1": "WEATHER_CONDITION_DESC", "illumination": "LIGHT_CONDITION_DESC",
         "road_condition": "ROADWAY_SURF_CONDITION_DESC", "collision_type": "MANNER_COLLISION_DESC",
         "junction": "ROADWAY_JUNCT_FEATURE_DESC", "alignment": "HORIZONTAL_ALIGNMENT_DESC"}
# UDOT writes "Not Applicable / Single Vehicle". The site hides words that start with "Not Applicable", so only the second half is kept.
NOT_APPLICABLE = "Not Applicable / "
FATAL, SERIOUS = "Fatal", "Suspected Serious Injury"
# our name -> UDOT's ready-made yes/no field ("rollup"). Left out, because their yearly numbers jump and UDOT doesn't say why:
# HIT_AND_RUN, WORK_ZONE_RELATED_YNU, IMPROPER_RESTRAINT and COMMERCIAL_MOTOR_VEH_INVOLVED (docs/ut/DATA_NOTES.md)
YES_NO = {"pedestrian": "PEDESTRIAN_INVOLVED", "bicycle": "BICYCLIST_INVOLVED", "motorcycle": "MOTORCYCLE_INVOLVED", "impaired": "DUI",
          "distracted": "DISTRACTED_DRIVING", "drowsy": "DROWSY_DRIVING", "speeding_related": "SPEED_RELATED", "unbelted": "UNRESTRAINED",
          "wild_animal": "WILD_ANIMAL_RELATED", "young_driver": "TEENAGE_DRIVER_INVOLVED", "mature_driver": "OLDER_DRIVER_INVOLVED",
          "lane_departure": "ROADWAY_DEPARTURE", "overturned": "OVERTURN_ROLLOVER", "train": "TRAIN_INVOLVED",
          "transit": "TRANSIT_VEHICLE_INVOLVED"}
# What UDOT's own "Intersection Related" rule counts, without the path crossings
CROSSINGS = ("4-Leg Intersection", "T-Intersection", "Y-Intersection", "5-Leg or More Intersection", "Roundabout", "Ramp Intersection With Crossroad")

DIR = r"(?:N|S|E|W|NORTH|SOUTH|EAST|WEST)"
KIND = r"(?:ST|STREET|AVE|AVENUE|RD|ROAD|DR|DRIVE|LN|LANE|WAY|CIR|CT|HWY|HIGHWAY|PKWY|PARKWAY|BLVD|BOULEVARD|NB|SB|EB|WB)"
# "2342 S 5600 W", "4250 WASATCH BLVD", "1000 N MAIN ST": the first number is where on the street, like a house number. Not when
# nothing but a direction or a kind follows: "5600 W", "700 NORTH ST" and "900 E ST" ARE the street, on Utah's numbered grid.
HOUSE = re.compile(rf"^\d+[A-Z]?(?:-\d+)?(?: 1/2)?(?: ?{DIR}\b(?! TEMPLE)\.?)?+ +(?!{DIR}\b\.?(?: {KIND})?\.?$|{KIND}\.?$|[(@&/-]|AT\b)(?=\S)")
INTERSTATE = re.compile(r"\b(?:I|INTERSTATE)[ .-]*(15|70|80|84|215)(?!\d)")
# Numbers that may stay: a route, an exit or a mile marker, a numbered street ("5600 W", "W 5600", "4TH AVE")
ROUTE = r"(?:I|IS|INTERSTATE|SR|S\.R|U|UT|US|U\.S|HWY|HIGHWAY|ROUTE|RTE?|STATE (?:ROAD|ROUTE|RD|HWY|HIGHWAY|ST)|CR|COUNTY (?:ROAD|RD)|FR|FS|EXIT|MM|MP|MILE ?(?:MARKER|POST)?|OLD|LEGACY|ALT)"
KEEP = re.compile(rf"\b{ROUTE}[ .#-]*\d+[A-Z]?\b(?:[/&-]\d+\b)?|\b\d+ ?(?:ST|ND|RD|TH)\b|\b\d+ ?{DIR}\b|\b{DIR}\.? \d+\b(?! {DIR}\b)|^\d+$")


def street_name(text: str | None, route: str | None = None) -> str | None:
    """The street without house numbers: "2342 S 5600 W" -> "5600 W", "801 W RIVERDALE RD" -> "RIVERDALE RD". A crash card must not
    point at someone's house. "MAIN ST; US89" is one road with two names: the first stays."""
    if not text:
        return None
    text = re.sub(r"\s+", " ", text.upper().split(";")[0]).strip(" ,.")
    text = INTERSTATE.sub(r"I-\1", re.sub(r"^1-15\b", "I-15", text))  # "I15", "Interstate 15" and the typo "1-15" are one road
    text = HOUSE.sub("", text)
    if text.isdigit() and text != (route or "").lstrip("0"):  # only a number: the road's own number, or we can't tell what it is
        return None
    kept = [m.span() for m in KEEP.finditer(text)]
    text = re.sub(r"\d+", lambda m: m[0] if m[0] == route or any(a <= m.start() < b for a, b in kept) else "", text)
    text = re.sub(r"(?<=\d )(NORTH|SOUTH|EAST|WEST)\b", lambda m: m[0][0], text)  # "MAIN STREET" and "7200 SOUTH" are "MAIN ST" and "7200 S"
    text = re.sub(r"(?<=\w )(ROAD|STREET|AVENUE|BOULEVARD|HIGHWAY|PARKWAY|DRIVE|LANE|CIRCLE|COURT)\b", lambda m: SHORT[m[0]], text)
    text = re.sub(r"^(I-\d+) \(?([NSEW]B?|(NORTH|SOUTH|EAST|WEST)BOUND)\)?$", r"\1", text)  # both directions of a freeway are one road
    return re.sub(r"\s+", " ", text).strip(" ,.#-&/") or None


CROSS = re.compile(r", at (?:-?\d* ?Feet\s+\w* ?of )?(?:INTERSECTION OF: ?)?(.+?)(?=, at |$)", re.I)
IS_STREET = re.compile(rf"\b{KIND}\b|\b\d+ ?{DIR}\b|\b{DIR} \d+\b|\b{ROUTE}[ .-]*\d|\d(?:ST|ND|RD|TH)\b")  # not "CULVERT", "OVERPASS"


def cross_street(place: str | None) -> str | None:
    """The other street, for the names of hot spots: "MAIN ST, at 20 Feet N of 750 NORTH, at 1 tenths of a mile S of MP 16" -> "750 N"."""
    found = CROSS.search(place or "")
    name = street_name(found[1].split(" & ")[-1]) if found else None
    return name if name and IS_STREET.search(name) and "MILE" not in name else None


def values() -> dict[str, list[str]]:
    """{field: UDOT's words} from ut_values.csv."""
    found: dict[str, list[str]] = {}
    with VALUES.open(encoding="utf-8", newline="") as f:
        for row in csv.DictReader(f):
            found.setdefault(row["field"], []).append(row["ut_value"])
    return found


def build(raw: Path = RAW, out: Path = PROCESSED, census: Path | None = CENSUS) -> int:
    """Returns the number of crashes. census=None: no towns (the tests use that)."""
    if not list(raw.glob("crashes_*.csv.gz")):
        raise SystemExit(f"No Utah files in {raw}. Run: python -m pipeline.download_ut")
    con = places_de.shapes(census, "49") if census else duckdb.connect()
    for name, function, takes in (("street_name", street_name, 2), ("cross_street", cross_street, 1)):
        con.create_function(name, function, ["VARCHAR"] * takes, "VARCHAR", null_handling="special")
    con.execute(f"""create table raw as select *, timezone('America/Denver', timezone('UTC', make_timestamp_ms(CRASH_DATETIME::bigint))) as t,
            regexp_extract(filename, 'crashes_([0-9]+)', 1)::int as layer_year
        from read_csv('{(raw / "crashes_*.csv.gz").as_posix()}', all_varchar = true, header = true, filename = true)""")

    words = values()
    for field, column in WORDS.items():
        found = {v for (v,) in con.execute(f"select distinct {column} from raw where {column} is not null").fetchall()}
        if new := found - set(words[field]):
            raise SystemExit(f"New words in Utah's {column}: {sorted(new)}. Check what they mean, then add them to {VALUES}.")
    for column in YES_NO.values():
        if odd := con.execute(f"select distinct {column} from raw where {column} is null or {column} not in ('Y', 'N')").fetchall():
            raise SystemExit(f"Utah's {column} should only say Y or N, but it also has {odd}.")
    if dupes := con.execute("select CRASH_ID from raw group by 1 having count(*) > 1 limit 5").fetchall():
        raise SystemExit(f"The same Utah crash number is in the data more than once, e.g. {dupes}. Download all years again.")
    if wrong := con.execute("""select count(*) from raw where t is null or year(t) <> layer_year or CRASH_SEVERITY_DESC is null
                               or (NUMBER_FATALITIES::int > 0) <> (CRASH_SEVERITY_DESC = ?)""", [FATAL]).fetchall()[0][0]:
        raise SystemExit(f"{wrong} Utah crashes have a date outside their year, or a number of deaths that contradicts the severity.")

    # Which town and county each point is in. The data names the county but no town.
    con.execute("create table town_of (lon text, lat text, town text, county text)")
    if census:
        con.execute("""insert into town_of select p.lon, p.lat, min(t.name), min(c.name) from (select distinct lon, lat from raw where lon is not null) p
                       left join towns t on ST_Contains(t.geom, ST_Point(p.lon::double, p.lat::double))
                       left join counties c on ST_Contains(c.geom, ST_Point(p.lon::double, p.lat::double)) group by all""")
    yes_no = ", ".join(f"({column} = 'Y')::int as {name}" for name, column in YES_NO.items())
    is_ = lambda what: f"coalesce(({what})::int, 0)"  # noqa: E731
    con.execute(f"""create table crashes as
        with located as (select r.*, r.lon::double as x, r.lat::double as y, town, -- 6 crashes name no county: the point tells
                coalesce(array_to_string(list_transform(string_split(lower(COUNTY_NAME), ' '), lambda w: upper(w[1]) || w[2:]), ' '), p.county) as county
            from raw r left join town_of p on p.lon = r.lon and p.lat = r.lat)
        select 'UT' as state, CRASH_ID::double::bigint::text as crn, layer_year as year, month(t)::int as month,
            (dayofweek(t) + 1)::int as day_of_week, -- 1 = Sunday, like the other states
            -- exactly 00:00 is midnight or "no time": in 2018 it was 42% of all crashes in that hour, in other hours about 7%
            case when hour(t) > 0 or minute(t) > 0 or second(t) > 0 then hour(t)::int end as hour,
            county, case when county is not null and x is not null then coalesce(town, '{places_de.OUTSIDE} (' || county || ')') end as municipality,
            {", ".join(f"{column} as {name}" for name, column in WORDS.items() if name not in ("junction", "alignment", "collision_type"))},
            replace({WORDS["collision_type"]}, '{NOT_APPLICABLE}', '') as collision_type,
            NUMBER_FATALITIES::int as fatal_count, NUMBER_FOUR_INJURIES::int as serious_injury_count,
            NUMBER_VEHICLES_INVOLVED::double::int as vehicle_count, y as lat, x as lon,
            street_name(MAIN_ROAD_NAME, ROUTE) as street, cross_street(LOCATION_DESC) as cross_street, {yes_no},
            {is_(f"ROADWAY_JUNCT_FEATURE_DESC in {CROSSINGS}")} as intersection,
            -- newest crashes often have no route number yet, so the road's name counts too
            {is_("ROUTE in ('15', '70', '80', '84', '215') or regexp_matches(upper(MAIN_ROAD_NAME), '^ *(I|INTERSTATE)[ .-]*(15|70|80|84|215)([^0-9]|$)')")} as interstate,
            ROUTE as route,
            {is_("HORIZONTAL_ALIGNMENT_DESC = 'Curve'")} as curved_road, {is_("ROADWAY_SURF_CONDITION_DESC = 'Wet'")} as wet_road,
            {is_("ROADWAY_SURF_CONDITION_DESC = 'Ice'")} as icy_road, {is_("ROADWAY_SURF_CONDITION_DESC in ('Snow', 'Slush')")} as snow_slush_road,
            case when x is null then 'missing' when y between {BOX['lat_min']} and {BOX['lat_max']} and x between {BOX['lon_min']} and {BOX['lon_max']}
                 then 'ok' else 'outside_ut' end as location_status, t::date as day
        from located""")
    if census:  # a point more than about 1 mile outside the crash's own county must be wrong (Maryland's rule): not on the map
        con.execute("""update crashes set location_status = 'wrong_county' from counties c where location_status = 'ok' and c.name = county
                       and ST_Distance(ST_Point(lon, lat), c.geom) > 0.0145""")  # degrees of latitude: 1 mile
    con.execute("update crashes set municipality = null where location_status <> 'ok'")
    out.parent.mkdir(parents=True, exist_ok=True)
    con.execute(f"copy (select * exclude (day) from crashes order by year, crn) to '{out.as_posix()}' (format parquet, compression zstd)")
    last, = con.execute("select max(day) from crashes where hour is not null").fetchall()[0]
    out.with_suffix(".last_day.txt").write_text(last.isoformat(), encoding="utf-8")  # the newest year stops here (summaries_ut.py)
    return con.execute("select count(*) from crashes").fetchall()[0][0]


if __name__ == "__main__":
    print(f"Wrote {PROCESSED} ({build():,} crashes)")
