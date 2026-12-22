// The states the site can show (Stage MA-4). Everything that differs between them lives here, so the rest of the
// code asks "what does this state have?" instead of knowing about any state.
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
  key: "pa" | "de" | "ny" | "ct" | "ma" | "va" | "vt" | "me" | "md" | "nh" | "ri" | "or" | "co" | "ut" | "ca";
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
  /** Filters in `flags` that aren't a yes/no column in the data: the SQL to use, and the tooltip words. */
  codeFilters?: Record<string, { sql: string; title: string }>;
  /** Where this state's meaning of a filter differs: its own button words, and the agency's definition as the tooltip. */
  flagWords?: Record<string, { label?: string; title: string }>;
  compareCounties: [number | string, number | string]; // what "Compare" starts with
  crnHeading: string; // the crash number's heading in CSV downloads ("": the state doesn't publish crash numbers)
  noVehicles?: boolean; // its crash files don't say how many vehicles were in a crash
  hotspots: boolean; // has hotspots.json (pipeline/hotspots.py, Stage 9)
  miles: boolean; // has miles.json, miles driven by county (pipeline/miles.py, Stage 11)
  milesSource?: string; // who counted the miles, for a state that has them
  counties?: string; // what its "counties" are called, if they aren't all counties
  /** A year when the state changed which crashes it counts, and what to say next to anything that compares years across it. */
  ruleChange?: { year: number; text: string; underTotals?: boolean }; // underTotals: also say it under the totals
  moreRuleChanges?: { year: number; text: string }[]; // for a state with more than one
  typeNote?: string; // said under the "type of crash" chart, when the state changed its list of types
  weatherNote?: string; // the same for the weather
  /** Some years have too few map points (poorlyMapped() in stats.ts), and not evenly: hexagons would make some towns look safer than
   *  they are, so whole towns are colored then. Says it in words, next to anything that counts crashes around one spot. */
  mapGaps?: string;
  /** For a state that says IF a crash was fatal, not how many people died: "deaths" and "injuries" count crashes there. */
  words?: Record<"many" | "one", Partial<Record<Measure, string>>>;
  /** Why the newest year isn't complete, for a state that has stopped adding crashes to its public file. */
  stopped?: string;
  /** Whole towns are colored instead of hexagons, because many crashes have no map point (decisions 92 and 156). */
  towns?: boolean;
  undercount?: string; // said next to every total and comparison, when some police departments don't report every crash
  openNote?: string; // what is still missing in the years marked *, if that's more than the last few reports
  mapOnly?: string; // only on the all-states map, no page of its own: the part of that map the state picker opens
  /** Its file only has fatal crashes: dots from far out instead of hexagons, and "not published" instead of a total. */
  fatalOnly?: boolean;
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
    codeFilters: { dark: { sql: "illumination in (2, 3, 6)",
      title: "Lighting was dark: with streetlights, without streetlights, or unknown roadway lighting (PennDOT's lighting codes)" } },
    compareCounties: [67, 2], // Philadelphia, Allegheny
    crnHeading: "penndot_crash_number",
    hotspots: true, miles: true, milesSource: "PennDOT Highway Statistics",
  },
  de: {
    key: "de", name: "Delaware", agency: "DSHS", agencyLong: "Delaware Department of Safety and Homeland Security (DSHS)",
    dataDir: "data/de", tilesDir: "tiles/de",
    bounds: [[-75.79, 38.45], [-75.04, 39.84]],
    measures: ["crashes", "deaths", "injuries"],
    injurySql: "nonfatal_injury_count",
    words: { many: { deaths: "Fatal crashes", injuries: "Injury crashes" }, one: { deaths: "fatal crash", injuries: "injury crash" } },
    // Delaware's crash class (pipeline/de_values.csv). "Non-Reportable" crashes are left out (decision 102).
    severityGroups: {
      killed: { label: "Someone killed", values: ["Fatality Crash"] },
      injury: { label: "Someone injured", values: ["Personal Injury Crash"] },
      none: { label: "No one hurt", values: ["Property Damage Only"] },
    },
    flags: ["pedestrian", "bicycle", "motorcycle", "school_bus", "alcohol_related", "drug_related", "deer_related", "work_zone",
      "wet_road", "icy_road", "snow_slush_road", "dark"],
    // the tooltips say what Delaware's own field descriptions say (docs/de/DATA_NOTES.md)
    codeFilters: {
      dark: { sql: "illumination in ('Dark-Lighted', 'Dark-Not Lighted', 'Dark-Unknown Lighting')", // same as pipeline/tours_de.py
        title: "Lighting was dark: with lights, without lights, or unknown lighting" },
      deer_related: { sql: "deer_related = 1", title: "A deer was the main cause of the crash. Crashes with a deer but another main cause are missed" },
      alcohol_related: { sql: "alcohol_related = 1", title: "Police suspected alcohol use by anyone involved, except passengers" },
      drug_related: { sql: "drug_related = 1", title: "Police suspected drug use by anyone involved, except passengers" },
      motorcycle: { sql: "motorcycle = 1", title: "A motorcycle or scooter was involved" },
    },
    compareCounties: ["New Castle", "Sussex"],
    crnHeading: "",
    hotspots: false, // no street names, and crashes at one corner don't share a map point
    miles: true, milesSource: "DelDOT's yearly HPMS reports",
    ruleChange: { year: 2021, text: "On September 30, 2021, Delaware raised the damage a crash without injuries needs to be counted here from " +
      "$1,500 to $2,000. So years before and after that aren't counted exactly the same way." },
  },
  // Only on the all-states map: New York State doesn't publish where each crash happened (pipeline/build_ny.py, decision 92).
  ny: {
    key: "ny", name: "New York", agency: "NYS DMV", agencyLong: "New York State Department of Motor Vehicles",
    dataDir: "data/ny", tilesDir: "tiles/ny",
    bounds: [[-79.77, 40.49], [-71.85, 45.02]],
    measures: ["crashes", "deaths", "injuries"],
    injurySql: "nonfatal_injury_count",
    severityGroups: {
      killed: { label: "Someone killed", values: ["killed"] },
      injury: { label: "Someone injured", values: ["injured"] },
      none: { label: "No one hurt", values: ["none"] },
    },
    flags: [], compareCounties: ["", ""], crnHeading: "", hotspots: false, miles: false,
    towns: true, mapOnly: "#6.2/42.9/-75.8",
  },
  ct: {
    key: "ct", name: "Connecticut", agency: "CTDOT", agencyLong: "Connecticut Department of Transportation (CTDOT) and University of Connecticut",
    dataDir: "data/ct", tilesDir: "tiles/ct",
    bounds: [[-73.73, 40.98], [-71.78, 42.06]],
    measures: ["crashes", "deaths", "injuries"],
    injurySql: "nonfatal_injury_count",
    words: { many: { deaths: "Fatal crashes", injuries: "Injury crashes" }, one: { deaths: "fatal crash", injuries: "injury crash" } },
    // the worst injury in the crash (pipeline/ct_values.csv)
    severityGroups: {
      killed: { label: "Someone killed", values: ["Fatal Injury (K)"] },
      serious: { label: "Serious injury", values: ["Suspected Serious Injury (A)"] },
      injury: { label: "Other injury", values: ["Suspected Minor Injury (B)", "Possible Injury (C)"] },
      none: { label: "No one hurt", values: ["No Apparent Injury (O)"] },
      unknown: { label: "Unknown", values: ["Not recorded"] },
    },
    flags: ["pedestrian", "bicycle", "school_bus", "deer_related", "overturned", "work_zone", "wet_road", "icy_road", "snow_slush_road", "dark"],
    codeFilters: { dark: { sql: "illumination in ('Dark-Lighted', 'Dark-Not Lighted', 'Dark-Unknown Lighting')", // same as pipeline/tours_ct.py
      title: "Lighting was dark: with streetlights, without streetlights, or unknown lighting" } },
    compareCounties: ["Fairfield", "Hartford"],
    crnHeading: "connecticut_crash_number",
    hotspots: false, miles: false,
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
  va: {
    key: "va", name: "Virginia", agency: "VDOT", agencyLong: "Virginia Department of Transportation (VDOT)",
    dataDir: "data/va", tilesDir: "tiles/va",
    bounds: [[-83.68, 36.53], [-75.16, 39.47]],
    measures: ["crashes", "deaths", "serious_injuries"],
    injurySql: "serious_injury_count",
    // VDOT's own words (pipeline/va_values.csv)
    severityGroups: {
      killed: { label: "Someone killed", values: ["Fatal Injury"] },
      serious: { label: "Serious injury", values: ["Severe Injury"] },
      injury: { label: "Other injury", values: ["Visible Injury", "Nonvisible Injury"] },
      none: { label: "No one hurt", values: ["Property Damage Only"] },
    },
    flags: ["pedestrian", "bicycle", "motorcycle", "hvy_truck_related", "young_driver", "mature_driver", "speeding_related", "alcohol_related",
      "drug_related", "distracted", "drowsy", "unbelted", "hit_run", "deer_related", "intersection", "work_zone", "school_zone", "interstate",
      "urban", "rural", "curved_road", "wet_road", "icy_road", "snow_slush_road", "dark"],
    codeFilters: {
      dark: { sql: "illumination in ('Darkness - Road Lighted', 'Darkness - Road Not Lighted', 'Darkness - Unknown Road Lighting')",
        title: "Lighting was dark: with streetlights, without streetlights, or unknown lighting" },
      rural: { sql: "urban = 0", title: "Outside VDOT's urban areas" },
    },
    // shortened from VDOT's Crash Data Dictionary (docs/va/DATA_NOTES.md)
    flagWords: {
      hvy_truck_related: { label: "Truck or bus", title: "A heavy vehicle: a commercial truck, a bus or a single-unit truck" },
      young_driver: { label: "Driver 15–20", title: "Any driver who is at least 15 and not yet 21" },
      mature_driver: { label: "Driver 65+", title: "Any driver who is 65 or older" },
      speeding_related: { title: "A vehicle was going faster than the speed limit, or too fast for the conditions" },
      alcohol_related: { title: "A driver, bicyclist or pedestrian had been drinking, by a test or as the officer saw it. It doesn't mean over the legal limit" },
      drug_related: { title: "A driver, bicyclist or pedestrian had been using drugs" },
      distracted: { title: "A driver or bicyclist was distracted. VDOT counts tiredness as a distraction too" },
      drowsy: { title: "A driver or bicyclist was tired or asleep" },
      unbelted: { title: "Someone in a car, van or truck wore no seatbelt or proper child restraint" },
      hit_run: { title: "A driver fled the scene" },
      deer_related: { title: "The main collision was with a deer. Crashes after swerving for one aren't counted" },
      intersection: { title: "Within 250 feet of an intersection, or marked as intersection-related by the officer" },
      school_zone: { title: "In a school zone, with or without school activity" },
      urban: { title: "Inside VDOT's urban areas" },
    },
    compareCounties: ["Fairfax County", "Virginia Beach City"],
    counties: "counties and cities", // Virginia's 38 cities aren't inside a county (pipeline/places_va.py)
    crnHeading: "virginia_crash_number",
    hotspots: true, // pipeline/hotspots_va.py
    miles: true, milesSource: "VDOT traffic report 1206",
    ruleChange: { year: 2025, text: "Since July 2025, Virginia leaves out more crashes where no one was hurt (damage under $3,000; before, $1,500).", underTotals: true },
  },
  vt: {
    key: "vt", name: "Vermont", agency: "VTrans", agencyLong: "Vermont Agency of Transportation (VTrans)",
    dataDir: "data/vt", tilesDir: "tiles/vt",
    bounds: [[-73.44, 42.72], [-71.46, 45.02]],
    measures: ["crashes", "deaths", "injuries"],
    injurySql: "nonfatal_injury_count",
    words: { many: { deaths: "Fatal crashes", injuries: "Injury crashes" }, one: { deaths: "fatal crash", injuries: "injury crash" } },
    // VTrans' own words (pipeline/vt_values.csv)
    severityGroups: {
      killed: { label: "Someone killed", values: ["Fatal"] },
      injury: { label: "Someone injured", values: ["Injury"] },
      none: { label: "No one hurt", values: ["Property Damage Only"] },
    },
    // no motorcycles: the data has none from August 2020 to April 2022 (decision 120)
    flags: ["pedestrian", "bicycle", "hvy_truck_related", "alcohol_related", "drug_related", "deer_related", "moose_related", "intersection",
      "wet_road", "icy_road", "snow_slush_road", "night"],
    codeFilters: { night: { sql: "illumination = 'Night'", // same as pipeline/tours_vt.py
      title: "By the clock, as VTrans counts it: 6 pm to 7 am from October to March, 8 pm to 6 am from April to September" } },
    flagWords: {
      pedestrian: { title: "VTrans lists one kind per crash, so a crash with both a pedestrian and a truck counts for only one of them" },
      bicycle: { title: "VTrans lists one kind per crash, so a crash with both a bicycle and a truck counts for only one of them" },
      hvy_truck_related: { title: "VTrans lists one kind per crash, so a crash with both a truck and a pedestrian counts for only one of them" },
      alcohol_related: { title: "VTrans lists alcohol, or alcohol and drugs, as the impairment in the crash" },
      drug_related: { title: "VTrans lists drugs, or alcohol and drugs, as the impairment in the crash" },
      deer_related: { title: "VTrans lists a deer as the animal in the crash" },
      moose_related: { title: "VTrans lists a moose as the animal in the crash" },
      intersection: { title: "At an intersection or a roundabout. From 2018 to 2022, 11% to 19% of crashes don't say, so some are missed" },
    },
    compareCounties: ["Chittenden", "Rutland"],
    crnHeading: "",
    hotspots: true, // pipeline/hotspots_vt.py
    miles: true, milesSource: "VTrans",
    ruleChange: { year: 2020, text: "Since 2020, police in Vermont have reported fewer crashes without injuries, VTrans says. So a drop from 2019 to 2020 " +
      "or later doesn't have to mean that fewer crashes happened." },
  },
  me: {
    key: "me", name: "Maine", agency: "MaineDOT", agencyLong: "Maine Department of Transportation (MaineDOT)",
    dataDir: "data/me", tilesDir: "tiles/me",
    bounds: [[-71.09, 42.97], [-66.94, 47.46]],
    measures: ["crashes", "deaths", "serious_injuries"],
    injurySql: "serious_injury_count",
    // the worst injury in the crash (pipeline/me_values.csv)
    severityGroups: {
      killed: { label: "Someone killed", values: ["Fatal Injury (K)"] },
      serious: { label: "Serious injury", values: ["Suspected Serious Injury (A)"] },
      injury: { label: "Other injury", values: ["Suspected Minor Injury (B)", "Possible Injury (C)"] },
      none: { label: "No one hurt", values: ["No Apparent Injury (O)"] },
    },
    // no alcohol, drugs, distraction, seat belts, ages or trucks: MaineDOT doesn't publish them (docs/me/DATA_NOTES.md)
    flags: ["pedestrian", "bicycle", "motorcycle", "school_bus", "speeding_related", "deer_related", "moose_related", "animal_related",
      "intersection", "work_zone", "interstate", "urban", "rural", "curved_road", "wet_road", "icy_road", "snow_slush_road", "dark"],
    codeFilters: {
      dark: { sql: "illumination in ('Dark - Lighted', 'Dark - Not Lighted', 'Dark - Unknown Lighting')",
        title: "Lighting was dark: with lights, without lights, or unknown lighting" },
      rural: { sql: "urban = 0", title: "On a road MaineDOT calls rural" },
    },
    flagWords: {
      speeding_related: { title: "A driver was recorded as over the speed limit, or too fast for the conditions. Only the first two vehicles of a crash are in the data" },
      deer_related: { title: "The type of crash was \"deer\". Crashes after swerving for one can have another type" },
      moose_related: { title: "The type of crash was \"moose\". Crashes after swerving for one can have another type" },
      animal_related: { title: "The type of crash was a deer, moose, bear, turkey or another animal" },
      intersection: { title: "Where three or more roads meet, or at a traffic circle or roundabout" },
      urban: { title: "On a road MaineDOT calls urban" },
      icy_road: { title: "Ice or frost on the road" },
    },
    compareCounties: ["Cumberland", "Penobscot"],
    crnHeading: "maine_crash_number",
    noVehicles: true, // MaineDOT's count of "units" includes pedestrians and bicyclists (docs/me/DATA_NOTES.md)
    hotspots: true, // pipeline/hotspots_me.py
    miles: false, // no official table we can download (docs/me/DATA_NOTES.md)
    ruleChange: { year: 2023, text: "On October 25, 2023, Maine raised the damage a crash without injuries needs to be counted from $1,000 to $2,000. " +
      "So years before and after that aren't counted exactly the same way." },
  },
  md: {
    key: "md", name: "Maryland", agency: "Maryland State Police", agencyLong: "Maryland State Police (MDSP)",
    dataDir: "data/md", tilesDir: "tiles/md",
    bounds: [[-79.49, 37.89], [-75.05, 39.72]],
    measures: ["crashes", "deaths", "injuries"],
    injurySql: "nonfatal_injury_count",
    words: { many: { deaths: "Fatal crashes", injuries: "Injury crashes" }, one: { deaths: "fatal crash", injuries: "injury crash" } },
    // the words of pipeline/md_values.csv
    severityGroups: {
      killed: { label: "Someone killed", values: ["Fatal Crash"] },
      injury: { label: "Someone injured", values: ["Injury Crash"] },
      none: { label: "No one hurt", values: ["Property Damage Crash"] },
    },
    // Only filters whose yearly numbers run on smoothly across January 1, 2024, when police got a new crash report (decision 125).
    // Not offered: intersection and interstate (they jump that day), and motorcycle, truck, alcohol and seat belt (only since 2024).
    flags: ["pedestrian", "bicycle", "school_bus", "deer_related", "overturned", "work_zone", "wet_road", "icy_road", "snow_slush_road", "dark"],
    codeFilters: { dark: { sql: "illumination in ('Dark - Lighted', 'Dark - Not Lighted', 'Dark - Unknown Lighting')", // same as pipeline/tours_md.py
      title: "Lighting was dark: with lights, without lights, or unknown lighting" } },
    flagWords: {
      pedestrian: { title: "Hitting a pedestrian was the first or second harmful thing that happened" },
      bicycle: { title: "Hitting a bicycle was the first or second harmful thing that happened" },
      deer_related: { label: "Animal", title: "Hitting an animal was the first or second harmful thing that happened. The data doesn't say which animal" },
      overturned: { title: "Rolling over was the first or second harmful thing that happened" },
      school_bus: { title: "A school bus was involved, directly or indirectly" },
    },
    compareCounties: ["Baltimore City", "Baltimore County"],
    counties: "counties and Baltimore City", // the city isn't inside a county (pipeline/places_md.py)
    crnHeading: "", // the only number is the police report number, which this site leaves out
    hotspots: true, // pipeline/hotspots_md.py
    miles: true, milesSource: "Maryland State Highway Administration",
    ruleChange: { year: 2024, text: "On January 1, 2024, Maryland's police started using a new crash report. Yearly totals run on without a jump, " +
      "but details like lighting were written down a little differently before and after." },
    typeNote: "Maryland's list of crash types changed on January 1, 2024. Older crashes use other words than newer ones (\"Same Direction Rear End\" " +
      "and \"Front to Rear\"), so types can't be compared across that date.",
  },
  ut: {
    key: "ut", name: "Utah", agency: "UDOT", agencyLong: "Utah Department of Transportation (UDOT)",
    dataDir: "data/ut", tilesDir: "tiles/ut",
    bounds: [[-114.06, 36.99], [-109.04, 42.01]],
    measures: ["crashes", "deaths", "serious_injuries"],
    injurySql: "serious_injury_count",
    // UDOT's own words (pipeline/ut_values.csv)
    severityGroups: {
      killed: { label: "Someone killed", values: ["Fatal"] },
      serious: { label: "Serious injury", values: ["Suspected Serious Injury"] },
      injury: { label: "Other injury", values: ["Suspected Minor Injury", "Possible Injury"] },
      none: { label: "No one hurt", values: ["No Injury/PDO"] },
    },
    // Not offered: hit and run, work zone, commercial vehicle. Their yearly numbers jump, and UDOT doesn't say why (decision 150).
    flags: ["pedestrian", "bicycle", "motorcycle", "train", "transit", "young_driver", "mature_driver", "speeding_related", "impaired", "distracted",
      "drowsy", "unbelted", "wild_animal", "lane_departure", "overturned", "intersection", "interstate", "curved_road", "wet_road", "icy_road",
      "snow_slush_road", "dark"],
    codeFilters: { dark: { sql: "illumination in ('Dark - Lighted', 'Dark - Not Lighted', 'Dark - Unknown Lighting')",
      title: "Lighting was dark: with lights, without lights, or unknown lighting" } },
    // shortened from UDOT's "Rollup Definitions" (docs/ut/DATA_NOTES.md)
    flagWords: {
      motorcycle: { title: "A motorcycle, scooter or moped was involved" },
      train: { title: "A freight train, light rail train or passenger train was involved" },
      transit: { title: "A school bus, city bus, coach, other bus, light rail train or passenger train was involved" },
      young_driver: { label: "Driver 15–19", title: "Any driver who was 15 to 19 years old" },
      mature_driver: { label: "Driver 65+", title: "Any driver who was 65 or older" },
      speeding_related: { title: "A driver was over the speed limit, or too fast for the conditions" },
      impaired: { title: "A driver's test was positive for alcohol or drugs. UDOT calls this \"DUI / Impaired\"" },
      distracted: { title: "UDOT marks the crash as having a distracted driver" },
      drowsy: { title: "A driver was drowsy, asleep or fatigued" },
      unbelted: { title: "Someone in a car, van or truck wore no seatbelt" },
      wild_animal: { title: "A wild animal was hit at some point in the crash. The data doesn't say which animal" },
      lane_departure: { label: "Left the lane", title: "A vehicle ran off the road, or crossed the middle of it" },
      intersection: { title: "Where roads meet, at a roundabout, or where a ramp meets a road" },
      icy_road: { title: "Ice on the road" },
    },
    compareCounties: ["Salt Lake", "Utah"],
    stopped: "UDOT's public file stops on August 4, 2025",
    crnHeading: "udot_crash_id",
    hotspots: true, // pipeline/hotspots_ut.py
    miles: true, milesSource: "UDOT",
    ruleChange: { year: 2019, text: "On May 14, 2019, Utah raised the damage a crash without injuries needs to be reported from $1,500 to $2,500. " +
      "So years before and after that aren't counted exactly the same way." },
    typeNote: "Some types changed a lot from year to year: head-on crashes went from 1,341 in 2018 to 597 in 2021 and 963 in 2024, and most \"Unknown\" types are " +
      "in 2019 to 2021. UDOT doesn't say why, so it may be how they were written down.",
  },
  // Only on the all-states map, and only fatal crashes: New Hampshire publishes no file with every crash (docs/nh/DATA_NOTES.md).
  nh: {
    key: "nh", name: "New Hampshire", agency: "U.S. NHTSA (FARS)", agencyLong: "U.S. National Highway Traffic Safety Administration (NHTSA), FARS",
    dataDir: "data/nh", tilesDir: "tiles/nh",
    bounds: [[-72.56, 42.69], [-70.60, 45.31]],
    measures: ["crashes", "deaths", "injuries"],
    injurySql: "nonfatal_injury_count",
    severityGroups: { killed: { label: "Someone killed", values: ["killed"] } },
    flags: [], compareCounties: ["", ""], crnHeading: "", hotspots: false, miles: false,
    mapOnly: "#7/44/-71.6", fatalOnly: true,
  },
  // The same: Rhode Island has no official public file yet (docs/ri/DATA_NOTES.md).
  ri: {
    key: "ri", name: "Rhode Island", agency: "U.S. NHTSA (FARS)", agencyLong: "U.S. National Highway Traffic Safety Administration (NHTSA), FARS",
    dataDir: "data/ri", tilesDir: "tiles/ri",
    bounds: [[-71.91, 41.10], [-71.12, 42.02]],
    measures: ["crashes", "deaths", "injuries"],
    injurySql: "nonfatal_injury_count",
    severityGroups: { killed: { label: "Someone killed", values: ["killed"] } },
    flags: [], compareCounties: ["", ""], crnHeading: "", hotspots: false, miles: false,
    mapOnly: "#8.7/41.6/-71.5", fatalOnly: true,
  },
  or: {
    key: "or", name: "Oregon", agency: "ODOT", agencyLong: "Oregon Department of Transportation (ODOT)",
    dataDir: "data/or", tilesDir: "tiles/or",
    bounds: [[-124.71, 41.99], [-116.46, 46.30]],
    measures: ["crashes", "deaths", "serious_injuries"],
    injurySql: "serious_injury_count",
    // pipeline/or_values.csv. "Serious Injury": ODOT's injury crashes with at least one person seriously injured
    severityGroups: {
      killed: { label: "Someone killed", values: ["Fatal Injury"] },
      serious: { label: "Serious injury", values: ["Serious Injury"] },
      injury: { label: "Other injury", values: ["Non-Fatal Injury"] },
      none: { label: "No one hurt", values: ["Property Damage Only"] },
    },
    // no motorcycles, trucks, drivers' ages, school buses or distraction: ODOT's crash table doesn't have them (docs/or/DATA_NOTES.md)
    flags: ["pedestrian", "bicycle", "speeding_related", "alcohol_related", "drug_related", "hit_run", "deer_related", "overturned", "intersection",
      "work_zone", "school_zone", "interstate", "urban", "rural", "curved_road", "wet_road", "icy_road", "snow_slush_road", "dark"],
    codeFilters: {
      dark: { sql: "illumination in ('Darkness - With Street Lights', 'Darkness - No Street Lights')",
        title: "Lighting was dark: with or without street lights" },
      rural: { sql: "urban = 0", title: "On a road ODOT calls rural" },
    },
    flagWords: {
      drug_related: { title: "Drugs were involved. Since 2016 ODOT counts marijuana separately, and it isn't part of this" },
      hit_run: { title: "Someone fled the scene, and someone was hurt or killed. Since 2016 ODOT doesn't record this for crashes without injuries, so no year counts those" },
      deer_related: { label: "Deer or elk", title: "A deer or an elk was one of the first three things ODOT lists for the crash" },
      overturned: { title: "A vehicle rolled over, as the first harmful thing that happened or after it" },
      intersection: { title: "At an intersection" },
      work_zone: { title: "In a work zone. ODOT leaves this empty for about half of all crashes, so some are missed" },
      school_zone: { title: "In a school zone. ODOT leaves this empty for about half of all crashes, so some are missed" },
      interstate: { title: "On a road ODOT classes as an interstate" },
      urban: { title: "On a road ODOT calls urban" },
      curved_road: { title: "ODOT lists one kind of place per crash, so a curve at an intersection or on a bridge isn't counted" },
    },
    compareCounties: ["Multnomah", "Washington"],
    crnHeading: "odot_crash_id",
    hotspots: true, // pipeline/hotspots.py, like Pennsylvania
    miles: false, // ODOT's miles by county are for state highways only (docs/or/DATA_NOTES.md)
    ruleChange: { year: 2018, text: "On January 1, 2018, Oregon raised the damage a crash without injuries needs to be counted from $1,500 to $2,500. " +
      "So years before and after that aren't counted the same way." },
    moreRuleChanges: [
      { year: 2011, text: "Since 2011, Oregon's data includes crash reports that ODOT couldn't use before. So a rise from years before 2011 doesn't have to mean that more crashes happened." },
      { year: 2016, text: "In 2016, ODOT started recording fewer details for crashes without injuries." },
      { year: 2021, text: "ODOT counts far more people as seriously injured from 2021 on, and its documents don't say why. So don't compare serious injuries with earlier years." },
    ],
  },
  co: {
    key: "co", name: "Colorado", agency: "CDOT", agencyLong: "Colorado Department of Transportation (CDOT)",
    dataDir: "data/co", tilesDir: "tiles/co",
    bounds: [[-109.07, 36.99], [-102.04, 41.01]],
    measures: ["crashes", "deaths", "serious_injuries"],
    injurySql: "serious_injury_count",
    // the worst injury in the crash, from CDOT's counts of people for each (pipeline/build_co.py)
    severityGroups: {
      killed: { label: "Someone killed", values: ["Fatal Injury (K)"] },
      serious: { label: "Serious injury", values: ["Suspected Serious Injury (A)"] },
      injury: { label: "Other injury", values: ["Suspected Minor Injury (B)", "Possible Injury (C)"] },
      none: { label: "No one hurt", values: ["No Apparent Injury (O)"] },
    },
    // Only filters whose yearly numbers run on smoothly across 2021, when CDOT's columns and words changed (decision 143).
    flags: ["pedestrian", "bicycle", "motorcycle", "hvy_truck_related", "alcohol_related", "drowsy", "deer_related", "elk_related", "moose_related",
      "animal_related", "overturned", "intersection", "interstate", "urban", "rural", "wet_road", "icy_road", "snow_slush_road", "dark"],
    codeFilters: {
      dark: { sql: "illumination in ('Dark - Lighted', 'Dark - Unlighted')", title: "Lighting was dark: with lights or without" },
      rural: { sql: "urban = 0", title: "CDOT gives no city or town for the crash" },
    },
    // what each filter counts: pipeline/co_values.csv
    flagWords: {
      pedestrian: { title: "Hitting a pedestrian was one of the harmful things that happened" },
      bicycle: { title: "Hitting a bicycle was one of the harmful things that happened" },
      motorcycle: { title: "One of the first two vehicles was a motorcycle. The data only describes two vehicles per crash" },
      hvy_truck_related: { label: "Truck or bus", title: "One of the first two vehicles was a truck over 10,000 pounds or a bus" },
      alcohol_related: { title: "Police suspected alcohol for a driver, pedestrian or bicyclist in the crash. It doesn't mean over the legal limit" },
      drowsy: { title: "Police listed one of the first two drivers as asleep or tired" },
      deer_related: { title: "The wild animal in the crash was a deer or a fawn" },
      elk_related: { title: "The wild animal in the crash was an elk" },
      moose_related: { title: "The wild animal in the crash was a moose" },
      animal_related: { label: "Any wild animal", title: "Hitting a wild animal was one of the harmful things that happened" },
      overturned: { title: "Rolling over was one of the harmful things that happened" },
      intersection: { title: "At an intersection, related to one, or in a roundabout" },
      urban: { label: "In a city or town", title: "CDOT gives a city or town for the crash" },
      rural: { label: "Outside towns", title: "CDOT gives no city or town for the crash" },
      icy_road: { title: "Ice on the road" },
    },
    compareCounties: ["Denver", "El Paso"],
    crnHeading: "",
    hotspots: true, // pipeline/hotspots_co.py
    miles: false, // no official county table for all roads (docs/co/DATA_NOTES.md)
    ruleChange: { year: 2021, text: "From 2021 on, CDOT's data has other columns and other words. Crashes, deaths and serious injuries run on without a jump, " +
      "but details like the weather and the type of crash were written down differently before and after." },
    typeNote: "CDOT's list of crash types changed in 2021. Many types kept their name, but some were split or merged (\"Tree/Shrubbery\" became \"Tree\"), " +
      "so types can't be compared well across that year.",
    weatherNote: "CDOT's words for the weather changed in 2021. Before, there was one word for snow, sleet and hail, and none for clear or cloudy. In early 2021, " +
      "\"Sleet or Hail\" was also used for ordinary snow.",
    mapGaps: "From 2009 to 2011 and in 2021, a quarter to a third of Colorado's crashes have no map point, and in some cities half of them. " +
      "So a spot can look safer in those years than it was. Since 2023, over 90% have a point.",
  },
  // One statewide file from the California Highway Patrol, with the reports of every police department (docs/ca/DATA_NOTES.md).
  ca: {
    key: "ca", name: "California", agency: "CHP", agencyLong: "California Highway Patrol (CHP)",
    dataDir: "data/ca", tilesDir: "tiles/ca",
    bounds: [[-124.49, 32.52], [-114.13, 42.02]],
    measures: ["crashes", "deaths", "injuries"],
    injurySql: "nonfatal_injury_count",
    // our words for the number of people killed and hurt (pipeline/build_ca.py): the file has no column for how bad a crash was
    severityGroups: {
      killed: { label: "Someone killed", values: ["Fatal"] },
      injury: { label: "Someone injured", values: ["Injury"] },
      none: { label: "No one hurt", values: ["Property Damage Only"] },
      unknown: { label: "Unknown", values: ["Not recorded"] },
    },
    flags: ["pedestrian", "bicycle", "speeding_related", "alcohol_related", "hit_run", "animal_related", "overturned", "work_zone", "highway",
      "wet_road", "snow_slush_road", "fog", "dark"],
    codeFilters: { dark: { sql: "illumination in ('Dark (street lights)', 'Dark (no street lights)', 'Dark (street lights not working)')",
      title: "Lighting was dark: with street lights, without them, or with street lights that didn't work" } },
    flagWords: {
      pedestrian: { title: "A vehicle hit a pedestrian, or police described what a pedestrian was doing" },
      bicycle: { title: "The motor vehicle hit a bicycle. Other crashes with a bicycle are missed" },
      speeding_related: { title: "Police named speed as the main cause: too fast for the conditions or over the maximum limit (Vehicle Code 22350 and 22349)" },
      alcohol_related: { label: "Alcohol or drugs", title: "Police named driving under the influence of alcohol or drugs as the main cause (Vehicle Code 23152 and 23153)" },
      hit_run: { title: "Police marked the crash as a hit and run" },
      animal_related: { title: "The motor vehicle hit an animal. The data doesn't say which animal" },
      overturned: { title: "The type of crash was overturned" },
      work_zone: { title: "Police marked a construction or repair zone" },
      highway: { title: "Police marked the crash as on a state highway, freeways included" },
      wet_road: { title: "The road surface was wet" },
      snow_slush_road: { label: "Snowy or icy road", title: "The road surface was snowy or icy" },
      fog: { title: "Police wrote down fog or low visibility as the weather" },
    },
    compareCounties: ["Riverside", "San Bernardino"],
    crnHeading: "", noVehicles: true,
    hotspots: false, // too many map points are missing in the biggest cities (decision 159)
    miles: true, milesSource: "Caltrans' yearly California Public Road Data",
    towns: true,
    mapGaps: "Many crashes in California have no map point: about 1 in 4 since 2022, and more before. In Los Angeles and San Diego it's over " +
      "4 in 10, and in Oakland, San Francisco and Sacramento over half. Those crashes have no dot, and they aren't counted around a spot.",
    undercount: "Some California police departments, like San Diego's, send in almost no crashes without injuries. So California has more crashes than shown " +
      "here, and its totals can't be compared well with another state's or between cities.",
    openNote: "Many of those crashes don't say yet how many people were killed or hurt, so deaths and injuries are too low.",
    ruleChange: { year: 2021, text: "Los Angeles police crashes in the data fell from 30,045 in 2020 to 13,908 in 2021, mostly ones without injuries. " +
      "So California's totals before and after 2021 aren't fully comparable." },
  },
};

