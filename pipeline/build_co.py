"""Colorado: data/processed/co_crashes.parquet, one row per crash, from the Excel files of pipeline/download_co.py.

Run from the project folder:   python -m pipeline.build_co

CDOT publishes one file per year. 2007-2020 and 2021-2026 have other columns and other words: CDOT's newer files follow
a newer crash report form. Both go through one list, pipeline/co_values.csv: every word CDOT uses and ours. A new word stops the build.
Colorado counts people: fatal_count = people killed, serious_injury_count = people with a suspected serious injury, like Pennsylvania.
What each field means and what was left out: docs/co/DATA_NOTES.md.
"""

import csv
import re
from pathlib import Path

import duckdb

from pipeline import places_co
from pipeline.places import CENSUS

RAW = Path("data/raw/co")
PROCESSED = Path("data/processed/co_crashes.parquet")
VALUES = Path(__file__).with_name("co_values.csv")
NEW_FORM = 2021  # the first year in CDOT's newer layout
# shortcut: a rectangle around Colorado, so a point just over a border counts as "in Colorado" (like the other states)
BOX = {"lat_min": 36.99, "lat_max": 41.01, "lon_min": -109.07, "lon_max": -102.04}
FATAL = "Fatal Injury (K)"

# our name -> CDOT's column before 2021, and from 2021 on. Ages, sexes, license plates, violations and each driver's own
# impairment are never copied: only a yes or no for the whole crash.
COLUMNS = {
    "date": ("DATE", "Crash Date"), "time": ("TIME", "Crash Time"), "agency": ("AGENCYNAME", "Agency Id"),
    "city": ("CITY", "City"), "county": ("COUNTY", "County"), "lat": ("LATITUDE", "Latitude"), "lon": ("LONGITUDE", "Longitude"),
    "road1": ("LOC_01", "Location 1"), "link": ("LINK", "Link"), "road2": ("LOC_02", "Location 2"), "vehicles": ("VEHICLES", "Total Vehicles"),
    "killed": ("INJURY 04", "Injury 04"), "serious": ("INJURY 03", "Injury 03"), "minor": ("INJURY 02", "Injury 02"), "possible": ("INJURY 01", "Injury 01"),
    "system": ("SYSTEM", "System Code"), "place": ("ROAD_DESC", "Road Description"), "collision_type": ("ACCTYPE", "Crash Type"),
    "weather1": ("WEATHER", "Weather Condition"), "illumination": ("LIGHTING", "Lighting Conditions"), "road_condition": ("CONDITION", "Road Condition"),
    "animal": ("WAN_TYPE", "Wild Animal"),
}
# Fields with several columns. Only the first two vehicles: the newer files have no third.
LISTS = {
    "event": (["EVENT_1", "EVENT_2", "EVENT_3", "MHE", "ACCTYPE"], ["First HE", "Second HE", "Third HE", "Fourth HE", "MHE", "Crash Type"]),
    "vehicle": (["VEHICLE_1", "VEHICLE_2"], ["TU-1 Type", "TU-2 Type"]),
    "alcohol": (["DRIVER_1", "DRIVER_2"], ["TU-1 Alcohol Suspected", "TU-2 Alcohol Suspected", "TU-1 NM Alcohol Suspected", "TU-2 NM Alcohol Suspected"]),
    "factor": (["FACTOR_1", "FACTOR_2"], ["TU-1 Human Contributing Factor", "TU-2 Human Contributing Factor"]),
}
WORDS = ("collision_type", "weather1", "illumination", "road_condition")  # shown on the site; the other fields only make yes/no filters
FLAGS = {"system": ["interstate"], "place": ["intersection"], "animal": ["deer_related", "elk_related", "moose_related"],
         "event": ["pedestrian", "bicycle", "overturned", "animal_related"], "vehicle": ["motorcycle", "hvy_truck_related"],
         "alcohol": ["alcohol_related"], "factor": ["drowsy"]}

