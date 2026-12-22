// Plain math for the map and charts, with no page code, so Vitest can test it.
import { MEASURES, type Measure } from "./state";

/** The compact table shape every summary file uses: {"columns": [...], "rows": [[...], ...]}. */
export type Table = { columns: string[]; rows: (number | string | null)[][] };
/** Every measure; the ones a state doesn't have stay 0 (Massachusetts has no serious_injuries, PA no injuries). */
export type Totals = Record<Measure, number>;
export const noTotals = (): Totals => ({ crashes: 0, deaths: 0, serious_injuries: 0, injuries: 0 });

/**
 * Adds up a summary table over the years from..to, grouped by `keys` (column names).
 * Returns key text (the key values joined with ",", e.g. "1,17" for Sunday 5 PM) -> totals.
 */
export function sumTable(t: Table, from: number, to: number, keys: string[]): Map<string, Totals> {
  const col = (name: string) => t.columns.indexOf(name);
  const year = col("year");
  const measures = MEASURES.filter((m) => col(m) >= 0); // the measures this file has
  const keyCols = keys.map(col);
  const out = new Map<string, Totals>();
  for (const row of t.rows) {
    if ((row[year] as number) < from || (row[year] as number) > to) continue;
    const key = keyCols.map((i) => row[i]).join(",");
    const total = out.get(key) ?? noTotals();
    for (const m of measures) total[m] += row[col(m)] as number;
    out.set(key, total);
  }
  return out;
}

/** Too few crashes have a map point in these years for a fair map: under 80% (decision 142). `t` = by_year.json. */
export function poorlyMapped(t: Table, years: number[]): boolean {
  const [year, crashes, off] = ["year", "crashes", "not_on_map"].map((c) => t.columns.indexOf(c));
  const sum = (col: number) => t.rows.filter((r) => years.includes(r[year] as number)).reduce((n, r) => n + (r[col] as number), 0);
  return sum(off) > 0.2 * sum(crashes);
}

/** Where the colors change, from the data itself: half the values get the first color, the top 3% the last. */
export function colorBreaks(values: number[]): number[] {
  const sorted = values.filter((v) => v > 0).sort((a, b) => a - b);
  if (!sorted.length) return [];
  const round = (v: number) => Number(v.toPrecision(v < 10 ? 1 : 2)); // 1,234 -> 1,200: easier to read in the legend
  const breaks = [0.5, 0.75, 0.9, 0.97].map((q) => round(sorted[Math.floor(q * (sorted.length - 1))]));
  return [...new Set(breaks)].filter((b) => b > 1); // the map needs each break bigger than the last
}

/** Legend text for each color: breaks [10, 50] -> ["1–9", "10–49", "50 or more"]. */
export function legendLabels(breaks: number[]): string[] {
  const fmt = (n: number) => n.toLocaleString("en-US");
  const edges = [1, ...breaks];
  return edges.map((lo, i) => {
    if (i === breaks.length) return `${fmt(lo)} or more`;
    const hi = edges[i + 1] - 1;
    return lo === hi ? fmt(lo) : `${fmt(lo)}–${fmt(hi)}`;
  });
}

/** The key of the place a search means. Capitals don't matter and the end can be left out: "pittsburgh" finds
 *  "Pittsburgh City, Allegheny County". An exact name wins, then the place with the most people. */
export function findPlace(text: string, places: Map<string, { name: string; population: number }>): string | undefined {
  const t = text.trim().toLowerCase();
  if (!t) return undefined;
  const fits = [...places].map(([key, p]) => ({ key, name: p.name.toLowerCase(), population: p.population }))
    .filter((p) => p.name.startsWith(t) && !/[a-z]/.test(p.name[t.length] ?? "")); // whole words: "pitt" isn't Pittsburgh
  return (fits.find((p) => p.name === t) ?? fits.sort((a, b) => b.population - a.population)[0])?.key;
}

/** "Baltimore" could mean Baltimore City or Baltimore County: two different places, so the search asks which one. */
export function twoPlaces(text: string, places: Map<string, { name: string }>): string[] {
  const t = text.trim().toLowerCase();
  const both = [...places.values()].map((p) => p.name).filter((name) => [`${t} city`, `${t} county`].includes(name.toLowerCase()));
  return both.length === 2 ? both : [];
}

/** Turns rows into CSV text (what spreadsheets open). Commas, quotes and line breaks inside a value are made safe. */
export function toCsv(columns: string[], rows: unknown[][]): string {
  const cell = (v: unknown) => {
    const text = v === null || v === undefined ? "" : String(v);
    // A value starting with = + - @ (or a tab or line break) could run as a formula in a spreadsheet, so it gets
    // a ' in front. Only plain numbers like -3 or -75.16 are left alone: "-2+3+cmd|..." is an attack, not a number.
    const safe = /^[=+\-@\t\r]/.test(text) && !/^-?\d+(\.\d+)?$/.test(text) ? `'${text}` : text;
    return /[",\r\n]/.test(safe) ? `"${safe.replaceAll('"', '""')}"` : safe;
  };
  return [columns, ...rows].map((r) => r.map(cell).join(",")).join("\r\n") + "\r\n";
}
