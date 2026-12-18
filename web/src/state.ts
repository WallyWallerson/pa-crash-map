// What the map is showing (years, hexagon measure, filters), kept in the address bar so a link
// shows someone else exactly the same view. Plain functions, tested with Vitest (decision 40).

export const MEASURES = ["crashes", "deaths", "serious_injuries"] as const;
export type Measure = (typeof MEASURES)[number];

/** Severity groups for the filter, as PennDOT severity codes (see pipeline/codes.py). */
export const SEVERITY_GROUPS = {
  killed: { label: "Someone killed", codes: [1] },
  serious: { label: "Serious injury", codes: [2] },
  injury: { label: "Other injury", codes: [3, 4, 8] },
  none: { label: "No one hurt", codes: [0] },
  unknown: { label: "Unknown", codes: [9] },
} as const;
export type SeverityGroup = keyof typeof SEVERITY_GROUPS;

/** Flag filters: short labels here; the website shows PennDOT's full definition as a tooltip. */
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
const ALL_FLAGS = Object.values(FLAG_GROUPS).flatMap((g) => Object.keys(g));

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

/** Reads ?from=2021&to=2025&show=deaths&sev=killed,serious&flags=pedestrian&hour=17. Anything invalid is ignored. */
export function parseState(search: string, years: number[]): State {
  const q = new URLSearchParams(search);
  const s = defaultState(years);
  const year = (v: string | null) => (v !== null && years.includes(Number(v)) ? Number(v) : null);
  s.from = year(q.get("from")) ?? s.from;
  s.to = year(q.get("to")) ?? s.to;
  if (s.from > s.to) [s.from, s.to] = [s.to, s.from];
  const show = q.get("show");
  if (show && (MEASURES as readonly string[]).includes(show)) s.show = show as Measure;
  const list = (key: string) => (q.get(key) ?? "").split(",").filter(Boolean);
  s.severity = list("sev").filter((g): g is SeverityGroup => g in SEVERITY_GROUPS);
  s.flags = list("flags").filter((f) => ALL_FLAGS.includes(f));
  const hour = q.get("hour");
  if (hour !== null && /^\d{1,2}$/.test(hour) && Number(hour) <= 23) s.hour = Number(hour);
  return s;
}

/** The opposite of parseState. Leaves out anything that's the default, so plain links stay short. */
export function stateToSearch(s: State, years: number[]): string {
  const d = defaultState(years);
  const q = new URLSearchParams();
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
export function whereSql(s: State): string {
  const parts: string[] = [];
  if (s.severity.length) parts.push(`severity in (${s.severity.flatMap((g) => SEVERITY_GROUPS[g].codes).join(", ")})`);
  for (const f of s.flags) if (ALL_FLAGS.includes(f)) parts.push(CODE_FILTERS[f]?.sql ?? `${f} = 1`);
  if (s.hour !== null) parts.push(`hour = ${Math.trunc(s.hour)}`);
  return parts.length ? parts.join(" and ") : "true";
}

export const yearRange = (s: { from: number; to: number }) => Array.from({ length: s.to - s.from + 1 }, (_, i) => s.from + i);