# These police agencies wrote a 12-hour clock without AM or PM in these months: almost no crash after 12:59, and most of their
# "1 to 4 AM" crashes in daylight (docs/co/DATA_NOTES.md). We can't know which half of the day it was, so the hour is unknown.
CLOCK_12 = {
    "CSPD": ("2021-05", "2024-03"), "GJPD": ("2021-05", "2024-03"), "BFPD": ("2021-06", "2024-03"), "FNTN PD": ("2021-05", "2024-02"),
    "DSO": ("2021-04", "2024-07"), "FRSPD": ("2022-02", "2024-05"),
}

# The number after one of these words is a road's or a mile marker's, not a house's
ROUTE_BEFORE = re.compile(r"(\b(I|IH|US|SH|HWY|HIGHWAY|CR|CO|ROUTE|RTE?|SR|FR|FS|FSR|NFSR?|FOREST SERVICE|EXIT|MM|MP|STATE)[ .#-]*|"
                          r"(^|\b(COUNTY|CO|CTY|FOREST|FS|SERVICE|FR|NF) )(RD|ROAD)[ .#-]*|\b[EC]-|[0-9]/)$")
# "29 RD" and "24 1/2 RD" are the names of roads around Grand Junction, "2100 RD" near Delta
NUMBER_ROAD = re.compile(r"^(\.[0-9]+)? (RD|ROAD)\b")
SHORT = {"ROAD": "RD", "STREET": "ST", "AVENUE": "AVE", "AV": "AVE", "BOULEVARD": "BLVD", "BLV": "BLVD", "PARKWAY": "PKWY", "PKY": "PKWY", "DRIVE": "DR",
         "LANE": "LN", "CIRCLE": "CIR", "COURT": "CT", "PLACE": "PL", "TRAIL": "TRL"}
SIDES = {"NORTH": "N", "SOUTH": "S", "EAST": "E", "WEST": "W", "N": "N", "S": "S", "E": "E", "W": "W"}
NO_ROAD = re.compile(r"\bM[MP] ?[0-9]|\b(MM|MP|MILE ?(MARKER|POST)?|UNKNOWN|UNK|DRIVEWAY|DRWY|PARKING|LOT|ADDRESS|HOUSE|RESIDENCE|APTS?|APARTMENTS?|BLDG|GPS)\b|(?<![0-9])/|@")


def road_name(text: str | None) -> str | None:
    """A road without house and block numbers: "10TH AVE 2900 BLK W" -> "W 10TH AVE", "BIG ELK DR 786" -> "BIG ELK DR". A crash card must not
    point at someone's house. The direction goes first, because the two periods write it on different ends ("HOVER ST S", "S HOVER ST").
    None: not a road's name ("MM 142", "UNKNOWN LOCATION")."""
    text = re.sub(r"\([^)]*\)?|\b[0-9]{3,}(/[0-9]{3,})+|(?<![A-Z0-9])/ ?[0-9]{3,}", " ", (text or "").upper()).replace(",", " ")
    text = re.sub(r"\b[0-9]+[ -]*(BLO?C?KS?|BLK)\b( OF\b)?|\b(BLO?C?KS?|BLK)( OF)?\b[ -]*[0-9]*", " ", text)
    text = re.sub(r"^(?:HIGHWAY|HWAY)(?= ?[0-9])", "HWY", re.sub(r"\s+", " ", text).strip(" .-#"))
    if not text or NO_ROAD.search(text):
        return None
    parts, at = [], 0
    for m in re.finditer(r"(?<![0-9/.])[0-9]+(?: ?[1-3]?/[1-9][0-9]?)?(?![0-9]|(ST|ND|RD|TH)\b)(-[0-9]+)?", text):
        before, after = text[:m.start()], text[m.end():]
        if ROUTE_BEFORE.search(before) or NUMBER_ROAD.match(after) or (not before.strip() and len(m[0]) < 4 and re.match(r" ?(TH|ST|ND|RD)( (ST|AVE|PL|CT|DR|LN|WAY)\b|$)", after)):
            continue
        parts.append(text[at:m.start()])
        at = m.end()
    words = "".join([*parts, text[at:]]).strip(" .-#&").split()
    # but "AVENUE E" and "CR W" are whole names
    if len(words) > 1 and words[-1] in SIDES and words[0] not in [*SIDES, "HWY", "CR", "COUNTY", "ROAD", "RD", "AVENUE", "AVE", "STREET", "ST"]:
        words = [words[-1], *words[:-1]]
    if len(words) > 2:  # not "CIRCLE DR" or "NORTH AVE": only the ends are abbreviated
        words[0] = SIDES.get(words[0], words[0])
    if len(words) > 1:
        words[-1] = SHORT.get(words[-1], words[-1])
    name = " ".join(words)
    return name if re.search(r"[A-Z]{2}|[A-Z]-?[0-9]|[0-9] RD", name) else None