/** The state's name, plus what it leaves out, for lists where it stands next to states that show every crash. */
export const listName = (us: UsState) => (us.fatalOnly ? `${us.name} (fatal crashes only)` : us.name);

/** Which state the address asks for. Anything else (or nothing) means Pennsylvania, so old links keep working. */
export const stateFromSearch = (search: string): UsState =>
  Object.values(STATES).find((us) => us.key === new URLSearchParams(search).get("state") && !us.mapOnly) ?? STATES.pa;

/** The state this page shows. (Tests run without a page, so they get Pennsylvania.) */
export const US: UsState = stateFromSearch(typeof location === "undefined" ? "" : location.search);

/** A value for SQL: numbers as numbers, words in quotes (a ' inside is doubled, so words can't break the SQL). */
export const sqlValue = (v: number | string) => (typeof v === "number" ? String(Math.trunc(v)) : `'${v.replaceAll("'", "''")}'`);

/** count(*) as crashes, deaths and this state's injury number, named after the measures. */
export const measureSql = (us: UsState = US) => `count(*)::int as crashes, coalesce(sum(fatal_count), 0)::int as deaths,
  coalesce(sum(${us.injurySql}), 0)::int as ${us.measures[2]}`;

/** The years that at least this many of the lists have (all of them, if not said), oldest first. */
export const sharedYears = (lists: number[][], atLeast = lists.length) =>
  [...new Set(lists.flat())].filter((y) => lists.filter((l) => l.includes(y)).length >= atLeast).sort((a, b) => a - b);

