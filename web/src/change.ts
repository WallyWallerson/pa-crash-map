// "Before / after" (decision 86): did one spot have fewer crashes after a road change? The visitor says where and in
// which year; this site has no data about road work.

/** Crashes within this distance of the picked point count. It's wide enough to hold a whole intersection. */
export const SPOT_FEET = 250;
export const SPOT_MILES = SPOT_FEET / 5280;
const MOST_YEARS = 5;

export type Windows = { before: [number, number]; after: [number, number]; years: number };

/** The same number of complete years on each side of the change (5 at most), leaving out the year of the change
 *  itself, or null if a side has none. `complete` = the finished years, oldest first. */
export function changeWindows(change: number, complete: number[]): Windows | null {
  const years = Math.min(MOST_YEARS, change - complete[0], complete[complete.length - 1] - change);
  if (!(years >= 1)) return null;
  return { before: [change - years, change - 1], after: [change + 1, change + years], years };
}

/** "31% fewer", "8% more", "about the same". null when there was nothing before to compare with. */
export function changeText(before: number, after: number): string | null {
  if (!before) return null;
  const percent = Math.round((100 * (after - before)) / before);
  return percent === 0 ? "about the same" : `${Math.abs(percent)}% ${percent < 0 ? "fewer" : "more"}`;
}