def values() -> list[tuple[str, str, str]]:
    """(field, CDOT's word in capitals, our word or filter). An empty one: a known word that no filter needs."""
    with VALUES.open(encoding="utf-8", newline="") as f:
        return [tuple(r.values()) for r in csv.DictReader(f)]


def read_year(con, file: Path) -> None:
    """Adds one of CDOT's files to the table `raw`, with our column names and nothing about people."""
    year = int(file.stem)
    new = year >= NEW_FORM
    source = f"read_xlsx('{file.as_posix()}', header = true, all_varchar = true, stop_at_empty = false)"
    clean = lambda c: f"""nullif(upper(trim(replace("{c}", '–', '-'))), '')"""  # noqa: E731
    parts = [f'{clean(both[new])} as "{name}"' for name, both in COLUMNS.items()]
    parts += [f"[{', '.join(map(clean, both[new]))}] as {name}" for name, both in LISTS.items()]
    if new:
        if twice := con.sql(f"select CUID from {source} group by 1 having count(*) > 1 limit 5").fetchall():
            raise SystemExit(f"The same Colorado crash number is in {file.name} more than once, e.g. {twice}. Download that year again.")
    # The older files have no crash number. A row that is the same as another in all of CDOT's columns is the same crash.
    con.sql(f"insert into raw by name select {year} as year, {', '.join(parts)} from (select {'*' if new else 'distinct *'} from {source})")


def build(raw: Path = RAW, out: Path = PROCESSED, census: Path | None = CENSUS) -> int:
    """Returns the number of crashes. census=None keeps CDOT's own town names (the tests use that)."""
    files = sorted(raw.glob("20[0-9][0-9].xlsx"))
    if not files:
        raise SystemExit(f"No Colorado files in {raw}. Run: python -m pipeline.download_co")
    con = duckdb.connect()
    con.install_extension("excel")
    con.load_extension("excel")
    con.sql(f"""create table raw (year int, {', '.join(f'"{c}" text' for c in COLUMNS)}, {', '.join(f'{c} text[]' for c in LISTS)})""")
    for file in files:
        read_year(con, file)
    make_crashes(con)
    if census:
        name_towns(con, census)
    else:
        con.sql("alter table crashes rename city to municipality")
    out.parent.mkdir(parents=True, exist_ok=True)
    con.execute(f"copy (select * exclude (day) from crashes order by year, crn) to '{out.as_posix()}' (format parquet, compression zstd)")
    last, = con.execute("select max(day) from crashes").fetchall()[0]
    out.with_suffix(".last_day.txt").write_text(last.isoformat(), encoding="utf-8")  # the newest year stops here (summaries_co.py)
    return con.execute("select count(*) from crashes").fetchall()[0][0]


