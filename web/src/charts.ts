// Charts drawn with plain page elements (no chart library needed). Every chart has a "Show as table"
// underneath with every number, for screen readers and anyone who prefers numbers (Stage 6).
import { colorBreaks } from "./stats";
import { el, fmt } from "./ui";

export type Item = { label: string; value: number; key?: string };

/** A chart's title, the picture, and the same numbers as a table. */
function chartBox(title: string, picture: HTMLElement, head: string[], rows: (string | number)[][], readout?: HTMLElement) {
  picture.setAttribute("aria-hidden", "true"); // screen readers get the table instead
  const table = el("table", {},
    el("thead", {}, el("tr", {}, ...head.map((h) => el("th", { textContent: h, scope: "col" })))),
    el("tbody", {}, ...rows.map((r) => el("tr", {}, ...r.map((v) => el("td", { textContent: typeof v === "number" ? fmt(v) : v }))))));
  const heading = readout ? el("div", { className: "chart-head" }, el("h3", { textContent: title }), readout) : el("h3", { textContent: title });
  return el("section", { className: "chart" }, heading, picture,
    el("details", { className: "as-table" }, el("summary", { textContent: "Show as table" }), table));
}

/** Upright columns, e.g. crashes per year. The tallest and the last column show their number. */
export function columns(title: string, items: Item[], valueName: string) {
  const max = Math.max(1, ...items.map((i) => i.value));
  const show = new Set([items.length - 1, items.findIndex((i) => i.value === max)]);
  const readout = el("span", { className: "chart-readout" });
  const picture = el("div", { className: "columns" }, ...items.map((item, n) => {
    const col = el("div", { className: "col", title: `${item.label}: ${fmt(item.value)} ${valueName}` },
      el("span", { className: "col-value", textContent: show.has(n) ? fmt(item.value) : "" }),
      // 18px: the number above the bar (.col-value in style.css). Without it, all tall bars were squeezed to one height.
      Object.assign(el("span", { className: "col-bar" }), { style: `height:calc(${item.value / max} * (100% - 18px))` }),
      el("span", { className: "col-label", textContent: item.label }));
    col.addEventListener("mouseenter", () => { readout.textContent = `${item.label}: ${fmt(item.value)}`; });
    return col;
  }));
  picture.addEventListener("mouseleave", () => { readout.textContent = ""; });
  return chartBox(title, picture, ["", valueName], items.map((i) => [i.label, i.value]), readout);
}

/** Sideways bars with the name on the left and the number at the end, biggest first. */
export function bars(title: string, items: Item[], valueName: string, onPick?: (item: Item) => void) {
  const max = Math.max(1, ...items.map((i) => i.value));
  const picture = el("div", { className: "bars" }, ...items.map((item) => {
    const row = el(onPick ? "button" : "div", { className: "bar-row", title: `${item.label}: ${fmt(item.value)} ${valueName}` },
      el("span", { className: "bar-label", textContent: item.label }),
      el("span", { className: "bar-track" }, Object.assign(el("span", { className: "bar" }), { style: `width:${(item.value / max) * 100}%` })),
      el("span", { className: "bar-value", textContent: fmt(item.value) }));
    if (onPick) row.onclick = () => onPick(item);
    return row;
  }));
  const box = chartBox(title, picture, ["", valueName], items.map((i) => [i.label, i.value]));
  if (onPick) picture.removeAttribute("aria-hidden"); // clickable rows must stay reachable by keyboard
  return box;
}

const DAYS = ["Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"];
export const hourName = (h: number) => (h === 0 ? "12 AM" : h === 12 ? "12 PM" : h < 12 ? `${h} AM` : `${h - 12} PM`);

/** The crash clock: 7 days x 24 hours, darker/brighter = more. grid[day 0-6][hour 0-23].
 *  Pass `breaks` to give two clocks the same colors, so they can be compared. */
export function clock(title: string, grid: number[][], valueName: string, breaks = colorBreaks(grid.flat())) {
  const step = (v: number) => (v === 0 ? 0 : 1 + breaks.filter((b) => v >= b).length + (4 - breaks.length));
  const readout = el("span", { className: "chart-readout" });
  const picture = el("div", { className: "clock" },
    el("span"), ...[0, 6, 12, 18].map((h) => el("span", { className: "clock-hour", textContent: hourName(h) })),
    ...grid.flatMap((hours, d) => [
      el("span", { className: "clock-day", textContent: DAYS[d] }),
      ...hours.map((v, h) => {
        const cell = el("span", { className: `cell s${step(v)}`, title: `${DAYS[d]} ${hourName(h)}: ${fmt(v)} ${valueName}` });
        cell.addEventListener("mouseenter", () => { readout.textContent = `${DAYS[d]} ${hourName(h)}: ${fmt(v)}`; });
        return cell;
      }),
    ]));
  picture.addEventListener("mouseleave", () => { readout.textContent = ""; });
  const scale = el("div", { className: "clock-scale", ariaHidden: "true" },
    "Fewer", ...[1, 2, 3, 4, 5].map((n) => el("span", { className: `swatch-mini s${n}` })), "More");
  const wrap = el("div", {}, picture, scale);
  return chartBox(title, wrap, ["Hour", ...DAYS], Array.from({ length: 24 }, (_, h) => [hourName(h), ...grid.map((hours) => hours[h])]), readout);
}
