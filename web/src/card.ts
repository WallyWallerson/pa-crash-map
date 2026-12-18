// The words on a crash card (decisions 20-22). Plain functions with no map code, so Vitest can test them.

/** Code -> words tables from data/codes.json (JSON keys are always text, so code 3 is looked up as "3"). */
export type Codes = Record<string, Record<string, string>>;

/** A dot's details as they come out of the map tiles. A blank value arrives as "" (see pipeline/tiles.py). */
export type CrashProps = Record<string, string | number>;

const MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August", "September",
  "October", "November", "December"];

const num = (v: string | number | undefined): number | null => (typeof v === "number" ? v : null);

/** PennDOT's word for a code, or null if it's missing or just says "unknown"/"other". */
export function label(codes: Codes, table: string, code: string | number | undefined): string | null {
  const text = codes[table]?.[String(code)];
  return text && !/^(unknown|other)/i.test(text) ? text : null;
}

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
export function severityText(codes: Codes, severity: number | null): string {
  const plain = label(codes, "severity_plain", severity ?? "") ?? "Unknown if anyone was hurt";
  const official = codes.severity?.[String(severity)];
  return official ? `${plain} (${official})` : plain;
}

/** "HARLEYSVILLE PK & ALLENTOWN RD" -> "Harleysville Pk & Allentown Rd" (PennDOT writes streets in capitals). */
export function titleCase(text: string): string {
  return text.toLowerCase().replace(/\b[a-z]/g, (c) => c.toUpperCase());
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

export function crashCard(codes: Codes, p: CrashProps, year: number, preliminaryYear: number): Card {
  const lines = [whenText(codes, num(p.day_of_week), num(p.month), year, num(p.hour))];

  const town = label(codes, "municipality", p.municipality);
  const county = label(codes, "county", p.county);
  const place = [town, county && `${county} County`].filter(Boolean).join(", ");
  const street = typeof p.street === "string" && p.street ? titleCase(p.street) : null;
  if (street || place) lines.push([street, place].filter(Boolean).join(" · "));

  const people = [];
  const killed = num(p.fatal_count) ?? 0;
  const serious = num(p.serious_injury_count) ?? 0;
  const vehicles = num(p.vehicle_count);
  if (killed) people.push(`${plural(killed, "person", "people")} killed`);
  if (serious) people.push(`${plural(serious, "person", "people")} seriously injured`);
  if (vehicles) people.push(plural(vehicles, "vehicle", "vehicles"));
  if (people.length) lines.push(people.join(" · "));

  const conditions = [
    label(codes, "collision_type", p.collision_type),
    label(codes, "weather", p.weather1),
    label(codes, "illumination", p.illumination),
    label(codes, "road_condition", p.road_condition) && `${label(codes, "road_condition", p.road_condition)} road`,
  ].filter(Boolean);
  if (conditions.length) lines.push(conditions.join(" · "));

  const footer = [`PennDOT crash number ${p.crn}`];
  if (year === preliminaryYear) footer.push(`${year} data is preliminary: PennDOT is still receiving reports.`);
  return { title: severityText(codes, num(p.severity)), lines, footer };
}