/** Is a [lon, lat] point inside a state's outer box? (Near me looks nothing up outside it.) */
export const inState = (us: UsState, [lon, lat]: [number, number]) =>
  lon >= us.bounds[0][0] && lon <= us.bounds[1][0] && lat >= us.bounds[0][1] && lat <= us.bounds[1][1];

/** The CSV's columns: [column in the state's crash files, CSV heading, code table for words]. A column the files don't have breaks the download. */
export const csvColumns = (us: UsState): [string, string, string?][] => [
  ...(us.crnHeading ? [["crn", us.crnHeading] as [string, string]] : []), ["year", "year"], ["month", "month"], ["day_of_week", "day_of_week", "day_of_week"],
  ["hour", "hour"], ["county", "county", "county"], ["municipality", "municipality", "municipality"], ["street", "street"],
  ["severity", "worst_injury", "severity"], ["fatal_count", us.words ? "fatal_crash" : "people_killed"],
  us.words ? ["nonfatal_injury_count", "injury_crash"] : us.measures[2] === "serious_injuries" ? ["serious_injury_count", "people_seriously_injured"] : ["nonfatal_injury_count", "people_injured"],
  ...(us.words || us.noVehicles ? [] : [["vehicle_count", "vehicles"] as [string, string]]), ["collision_type", "collision_type", "collision_type"],
  ...(us.key === "md" ? [] : [["weather1", "weather", "weather"] as [string, string, string]]), // not in Maryland's crash table
  ["illumination", "lighting", "illumination"], ["road_condition", "road_surface", "road_condition"], ["lat", "latitude"], ["lon", "longitude"],
];
