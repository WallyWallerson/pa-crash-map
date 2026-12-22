// How crashes look on the map: hexagons, dots, their legend and the crash cards. Shared by the one-state page
// (main.ts) and the all-states page (both.ts), so a color or size changes in one place.
import type { ExpressionSpecification, LayerSpecification, LngLat, MapGeoJSONFeature, MapLibreMap, Popup } from "maplibre-gl";
import { crashCard, type Codes, type CrashProps } from "./card";
import { hexBoundary } from "./hexgrid";
import type { Measure } from "./state";
import { legendLabels, noTotals } from "./stats";
import { OUTLINES, REGIONS } from "./outlines";
import { $, el, fresh, yearsText } from "./ui";
import { STATES, listName, type UsState } from "./usStates";

export const DOT_ZOOM = 13; // dots from here (Stage 4 tiles start at zoom 13); hexagons below
// Each hexagon size covers a range of zoom levels: big ones zoomed out, small ones zoomed in.
// The smallest size stays one zoom step past DOT_ZOOM, fading out under the dots, so there's never an empty map.
export const HEX_FADE_OUT = DOT_ZOOM + 1;
export const HEX_ZOOMS: Record<number, [number, number]> = { 5: [0, 8], 6: [8, 10.5], 7: [10.5, HEX_FADE_OUT] };
export const HEX_SIZES: Record<number, string> = { 5: "about 250 km²", 6: "about 36 km²", 7: "about 5 km²" };
// Hexagon colors: "magma", a color scale that still reads in order for color-blind people.
const HEX_COLORS = ["#3b0f70", "#8c2981", "#de4968", "#fe9f6d", "#fcfdbf"];
// Hexagons fade evenly as you zoom in, so streets and town names show more and more, but can still be seen when the
// crash dots appear at DOT_ZOOM; then they fade out under the dots (decisions 67 and 110). The legend shows the
// zoomed-out strength, so its colors stay easy to read.
const HEX_OPACITY_MAX = 0.8;
/** The hexagon strength by zoom, times k (0 to 1), which fades a size in or out when the sizes swap. */
export const hexOpacity = (k = 1): ExpressionSpecification => ["interpolate", ["linear"], ["zoom"],
  6, HEX_OPACITY_MAX * k, DOT_ZOOM, 0.25 * k, HEX_FADE_OUT, 0];
const HEX_SWAP_MS = 350; // how long one size takes to fade into the next (decision 69)

/** The map layer for one hexagon size, hidden until hexSwapper() shows it. It has no zoom range of its own: a size
 *  leaves when the next one is ready, not at a fixed zoom (decision 68). */
export const hexLayer = (id: string): LayerSpecification => ({
  id, type: "fill", source: id, maxzoom: HEX_FADE_OUT, layout: { visibility: "none" },
  paint: {
    "fill-opacity": hexOpacity(0), "fill-outline-color": "rgba(0,0,0,0.35)",
    // none if the visitor asked for less motion
    "fill-opacity-transition": { duration: matchMedia("(prefers-reduced-motion: reduce)").matches ? 0 : HEX_SWAP_MS, delay: 0 },
  },
});

/** Shows one hexagon size at a time. The old size stays until the new one can be drawn, then one fades into the
 *  other (decisions 68, 69 and 110). onShown runs once the new size is the one on screen. */
export function hexSwapper(map: MapLibreMap, onShown: (res: number) => void) {
  let shown = 0; // the hexagon size on screen (0 = none yet)
  let hideTimer = 0;
  let stopWaiting = () => {};
  const sizes = () => Object.keys(HEX_ZOOMS).map(Number).filter((r) => map.getLayer(`hex${r}`));
  const show = (r: number, on: boolean) => map.setLayoutProperty(`hex${r}`, "visibility", on ? "visible" : "none");
  // Set once per swap: MapLibre animates it. Setting it every frame would restart that animation every frame.
  const fade = (r: number, k: number) => map.setPaintProperty(`hex${r}`, "fill-opacity", hexOpacity(k));
  return {
    shown: () => shown,
    showOnly(res: number) {
      stopWaiting();
      clearTimeout(hideTimer);
      const swap = () => {
        shown = res;
        for (const r of sizes()) fade(r, r === res ? 1 : 0);
        const hideOthers = () => { for (const r of sizes()) if (r !== res) show(r, false); };
        if (res) hideTimer = window.setTimeout(hideOthers, HEX_SWAP_MS + 50); // a little later, so the fade has ended
        else hideOthers();
        onShown(res);
      };
      if (res) show(res, true);
      if (!res || res === shown) return swap();
      // A hidden layer has nothing to draw yet: MapLibre prepares it from the next frame on. Fade when that's done.
      const check = () => {
        if (!map.getLayer(`hex${res}`) || !map.isSourceLoaded(`hex${res}`)) return;
        stopWaiting();
        swap();
      };
      stopWaiting = () => { map.off("render", check); };
      map.on("render", check);
      map.triggerRepaint();
    },
  };
}
// Dot colors: Okabe-Ito, made to be told apart by color-blind people; size also shows severity (decision 17).
export const DOTS = {
  killed: { color: "#D55E00", size: 14, radius: [6, 10] },
  serious: { color: "#E69F00", size: 11, radius: [4.5, 8] },
  injury: { color: "#F0E442", size: 8, radius: [3, 6] },
  other: { color: "#56B4E9", size: 8, radius: [3, 6] }, // no one hurt, or unknown
};
const GROUPS = ["killed", "serious", "injury"] as const; // worst first: the first group a crash fits wins