def make_crashes(con) -> None:
    con.create_function("road_name", road_name, ["VARCHAR"], "VARCHAR", null_handling="special")
    con.execute("create table word (field text, theirs text, word text)")
    con.executemany("insert into word values (?, ?, ?)", values())
    for name in [*WORDS, *FLAGS]:
        each = f'unnest("{name}")' if name in LISTS else f'"{name}"'
        if new := con.execute(f"""select distinct w from (select {each} as w from raw) where w is not null and not (w = 'NONE' and '{name}' <> 'weather1')
                                  and w not in (select theirs from word where field = '{name}')""").fetchall():
            raise SystemExit(f"New words in Colorado's {name}: {new}. Check what they mean, then add them to {VALUES}.")

    def flag(field: str, word: str) -> str:
        known = "[" + ", ".join("'" + t.replace("'", "''") + "'" for f, t, w in values() if f == field and w == word) + "]"
        return f"""coalesce({f'list_has_any("{field}", {known})' if field in LISTS else f'list_contains({known}, "{field}")'}, false)::int as {word}"""

    flags = ", ".join(flag(f, w) for f, words in FLAGS.items() for w in words)
    joins = " ".join(f'left join word {n}_w on {n}_w.field = \'{n}\' and {n}_w.theirs = r."{n}"' for n in WORDS)
    clock12 = " or ".join(f"agency = '{a}' and strftime(day, '%Y-%m') between '{first}' and '{last}'" for a, (first, last) in CLOCK_12.items())
    con.execute(f"""create table crashes as
        with timed as (select *, '1899-12-30'::date + "date"::int as day, -- Excel counts days from there
                try_cast(regexp_extract(time, '^([01][0-9]|2[0-3]):?[0-5][0-9]', 1) as int) as clock from raw), -- Colorado's own time, not UTC
             r as (select *, row_number() over (partition by year order by day, time, county, city, road1, link, road2, agency, lat, lon, hash(event), hash(vehicle)) as n,
                -- until 2020, 0:00 meant "unknown": half of those crashes were in daylight. From 2021 on it is mostly midnight.
                case when (year < {NEW_FORM} and time = '0000') or {clock12} then null else clock end as hour from timed)
        select 'CO' as state, (year * 1000000 + n)::text as crn, -- our own number: CDOT's older files have none
            year, month(day)::int as month, (dayofweek(day) + 1)::int as day_of_week, -- 1 = Sunday, like the other states
            hour, county, city,
            case when killed::int > 0 then '{FATAL}' when serious::int > 0 then 'Suspected Serious Injury (A)' when minor::int > 0 then 'Suspected Minor Injury (B)'
                 when possible::int > 0 then 'Possible Injury (C)' else 'No Apparent Injury (O)' end as severity,
            weather1_w.word as weather1, illumination_w.word as illumination, road_condition_w.word as road_condition, collision_type_w.word as collision_type,
            killed::int as fatal_count, serious::int as serious_injury_count, nullif(vehicles::int, 0) as vehicle_count,
            nullif(try_cast(lat as double), 0) as lat, nullif(try_cast(lon as double), 0) as lon,
            road_name(road1) as road, case when road_name(road2) <> road_name(road1) then road_name(road2) end as cross_road,
            case when link = 'AT' and cross_road is not null and road is not null then road || ' & ' || cross_road else road end as street,
            {flags}, (city is not null)::int as urban,
            coalesce(road_condition_w.word = 'Wet', false)::int as wet_road, coalesce(road_condition_w.word = 'Icy', false)::int as icy_road,
            coalesce(road_condition_w.word in ('Snowy', 'Slushy'), false)::int as snow_slush_road, day
        from r {joins}""")
    con.execute(f"""alter table crashes add column location_status text;
        update crashes set location_status = case when lat is null or lon is null then 'missing'
            when lat between {BOX['lat_min']} and {BOX['lat_max']} and lon between {BOX['lon_min']} and {BOX['lon_max']} then 'ok' else 'outside_co' end""")
    if wrong := con.execute("select count(*) from crashes where year(day) <> year or fatal_count is null or (severity = ?) <> (fatal_count > 0)", [FATAL]).fetchall()[0][0]:
        raise SystemExit(f"{wrong} Colorado crashes have a date outside their year or no number of deaths.")


def name_towns(con, census: Path) -> None:
    """CDOT's city and county in capitals -> the Census' names. A crash outside every city and town gets its county's "Outside a town"."""
    names = con.execute("select distinct county, city from crashes").fetchall()
    con.execute("create table named (county text, city text, ours text, town text)")
    con.executemany("insert into named values (?, ?, ?, ?)", [[*n, *places_co.names(*n, census)] for n in names])
    con.execute("alter table crashes add column municipality text")
    con.execute("update crashes c set municipality = n.town, county = n.ours from named n where n.county is not distinct from c.county and n.city is not distinct from c.city")
    con.execute("update crashes set urban = 0 where municipality like ? || '%'", [places_co.OUTSIDE])
    con.execute("alter table crashes drop column city")


if __name__ == "__main__":
    print(f"Wrote {PROCESSED} ({build():,} crashes)")
