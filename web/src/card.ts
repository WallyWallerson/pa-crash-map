// The words on a crash card (decisions 20-22). Plain functions with no map code, so Vitest can test them.

/** Code -> words tables from data/codes.json (JSON keys are always text, so code 3 is looked up as "3"). */
export type Codes = Record<string, Record<string, string>>;

/** A dot's details as they come out of the map tiles. A blank value arrives as "" (see pipeline/tiles.py). */
export type CrashProps = Record<string, string | number>;

const DAYS = ["Sunday", "Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday"];
// Plain words for the other states' crash severity, like PennDOT's severity_plain in codes.json.
const PLAIN: Record<string, string> = {
  "Fatal injury": "Someone was killed", "Non-fatal injury": "Someone was hurt",
  "Property damage only (none injured)": "No one was hurt",
  // Connecticut, Maine and Colorado
  "Fatal Injury (K)": "Someone was killed", "Suspected Serious Injury (A)": "Someone was seriously hurt",
  "Suspected Minor Injury (B)": "Someone was hurt", "Possible Injury (C)": "Someone may have been hurt",
  "No Apparent Injury (O)": "No one appeared hurt",
  // Virginia (Connecticut's words for minor and possible injuries, which are the same K-A-B-C-O scale)
  "Fatal Injury": "Someone was killed", "Severe Injury": "Someone was seriously hurt", "Visible Injury": "Someone was hurt",
  "Nonvisible Injury": "Someone may have been hurt", "Property Damage Only": "No one was hurt",
  // Delaware
  "Fatality Crash": "Someone was killed", "Personal Injury Crash": "Someone was hurt",
  // Vermont (its third word, "Property Damage Only", is Virginia's too)
  "Fatal": "Someone was killed", "Injury": "Someone was hurt",
  // Utah ("Fatal" is Vermont's too)
  "Suspected Serious Injury": "Someone was seriously hurt", "Suspected Minor Injury": "Someone was hurt",
  "Possible Injury": "Someone may have been hurt", "No Injury/PDO": "No one was hurt",
  // Maryland
  "Fatal Crash": "Someone was killed", "Injury Crash": "Someone was hurt", "Property Damage Crash": "No one was hurt",
  // Oregon (its words for "killed" and "no one hurt" are Virginia's too)
  "Serious Injury": "Someone was seriously hurt", "Non-Fatal Injury": "Someone was hurt",
  // New York (our own words: pipeline/build_ny.py)
  killed: "Someone was killed", injured: "Someone was hurt", none: "No one was hurt",
};

/** Massachusetts: MassDOT's files already hold words, not codes. This makes a Codes table where each word
 *  "looks up" itself, so the same card, chart and CSV code works for both states. County and town names come out
 *  in the Census spelling from places.json ("WEST SPRINGFIELD" -> "West Springfield"). */
export function wordsAsCodes(labels: Record<string, string[]>, places?: { rows: (number | string | null)[][] }): Codes {
  const codes: Codes = Object.fromEntries(Object.entries(labels).map(([field, words]) => [field, Object.fromEntries(words.map((w) => [w, w]))]));
  if (places) { codes.county = {}; codes.municipality = {}; }
  for (const [kind, code, name] of places?.rows ?? []) codes[kind === "county" ? "county" : "municipality"][String(code)] = String(name);
  codes.day_of_week = Object.fromEntries(DAYS.map((d, i) => [String(i + 1), d])); // 1 = Sunday, like PennDOT
  codes.severity_plain = PLAIN;
  return codes;
}

const MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August", "September",
  "October", "November", "December"];

const num = (v: string | number | undefined): number | null => (typeof v === "number" ? v : null);

/** The agency's word for a code, or null if it's missing or just says "unknown"/"other"/"not reported". */
export function label(codes: Codes, table: string, code: string | number | undefined): string | null {
  const text = codes[table]?.[String(code)];
  return text && !/^(unknown|other|not reported|not applicable|reported but invalid)/i.test(text) ? text : null;
}

/** "Bucks" -> "Bucks County". Virginia's names already say what they are: "Fairfax County", "Fairfax City". */
export const countyName = (name: string) => (/ (County|City)$/.test(name) ? name : `${name} County`);

/** Hour 17 means "between 5:00 and 5:59 PM", so "around 5 PM". */
export function hourText(hour: number | null): string {
  if (hour === null || hour < 0 || hour > 23) return "time unknown";
  if (hour === 0) return "around midnight";
  if (hour === 12) return "around noon";
  return `around ${hour % 12} ${hour < 12 ? "AM" : "PM"}`;
}