/** The hexagon size for a zoom (5, 6 or 7), or 0 when zoomed in far enough for dots. */
export const hexSizeAt = (zoom: number) => Number(Object.entries(HEX_ZOOMS).find(([, [lo, hi]]) => zoom >= lo && zoom < hi)?.[0] ?? 0);

/** The colors in use, one more than there are breaks. Busiest = brightest on the dark map, darkest on the light one. */
const hexColors = (breaks: number[], light: boolean) => (light ? [...HEX_COLORS].reverse() : HEX_COLORS).slice(HEX_COLORS.length - 1 - breaks.length);

/** A fill color by number: a hexagon's measure, or a formula. */
export function hexColor(measure: Measure | ExpressionSpecification, breaks: number[], light = false): ExpressionSpecification {
  const value = typeof measure === "string" ? ["get", measure] : measure;
  const [first, ...rest] = hexColors(breaks, light);
  const step = breaks.length ? ["step", value, first, ...breaks.flatMap((b, i) => [b, rest[i]])] : first;
  return ["case", ["==", value, 0], "rgba(0,0,0,0)", step] as ExpressionSpecification;
}

/** The hexagons to draw in another shape, or not at all (null), so none sticks out over a neighbor or the water (decision 100).
 *  See hex_cuts() in pipeline/borders.py. */
export type HexCuts = Record<string, GeoJSON.Geometry | null>;

export const hexShapes = (res: number, totals: Map<string, Record<Measure, number>>, cuts: HexCuts): GeoJSON.FeatureCollection => ({
  type: "FeatureCollection",
  features: [...totals].filter(([hex]) => cuts[hex] !== null).map(([hex, t]) =>
    ({ type: "Feature", properties: t, geometry: cuts[hex] ?? { type: "Polygon", coordinates: [hexBoundary(hex, res)] } })),
});

/** Towns as map shapes with their totals, for a state without hexagons (UsState.towns). */
export const townShapes = (towns: GeoJSON.FeatureCollection, totals: Map<string, Record<Measure, number>>): GeoJSON.FeatureCollection => ({
  type: "FeatureCollection",
  features: towns.features.map((f) => {
    const { code, name, county, km2 } = f.properties!;
    return { ...f, properties: { name, county, km2, ...(totals.get(code) ?? noTotals()) } };
  }),
});
/** A town's color is by area, so a big city isn't brighter only because it's big. */
export const perArea = (m: Measure) => ["*", 100, ["/", ["get", m], ["get", "km2"]]] as ExpressionSpecification;
/** The same numbers for colorBreaks(), once per 100 km²: then the color steps fit the whole map, not only its many small cities. */
export const townValues = (shapes: GeoJSON.FeatureCollection, m: Measure): number[] =>
  shapes.features.flatMap(({ properties: p }) => Array<number>(Math.ceil(p!.km2 / 100)).fill((100 * p![m]) / p!.km2));

/** The map layer with one state's crash dots for one year. A state with only fatal crashes has no hexagons, so its dots also
 *  show zoomed out, smaller. */
