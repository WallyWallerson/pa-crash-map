/** Crash rates (Stage 11): per 10,000 people a year, and per 100 million miles driven.
 *  Population: U.S. Census (the 2020 count, then an estimate for each later year). Miles: PennDOT, counties only. */

/** Population of one place for each year, starting at `first` (2020). */
export type People = { first: number; byYear: number[] };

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
