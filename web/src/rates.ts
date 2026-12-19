/** Crash rates (Stage 11): per 10,000 people a year, and per 100 million miles driven.
 *  Population: U.S. Census (the 2020 count, then an estimate for each later year). Miles: PennDOT, counties only. */
import type { Table } from "./stats";

/** Population of one place for each year, starting at `first` (2020). */
export type People = { first: number; byYear: number[] };

/** places.json. Pennsylvania's rows end with each place's population by year (from population_years[0] = 2020);
 *  Massachusetts' have only the 2020 count (the "population" column), used for every year. */
export type PlacesFile = Table & { population_years?: number[] };

/** One place's people (a row of places.json), or null if the Census has no number for it. */
export function placePeople(p: PlacesFile, row: Table["rows"][number]): People | null {
  const byYearCol = p.columns.indexOf("population_by_year");
  const byYear = byYearCol >= 0 ? (row[byYearCol] as unknown as number[] | null)
    : row[p.columns.indexOf("population")] == null ? null : [row[p.columns.indexOf("population")] as number];
  return byYear ? { first: p.population_years?.[0] ?? 2020, byYear } : null;
}

/** Everyone in the state: its counties added up, year by year. */
export function statePeople(p: PlacesFile): People {
  const counties = p.rows.filter((r) => r[0] === "county").map((r) => placePeople(p, r)!);
  return { first: counties[0].first, byYear: counties[0].byYear.map((_, i) => counties.reduce((a, c) => a + c.byYear[i], 0)) };
}

/** Everyone counted once for each year they lived there: each year's population added up.
 *  Years before the first Census number use the first one; years after the last use the last one. */
export function personYears(p: People, from: number, to: number): number {
  let sum = 0;
  for (let y = from; y <= to; y++) sum += p.byYear[Math.min(Math.max(y - p.first, 0), p.byYear.length - 1)];
  return sum;
}

const daysIn = (year: number) => (year % 4 === 0 ? 366 : 365); // shortcut: wrong for 2100, fine until then

/** Miles driven in years from..to, from PennDOT's miles per day. null if a year has no PennDOT number. */
export function milesDriven(dailyByYear: Map<number, number>, from: number, to: number): number | null {
  let sum = 0;
  for (let y = from; y <= to; y++) {
    const daily = dailyByYear.get(y);
    if (daily === undefined) return null;
    sum += daily * daysIn(y);
  }
  return sum;
}

export const perPeople = (n: number, personYears: number) => (n / personYears) * 10_000;
export const perMiles = (n: number, miles: number) => (n / miles) * 100_000_000;

/** A rate rounded to as many decimals as it needs: 152, 41.3, 1.27, 0.08. */
export const roundRate = (v: number) => (v >= 100 ? Math.round(v) : Number(v.toFixed(v >= 10 ? 1 : 2)));
export const rateText = (v: number) => (Number.isFinite(v) ? roundRate(v).toLocaleString("en-US") : "–");