export function dotLayer(us: UsState, id: string, light = false): LayerSpecification {
  /** A map style value by severity: killed, serious, injury, then everyone else. */
  const by = (killed: string | number, serious: string | number, injury: string | number, other: string | number) => {
    const values = { killed, serious, injury };
    return ["case", ...GROUPS.flatMap((g) => {
      const rule = us.severityGroups[g];
      return rule ? [["in", ["get", rule.column ?? "severity"], ["literal", rule.values]], values[g]] : [];
    }), other] as unknown as ExpressionSpecification;
  };
  const radius = (i: 0 | 1) => by(DOTS.killed.radius[i], DOTS.serious.radius[i], DOTS.injury.radius[i], DOTS.other.radius[i]);
  return {
    id, type: "circle", source: id, "source-layer": "crashes", minzoom: us.fatalOnly ? 0 : DOT_ZOOM,
    layout: { "circle-sort-key": by(2, 1, 0, 0) }, // fatal on top, then serious
    paint: {
      "circle-color": by(DOTS.killed.color, DOTS.serious.color, DOTS.injury.color, DOTS.other.color),
      "circle-radius": ["interpolate", ["linear"], ["zoom"], ...(us.fatalOnly ? [3, 0.4, 5, 1.2, 9, 4] : []), DOT_ZOOM, radius(0), 17, radius(1)] as ExpressionSpecification,
      "circle-opacity": by(1, 1, 0.75, 0.75),
      "circle-stroke-color": light ? "#fff" : "#000",
      "circle-stroke-width": us.fatalOnly ? ["interpolate", ["linear"], ["zoom"], 5, 0, 9, 0.85] : 0.85,
    },
  };
}

/** A crash's dot color, from its tile properties (the same rule as dotLayer). */
function dotColor(us: UsState, props: Record<string, unknown>): string {
  const group = GROUPS.find((g) => us.severityGroups[g]?.values.includes(props[us.severityGroups[g]!.column ?? "severity"] as never));
  return DOTS[group ?? "other"].color;
}

export function swatch(className: string, style: string) {
  const s = el("span", { className });
  s.setAttribute("style", style);
  return s;
}

/** The legend when zoomed in: what each dot color means. */
export const dotLegend = (us: UsState): HTMLElement[] => [
  el("div", { className: "legend-title", textContent: "Each dot is one crash. Click one (or press Enter) to read about it." }),
  ...[...GROUPS, "other" as const].filter((g) => g === "other" || us.severityGroups[g]).map((g) => el("div", { className: "legend-row" },
    swatch("swatch dot", `background:${DOTS[g].color};width:${DOTS[g].size}px;height:${DOTS[g].size}px`),
    g === "other" ? "No one hurt / unknown" : us.severityGroups[g]!.label)),
];

/** Each color's words. town: a number per 100 km², which can be less than 1. */
export const hexLegendLabels = (breaks: number[], town = false) =>
  legendLabels(breaks).map((text, i) => (town && !i && breaks.length ? `under ${breaks[0].toLocaleString("en-US")}` : text));

/** The legend when zoomed out: what each hexagon color means. town: whole towns are colored instead (perArea). */
export function hexLegend(what: string, res: number, breaks: number[], years: string, light = false, town = false): HTMLElement[] {
  const colors = hexColors(breaks, light), labels = hexLegendLabels(breaks, town);
  const bar = el("div", { className: "legend-bar" }, ...colors.map((color, i) =>
    Object.assign(swatch("legend-seg", `background:${color};opacity:${HEX_OPACITY_MAX}`), { title: labels[i] })));
  bar.style.gridTemplateColumns = `repeat(${colors.length}, 1fr)`;
  const ticks = labels.length > 2 ? [labels[0], labels[Math.floor(labels.length / 2)], labels[labels.length - 1]] : labels;
  return [
    el("div", { className: "legend-title", textContent: `${what} ${town ? "in each town, per 100 km² of land" : `per hexagon (${HEX_SIZES[res]})`}, ${years}` }),
    bar,
    el("div", { className: "legend-ticks" }, ...ticks.map((t) => el("span", { textContent: t }))),
  ];
}

/** " *2025 is preliminary." for the years shown that are still getting reports, or "". */
export function unfinishedNote(us: UsState, unfinished: number[], s: { from: number; to: number }): string {
  const open = unfinished.filter((y) => y >= s.from && y <= s.to);
  const rule = us.ruleChange?.underTotals && s.to >= us.ruleChange.year ? ` ${us.ruleChange.text}` : "";
  return (!open.length ? "" : us.key === "pa" ? ` *${open[0]} is preliminary.`
    : ` *${yearsText({ from: open[0], to: open[open.length - 1] })} still being updated by ${us.agency}.${us.openNote ? ` ${us.openNote}` : ""}`) + rule;
}

/** Where a crash dot came from: which state, year and code list explain it. */
export type DotSource = { us: UsState; codes: Codes; year: number; unfinished: number[] };