/** "A Sunday in March 2024, around 5 PM". PennDOT's data has no day of the month (decision 20). */
export function whenText(codes: Codes, dayOfWeek: number | null, month: number | null, year: number, hour: number | null): string {
  const day = dayOfWeek === null ? null : label(codes, "day_of_week", dayOfWeek);
  const monthName = month !== null && month >= 1 && month <= 12 ? MONTHS[month - 1] : null;
  const when = monthName ? `${monthName} ${year}` : `${year}`;
  return `${day ? `A ${day} in` : "Sometime in"} ${when}, ${hourText(hour)}`;
}

/** "Someone was killed (Fatal)": plain words first, PennDOT's official term in brackets (decision 21). */
export function severityText(codes: Codes, severity: number | string | null): string { // MassDOT: words
  const plain = label(codes, "severity_plain", severity ?? "") ?? "Unknown if anyone was hurt";
  const official = codes.severity?.[String(severity)];
  return official ? `${plain} (${official})` : plain;
}

/** "HARLEYSVILLE PK & ALLENTOWN RD" -> "Harleysville Pk & Allentown Rd" (PennDOT writes streets in capitals). */
export function titleCase(text: string): string {
  return text.toLowerCase().replace(/\b[a-z]/g, (c) => c.toUpperCase()).replace(/'S\b/g, "'s") // "Bearse's Way"
    // "US-7", "SR-101A", "VT Route 2A", "OR 99W", "NE 82nd Ave", "NB" (northbound), "NF46" (a national forest road), "CR 18E"
    .replace(/\b(Us|Vt)(?=[ .-])|\bSr(?=-\d)|\bOr(?= \d)|\bCr(?= \d)|\bMlk\b|\b([NS][ew]|[NSEW]b|Nf\d+|\d+[a-z])\b/g, (c) => c.toUpperCase());
}

const plural = (n: number, one: string, many: string) => `${n.toLocaleString()} ${n === 1 ? one : many}`;

export type Card = { title: string; lines: string[]; footer: string[] };

/** The safety stories (data/tours.json, made by pipeline/tours.py). */
export type Story = { id: string; title: string };

/** The stories a crash or hot spot links to. `ids` comes from the pipeline: "motorcycles,dark" on a crash dot,
 *  ["intersections"] on a hot spot. Ids the site doesn't know are skipped. */
export function matchingStories(ids: string | string[] | undefined, stories: Story[]): Story[] {
  const wanted = typeof ids === "string" ? ids.split(",") : ids ?? [];
  return stories.filter((s) => wanted.includes(s.id));
}

/** `numbered`: false if there's no crash number to show (Delaware publishes none; Maryland's is a police report number).
 *  `unfinished`: the years still getting reports (PennDOT: the newest; MassDOT: its "open" years).
 *  `stopped`: said instead when the state no longer adds crashes (usStates.ts). */
export function crashCard(codes: Codes, p: CrashProps, year: number, unfinished: number | number[], agency = "PennDOT", numbered = true, stopped = ""): Card {
  const lines = [whenText(codes, num(p.day_of_week), num(p.month), year, num(p.hour))];

  const town = label(codes, "municipality", p.municipality);
  const county = label(codes, "county", p.county);
  const place = [town, county && countyName(county)].filter(Boolean).join(", ");
  const street = typeof p.street === "string" && p.street ? titleCase(p.street) : null;
  if (street || place) lines.push([street, place].filter(Boolean).join(" · "));

  const people = [];
  const killed = num(p.fatal_count) ?? 0;
  const serious = num(p.serious_injury_count) ?? 0;
  const injured = num(p.nonfatal_injury_count) ?? 0; // Massachusetts: all injured people (no "serious" count)
  const vehicles = num(p.vehicle_count);
  if (killed) people.push(`${plural(killed, "person", "people")} killed`);
  if (serious) people.push(`${plural(serious, "person", "people")} seriously injured`);
  if (injured) people.push(`${plural(injured, "person", "people")} injured`);
  if (vehicles) people.push(plural(vehicles, "vehicle", "vehicles"));
  if (people.length) lines.push(people.join(" · "));

  const conditions = [
    label(codes, "collision_type", p.collision_type),
    label(codes, "weather", p.weather1),
    label(codes, "illumination", p.illumination),
    label(codes, "road_condition", p.road_condition) && `${label(codes, "road_condition", p.road_condition)} road`,
  ].filter(Boolean);
  if (conditions.length) lines.push(conditions.join(" · "));

  const footer = [numbered ? `${p.source ?? agency} crash number ${p.crn}` : `Source: ${agency}. No crash number is shown.`]; // New York's dots have more than one source
  if ([unfinished].flat().includes(year)) footer.push(stopped ? `${year} is not complete: ${stopped}.` : `${year} data is preliminary: ${agency} is still receiving reports.`);
  return { title: severityText(codes, typeof p.severity === "string" && p.severity ? p.severity : num(p.severity)), lines, footer };
}
