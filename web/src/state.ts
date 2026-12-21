// What the map is showing (years, hexagon measure, filters), kept in the address bar so a link
// shows someone else exactly the same view. Plain functions, tested with Vitest (decision 40).
// Which filters and measures exist depends on the state (Pennsylvania or Massachusetts): see usStates.ts.
import { US, sqlValue, type SeverityGroup, type UsState } from "./usStates";

export type { SeverityGroup };
/** Everything hexagons can count. Each state uses three: crashes, deaths, and its own injury number. */
export const MEASURES = ["crashes", "deaths", "serious_injuries", "injuries"] as const;
export type Measure = (typeof MEASURES)[number];

/** Each measure's words, and for exactly 1 ("1 death", not "1 deaths"). Some states have their own (usStates.ts). */
export const MEASURE_WORDS: Record<Measure, string> = { crashes: "Crashes", deaths: "Deaths", serious_injuries: "Serious injuries",
  injuries: "People injured", ...US.words?.many };
export const MEASURE_ONE: Record<Measure, string> = { crashes: "crash", deaths: "death", serious_injuries: "serious injury",
  injuries: "person injured", ...US.words?.one };

/** Flag filters: short labels here; the website shows PennDOT's full definition as a tooltip.
 *  Each state only shows the ones its data has (UsState.flags). */
export const FLAG_GROUPS: Record<string, Record<string, string>> = {
  "Who was involved": {
    pedestrian: "Pedestrian", bicycle: "Bicycle", motorcycle: "Motorcycle", hvy_truck_related: "Heavy truck",
    school_bus: "School bus", young_driver: "Driver 16–20", mature_driver: "Driver over 65",
  },
  "What happened": {
    speeding_related: "Speeding", alcohol_related: "Alcohol", drug_related: "Drugs", distracted: "Distracted",
    hit_run: "Hit and run", deer_related: "Deer", lane_departure: "Left its lane", overturned: "Rollover",
  },
  "Where and conditions": {
    intersection: "Intersection", work_zone: "Work zone", school_zone: "School zone", interstate: "Interstate",
    turnpike: "Turnpike", curved_road: "Curve", wet_road: "Wet road", icy_road: "Icy road",
    snow_slush_road: "Snowy road", dark: "Dark",
  },
};
/** Filters that aren't one of PennDOT's yes/no flags: the SQL to use, and the tooltip words (Stage 10). */
export const CODE_FILTERS: Record<string, { sql: string; title: string }> = {
  dark: {
    sql: "illumination in (2, 3, 6)",
    title: "Lighting was dark: with streetlights, without streetlights, or unknown roadway lighting (PennDOT's lighting codes)",
  },
};

export type State = {
  from: number;
  to: number;
  show: Measure;
  severity: SeverityGroup[]; // empty = every severity (decision 18)
  flags: string[]; // crashes must have ALL of these
  hour: number | null; // 0-23 = only crashes in that hour (the time-lapse uses this); null = any time
};

export function defaultState(years: number[]): State {
  const last = years[years.length - 1];
  return { from: Math.max(years[0], last - 4), to: last, show: "crashes", severity: [], flags: [], hour: null }; // decision 26
}

/** Reads ?from=2021&to=2025&show=deaths&sev=killed,serious&flags=pedestrian&hour=17. Anything invalid, or that this
 *  state's data doesn't have, is ignored. (?state=ma is read by usStates.ts.) `start`: what a plain address shows. */
export function parseState(search: string, years: number[], us: UsState = US, start = defaultState(years)): State {
  const q = new URLSearchParams(search);
  const s = { ...start };
  const year = (v: string | null) => (v !== null && years.includes(Number(v)) ? Number(v) : null);
  s.from = year(q.get("from")) ?? s.from;
  s.to = year(q.get("to")) ?? s.to;
  if (s.from > s.to) [s.from, s.to] = [s.to, s.from];
  const show = q.get("show");
  if (show && (us.measures as string[]).includes(show)) s.show = show as Measure;
  const list = (key: string) => (q.get(key) ?? "").split(",").filter(Boolean);
  s.severity = list("sev").filter((g): g is SeverityGroup => Object.hasOwn(us.severityGroups, g));
  s.flags = list("flags").filter((f) => us.flags.includes(f));
  const hour = q.get("hour");
  if (hour !== null && /^\d{1,2}$/.test(hour) && Number(hour) <= 23) s.hour = Number(hour);
  return s;
}

/** The opposite of parseState. Leaves out settings that are the default, so plain links stay short. The state is
 *  always there, because an address without one opens all states (decision 84). us null: the all-states page. */
export function stateToSearch(s: State, years: number[], us: UsState | null = US, d = defaultState(years)): string {
  const q = new URLSearchParams();
  if (us) q.set("state", us.key);
  if (s.from !== d.from) q.set("from", String(s.from));
  if (s.to !== d.to) q.set("to", String(s.to));
  if (s.show !== d.show) q.set("show", s.show);
  if (s.severity.length) q.set("sev", s.severity.join(","));
  if (s.flags.length) q.set("flags", s.flags.join(","));
  if (s.hour !== null) q.set("hour", String(s.hour));
  const text = q.toString().replaceAll("%2C", ",");
  return text ? `?${text}` : "";
}

export const isFiltered = (s: State) => s.severity.length > 0 || s.flags.length > 0 || s.hour !== null;

/** The filters as SQL for DuckDB. Only names from the lists above ever get in, never typed text. */
export function whereSql(s: State, us: UsState = US): string {
  const parts: string[] = [];
  // A crash matches if it fits ANY picked button. Each button checks the severity column, or its own (usStates.ts).
  const byColumn = new Map<string, (number | string)[]>();
  for (const g of s.severity) {
    const rule = us.severityGroups[g];
    if (rule) byColumn.set(rule.column ?? "severity", [...(byColumn.get(rule.column ?? "severity") ?? []), ...rule.values]);
  }
  const sev = [...byColumn].map(([column, values]) => `${column} in (${values.map(sqlValue).join(", ")})`);
  if (sev.length) parts.push(sev.length === 1 ? sev[0] : `(${sev.join(" or ")})`);
  for (const f of s.flags) if (us.flags.includes(f)) parts.push(CODE_FILTERS[f]?.sql ?? `${f} = 1`);
  if (s.hour !== null) parts.push(`hour = ${Math.trunc(s.hour)}`);
  return parts.length ? parts.join(" and ") : "true";
}

export const yearRange = (s: { from: number; to: number }) => Array.from({ length: s.to - s.from + 1 }, (_, i) => s.from + i);