/** Opens the crash card for the dots under a click: fatal crashes first, with arrows when there are several.
 *  extra: what else to show under a crash's lines (story links). */
export function showCrashCards(map: MapLibreMap, popup: Popup, features: MapGeoJSONFeature[], at: LngLat,
  source: (f: MapGeoJSONFeature) => DotSource, badge: (from: DotSource) => string, extra: (props: CrashProps) => HTMLElement[] = () => []) {
  const fatal = (f: MapGeoJSONFeature) => Number(source(f).us.severityGroups.killed!.values.includes(f.properties.severity));
  // the same crash can be found twice where tiles meet
  const crashes = [...new Map(features.map((f) => [`${f.layer.id}:${f.properties.crn}`, f])).values()].sort((a, b) => fatal(b) - fatal(a));
  let index = 0;
  const render = () => {
    const f = crashes[index], from = source(f);
    const card = crashCard(from.codes, f.properties as CrashProps, from.year, from.unfinished, from.us.agency, !!from.us.mapOnly || from.us.crnHeading !== "");
    const box = el("div", { className: "card" });
    if (crashes.length > 1) {
      const arrow = (text: string, label: string, step: number) => {
        const b = el("button", { type: "button", textContent: text, onclick: () => { index = (index + step + crashes.length) % crashes.length; render(); } });
        b.setAttribute("aria-label", label);
        return b;
      };
      box.append(el("nav", {}, arrow("←", "Previous crash", -1), `${index + 1} of ${crashes.length} crashes here`, arrow("→", "Next crash", 1)));
    }
    box.append(
      el("div", { className: "card-badge" }, swatch("card-badge-dot", `background:${dotColor(from.us, f.properties)}`), badge(from)),
      el("h3", { textContent: card.title }),
      ...card.lines.map((t, i) => el("p", { className: i === 0 ? "card-when" : "", textContent: t })),
      ...extra(f.properties as CrashProps),
      el("div", { className: "footer" }, ...card.footer.map((t) => el("div", { textContent: t }))),
    );
    popup.setDOMContent(box);
  };
  render();
  popup.setLngLat(at).addTo(map);
}

// ---------- borders between states ----------
export const BORDER_LAYERS = ["state-border-casing", "state-border"];
const borderColors = (light: boolean) => (light ? ["#fff", "#1c2230"] : ["#000", "#fff"]);

/** The states' outlines over the hexagons (pipeline/borders.py): a thin bright line on a soft dark edge, so it shows on every
 *  hexagon color. On the light map it's the other way around. only: one state's outline instead of all of them. */
export function addStateBorders(map: MapLibreMap, only?: UsState["key"], light = false, under?: string) {
  map.addSource("borders", { type: "geojson", data: new URL(fresh("data/borders.geojson"), document.baseURI).href });
  // simplified shapes look rough up close, so they fade out where the dots start (the background map has its own thin border)
  const fade = (most: number) => ["interpolate", ["linear"], ["zoom"], DOT_ZOOM - 2, most, DOT_ZOOM, 0] as ExpressionSpecification;
  const [edge, line] = borderColors(light), layout = { "line-cap": "round", "line-join": "round" } as const;
  const filter = (only ? ["in", only, ["get", "states"]] : true) as ExpressionSpecification; // "ct,ma" = the border between those two
  map.addLayer({ id: BORDER_LAYERS[0], type: "line", source: "borders", maxzoom: DOT_ZOOM, filter, layout, paint: { "line-color": edge, "line-opacity": fade(0.6), "line-blur": 2,
    "line-width": ["interpolate", ["linear"], ["zoom"], 5, 3.5, 12, 7] } }, under);
  map.addLayer({ id: BORDER_LAYERS[1], type: "line", source: "borders", maxzoom: DOT_ZOOM, filter, layout, paint: { "line-color": line, "line-opacity": fade(0.9),
    "line-width": ["interpolate", ["linear"], ["zoom"], 5, 1.1, 12, 2.4] } }, under);
}

export function setBorderTheme(map: MapLibreMap, light: boolean) {
  BORDER_LAYERS.forEach((id, i) => { if (map.getLayer(id)) map.setPaintProperty(id, "line-color", borderColors(light)[i]); });
}

// ---------- the state picker ----------
/** The part of the drawing (x, y, width, height) that holds these states' outlines, with a little room around it. */
export function outlineBox(states: string[]): number[] {
  const n = states.flatMap((key) => OUTLINES[key].path.match(/-?\d+/g)!.map(Number)), xs = n.filter((_, i) => i % 2 === 0), ys = n.filter((_, i) => i % 2);
  const west = Math.min(...xs), north = Math.min(...ys), wide = Math.max(...xs) - west, high = Math.max(...ys) - north, room = Math.max(wide, high) * 0.02;
  return [west - room, north - room, wide + 2 * room, high + 2 * room];
}

