// The two states the site can show (Stage MA-4). Everything that differs between Pennsylvania and
// Massachusetts lives here, so the rest of the code asks "what does this state have?" instead of
// knowing about either state.
//
// The site opens on both.html (both.ts): every state at once, map only, each state's numbers kept apart.
// index.html loads only ONE state: the address says which (?state=ma), and switching states loads the page again.
// So the states' data can never mix there. A link with settings but no state is an old Pennsylvania link.
import type { Measure } from "./state";

/** One severity filter button: its words and the values in that state's crash files. The values are in the
 *  `severity` column unless `column` names another one (Massachusetts' serious injury: the worst injury). */
export type SeverityRule = { label: string; values: (number | string)[]; column?: string };
export type SeverityGroup = "killed" | "serious" | "injury" | "none" | "unknown";

export type UsState = {
  key: "pa" | "ma";
  name: string;
  agency: string; // who publishes the data
  agencyLong: string;
  dataDir: string; // where the pipeline put this state's files (web/public/...)
  tilesDir: string;
  bounds: [[number, number], [number, number]]; // [[west, south], [east, north]]
  /** What hexagons can count, in button order. The third one is each state's injury number. */
  measures: Measure[];
  injurySql: string; // the crash-file column the injury measure adds up
  severityGroups: Partial<Record<SeverityGroup, SeverityRule>>;
  flags: string[]; // which yes/no filters this state's data has (see FLAG_GROUPS in state.ts)
  compareCounties: [number | string, number | string]; // what "Compare" starts with
  crnHeading: string; // the crash number's heading in CSV downloads
  hotspots: boolean; // has hotspots.json (pipeline/hotspots.py, Stage 9)
  miles: boolean; // has miles.json, miles driven by county (pipeline/miles.py, Stage 11)
};

export const STATES: Record<UsState["key"], UsState> = {
  pa: {
    key: "pa", name: "Pennsylvania", agency: "PennDOT", agencyLong: "Pennsylvania Department of Transportation (PennDOT)",
    dataDir: "data", tilesDir: "tiles",
    bounds: [[-80.52, 39.72], [-74.69, 42.27]],
    measures: ["crashes", "deaths", "serious_injuries"],
    injurySql: "serious_injury_count",
    // PennDOT severity codes (see pipeline/codes.py)
    severityGroups: {
      killed: { label: "Someone killed", values: [1] },
      serious: { label: "Serious injury", values: [2] },
      injury: { label: "Other injury", values: [3, 4, 8] },
      none: { label: "No one hurt", values: [0] },
      unknown: { label: "Unknown", values: [9] },
    },
    flags: ["pedestrian", "bicycle", "motorcycle", "hvy_truck_related", "school_bus", "young_driver", "mature_driver",
      "speeding_related", "alcohol_related", "drug_related", "distracted", "hit_run", "deer_related", "lane_departure",
      "overturned", "intersection", "work_zone", "school_zone", "interstate", "turnpike", "curved_road", "wet_road", "icy_road",
      "snow_slush_road", "dark"],
    compareCounties: [67, 2], // Philadelphia, Allegheny
    crnHeading: "penndot_crash_number",
    hotspots: true, miles: true,
  },
  ma: {
    key: "ma", name: "Massachusetts", agency: "MassDOT", agencyLong: "Massachusetts Department of Transportation (MassDOT)",
    dataDir: "data/ma", tilesDir: "tiles/ma",
    bounds: [[-73.51, 41.23], [-69.92, 42.89]],
    // MassDOT has no count of seriously injured people, only all injured people together (docs/ma/DATA_NOTES.md)
    measures: ["crashes", "deaths", "injuries"],
    injurySql: "nonfatal_injury_count",
    // MassDOT's own words (pipeline/ma_values.csv).
    severityGroups: {
      killed: { label: "Someone killed", values: ["Fatal injury"] },
      // A crash whose worst injury was serious, as MassDOT's IMPACT definitions count it: "Non-fatal injury -
      // Incapacitating" (older wording) or "Suspected Serious Injury (A)" (from 2019). A crash count, not people.
      serious: { label: "Serious injury", column: "max_injury",
        values: ["Suspected Serious Injury (A)", "Non-fatal injury - Incapacitating"] },
      injury: { label: "Someone injured", values: ["Non-fatal injury"] },
      none: { label: "No one hurt", values: ["Property damage only (none injured)"] },
      unknown: { label: "Unknown", values: ["Not Reported", "Unknown", "Reported but invalid"] },
    },
    // only the filters pipeline/build_ma.py can make from MassDOT's words
    flags: ["pedestrian", "bicycle", "school_bus", "hit_run", "work_zone", "wet_road", "icy_road", "snow_slush_road"],
    compareCounties: ["SUFFOLK", "WORCESTER"],
    crnHeading: "massdot_crash_number",
    hotspots: true, // pipeline/hotspots_ma.py
    miles: false, // no MassDOT miles driven by county on this site yet
  },
};

/** Which state the address asks for. Anything else (or nothing) means Pennsylvania, so old links keep working. */
export const stateFromSearch = (search: string): UsState => (new URLSearchParams(search).get("state") === "ma" ? STATES.ma : STATES.pa);

/** The state this page shows. (Tests run without a page, so they get Pennsylvania.) */
export const US: UsState = stateFromSearch(typeof location === "undefined" ? "" : location.search);

/** A value for SQL: numbers as numbers, words in quotes (a ' inside is doubled, so words can't break the SQL). */
export const sqlValue = (v: number | string) => (typeof v === "number" ? String(Math.trunc(v)) : `'${v.replaceAll("'", "''")}'`);

/** count(*) as crashes, deaths and this state's injury number, named after the measures. */
export const measureSql = (us: UsState = US) => `count(*)::int as crashes, coalesce(sum(fatal_count), 0)::int as deaths,
  coalesce(sum(${us.injurySql}), 0)::int as ${us.measures[2]}`;

/** The years every one of these year lists has, oldest first (both.html shows only years both states have). */
export const sharedYears = (...lists: number[][]) => lists[0].filter((y) => lists.every((l) => l.includes(y)));

/** Is a [lon, lat] point inside a state's outer box? (Near me looks nothing up outside it.) */
export const inState = (us: UsState, [lon, lat]: [number, number]) =>
  lon >= us.bounds[0][0] && lon <= us.bounds[1][0] && lat >= us.bounds[0][1] && lat <= us.bounds[1][1];