/** The button next to the site's name: says which state is on screen, and opens a small map to pick another one. `current`:
 *  the state on screen, null for all of them. The map shows one region of the country at a time, starting with the one on screen.
 *  Each state is a fresh page: filters and years mean different things per state. */
export function statePicker(current: UsState["key"] | null) {
  const states = Object.values(STATES), name = current ? STATES[current].name : "All states";
  const inRegion = (region: string) => states.filter((us) => REGIONS[region].includes(us.key));
  // a state with no page of its own: show it on the all-states map
  const href = (us: UsState) => (us.mapOnly ? `${current ? "./both.html" : ""}${us.mapOnly}` : `./?state=${us.key}`);
  const svg = (keys: string[], inside: string) => `<svg viewBox="${outlineBox(keys).join(" ")}" aria-hidden="true">${inside}</svg>`;
  const path = (key: string) => `<path d="${OUTLINES[key].path}"/>`;
  const button = el("button", { type: "button", className: "state-button glass pill" });
  const onButton = current ? [current] : states.map((us) => us.key).filter((key) => !REGIONS.West.includes(key)); // its little icon (with the West in it, every state would be tiny)
  button.innerHTML = `${svg(onButton, onButton.map(path).join(""))}<span></span>`;
  button.querySelector("span")!.textContent = name;
  button.setAttribute("aria-label", `Showing ${name}. Pick another state`);

  const link = (key: string, text: string, to: string, on: boolean) => {
    const a = el("a", { href: to, textContent: text });
    a.dataset.state = key;
    if (on) a.setAttribute("aria-current", "page");
    return a;
  };
  const menu = el("div", { id: "state-menu", className: "state-menu glass", popover: "auto" });
  const tabs = el("div", { className: "segmented" }), region = el("div");
  tabs.setAttribute("role", "group");
  tabs.setAttribute("aria-label", "Region");
  const showRegion = (shown: string) => {
    for (const tab of tabs.querySelectorAll("button")) tab.setAttribute("aria-pressed", String(tab.textContent === shown));
    const here = inRegion(shown), size = Math.max(...outlineBox(REGIONS[shown]).slice(2)) / 27; // letters: the same size in every region
    // the little map is for the mouse and fingers; the list under it says the same to keyboards and screen readers
    region.innerHTML = svg(REGIONS[shown], REGIONS[shown].filter((key) => !here.some((us) => us.key === key)).map(path).join("") + here.map((us) =>
      `<a href="${href(us)}" data-state="${us.key}" tabindex="-1"${!current || us.key === current ? ' class="on"' : ""}>
      ${path(us.key)}<text x="${OUTLINES[us.key].label[0]}" y="${OUTLINES[us.key].label[1]}" dy="0.35em" style="font-size:${size}px">${us.key.toUpperCase()}</text></a>`).join(""));
    region.append(here.length ? el("nav", {}, ...here.map((us) => link(us.key, listName(us), href(us), us.key === current)))
      : el("p", { className: "muted", textContent: `No states from the ${shown} on this site yet.` }));
  };
  tabs.append(...Object.keys(REGIONS).map((text) => el("button", { type: "button", textContent: text, onclick: () => showRegion(text) })));
  showRegion(Object.keys(REGIONS).find((r) => !current || REGIONS[r].includes(current))!);
  menu.append(el("nav", {}, link("all", "All states together", "./both.html", !current)), tabs, region);
  // pointing at a state lights up both its shape and its name
  const light = (key?: string) => { for (const a of menu.querySelectorAll<HTMLElement>("[data-state]")) a.classList.toggle("hot", a.dataset.state === key || key === "all"); };
  menu.onpointerover = (e) => light((e.target as Element).closest<HTMLElement>("[data-state]")?.dataset.state);
  menu.onpointerleave = () => light();
  menu.onclick = (e) => { if ((e.target as Element).closest("a")) menu.hidePopover(); }; // New York, New Hampshire and Rhode Island only move this page's map
  menu.addEventListener("beforetoggle", () => {
    const at = button.getBoundingClientRect();
    menu.style.top = `${at.bottom + 8}px`;
    menu.style.left = `${at.left}px`;
  });
  button.popoverTargetElement = menu;
  $("state-picker").append(button, menu);
}
