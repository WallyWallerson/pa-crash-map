// The "all states" page (both.html), which the site opens on: every state in usStates.ts on one map. Map only:
// hexagons, crash dots and crash cards, with each state's totals kept apart. Filters, charts and stories stay on each
// state's own page, because the states record crashes differently (usStates.ts).
//
// The states share the hexagon grid (hexgrid.ts) and don't touch, so their hexagons can sit on one map.
// Look constants below are copied from main.ts. shortcut: copied, not shared; move them to one module if they
// start to drift.
import { LngLatBounds, MapLibreMap, NavigationControl, Popup, addProtocol, setWorkerUrl, type ExpressionSpecification, type GeoJSONSource, type LngLat, type MapGeoJSONFeature } from "maplibre-gl";
import workerUrl from "maplibre-gl/dist/maplibre-gl-worker.mjs?url";
import "maplibre-gl/dist/maplibre-gl.css";
import { Protocol } from "pmtiles";
import { crashCard, wordsAsCodes, type Codes, type CrashProps } from "./card";
import { hexBoundary } from "./hexgrid";
import { parseState, stateToSearch, yearRange, type State } from "./state";
import { colorBreaks, legendLabels, sumTable, type Table } from "./stats";
import { STATES, sharedYears, type UsState } from "./usStates";
import { $, cantStart, el, fmt, fresh, loadJson, loadOnce, plainMapIfDown, shareView, yearsText } from "./ui";
import "./style.css";

addProtocol("pmtiles", new Protocol().tile);
setWorkerUrl(workerUrl);

// ---------- the look (same as main.ts) ----------
const DOT_ZOOM = 13;
const HEX_FADE_OUT = DOT_ZOOM + 0.5;
const HEX_ZOOMS: Record<number, [number, number]> = { 5: [0, 8], 6: [8, 10.5], 7: [10.5, HEX_FADE_OUT] };
const HEX_AREA: Record<number, string> = { 5: "about 250 km²", 6: "about 36 km²", 7: "about 5 km²" };
const HEX_COLORS = ["#3b0f70", "#8c2981", "#de4968", "#fe9f6d", "#fcfdbf"];
const HEX_OPACITY_MAX = 0.8;
const HEX_OPACITY: ExpressionSpecification = ["interpolate", ["linear"], ["zoom"], 6, HEX_OPACITY_MAX, 12, 0.45, DOT_ZOOM, 0.35, HEX_FADE_OUT, 0];
const DOTS = [ // killed, serious, injured, then everyone else (Okabe-Ito colors, decision 17)
  { group: "killed", color: "#D55E00", size: 14, radius: [6, 10] },
  { group: "serious", color: "#E69F00", size: 11, radius: [4.5, 8] },
  { group: "injury", color: "#F0E442", size: 8, radius: [3, 6] },
] as const;
const OTHER_DOT = { color: "#56B4E9", size: 8, radius: [3, 6] };
// Only these two: the third measure means something different in each state (serious injuries vs all injured).
const MEASURE_WORDS = { crashes: "Crashes", deaths: "Deaths" } as const;
type Shown = keyof typeof MEASURE_WORDS;

// ---------- every state's small files ----------
type Meta = { years: number[]; preliminary_year: number; open_years?: number[] };
type Side = { us: UsState; meta: Meta; codes: Codes; byYear: Table; unfinished: number[] };
const data = (us: UsState, file: string) => `${us.dataDir}/${file}`;

async function loadSide(us: UsState): Promise<Side> {
  const [meta, byYear] = await Promise.all([loadJson<Meta>(data(us, "meta.json")), loadJson<Table>(data(us, "by_year.json"))]);
  // PennDOT's files hold number codes; MassDOT's hold the words themselves (see main.ts)
  const codes = us.key === "pa" ? await loadJson<Codes>(data(us, "codes.json"))
    : wordsAsCodes(await loadJson<Record<string, string[]>>(data(us, "labels.json")), await loadJson<Table>(data(us, "places.json")));
  return { us, meta, codes, byYear, unfinished: meta.open_years ?? [meta.preliminary_year] };
}
const SIDES = await Promise.all(Object.values(STATES).map(loadSide)).catch(cantStart);
const YEARS = sharedYears(...SIDES.map((s) => s.meta.years));
let state: State = parseState(location.search, YEARS, STATES.pa);
const shown = (): Shown => (state.show === "deaths" ? "deaths" : "crashes");

// ---------- state buttons: each state's own page, and this one ----------
for (const [name, short, href] of [["All states", "All", null], ...Object.values(STATES).map((us) => [us.name, us.key.toUpperCase(), `./?state=${us.key}`])] as [string, string, string | null][]) {
  const b = el("button", { type: "button", title: href ? `Show ${name}, with filters, charts and stories` : "Show all states" },
    el("span", { className: "long", textContent: name }), el("span", { className: "short", textContent: short }));
  b.setAttribute("aria-label", name);
  b.setAttribute("aria-pressed", String(!href));
  if (href) b.onclick = () => location.assign(href);
  $("state-switch").append(b);
}

// ---------- the map ----------
const map = new MapLibreMap({
  container: "map",
  style: "https://tiles.openfreemap.org/styles/dark",
  bounds: SIDES.reduce((box, { us }) => box.extend(us.bounds), new LngLatBounds()),
  fitBoundsOptions: { padding: innerWidth > 640 ? { left: 360, right: 60, top: 60, bottom: 30 } : 20 },
  hash: true,
});
plainMapIfDown(map);
map.addControl(new NavigationControl(), "top-right");

// ---------- hexagons: one layer per size, both states' totals in it ----------
type HexTotals = Map<string, { crashes: number; deaths: number }>;
const hexKey: Record<number, string> = {}; // what each size was last built for
const hexSums: Record<number, HexTotals> = {};
const hexBreaks: Record<number, number[]> = {};
const hexRes = () => Number(Object.entries(HEX_ZOOMS).find(([, [lo, hi]]) => map.getZoom() >= lo && map.getZoom() < hi)?.[0] ?? 0);

async function hexTotals(res: number, s: State): Promise<HexTotals> {
  const totals: HexTotals = new Map();
  const files = SIDES.flatMap((side) => yearRange(s).map((y) => loadOnce<Table>(data(side.us, `hex/r${res}/${y}.json`))));
  for (const t of await Promise.all(files)) {
    for (const [hex, c, d] of t.rows) {
      const sum = totals.get(hex as string) ?? { crashes: 0, deaths: 0 };
      sum.crashes += c as number; sum.deaths += d as number;
      totals.set(hex as string, sum);
    }
  }
  return totals;
}

const hexColors = (breaks: number[]) => HEX_COLORS.slice(HEX_COLORS.length - 1 - breaks.length);
function hexColor(m: Shown, breaks: number[]): ExpressionSpecification {
  const [first, ...rest] = hexColors(breaks);
  const step = breaks.length ? ["step", ["get", m], first, ...breaks.flatMap((b, i) => [b, rest[i]])] : first;
  return ["case", ["==", ["get", m], 0], "rgba(0,0,0,0)", step] as ExpressionSpecification;
}

// The panel fills in at once; the map's own layers wait until the background map has loaded.
const mapReady = map.once("load").then(() => {
  for (const [res, [lo, hi]] of Object.entries(HEX_ZOOMS)) {
    map.addSource(`hex${res}`, { type: "geojson", data: { type: "FeatureCollection", features: [] } });
    map.addLayer({ id: `hex${res}`, type: "fill", source: `hex${res}`, minzoom: lo, maxzoom: hi,
      paint: { "fill-opacity": HEX_OPACITY, "fill-outline-color": "rgba(0,0,0,0.35)" } });
  }
});

let hexRun = 0;
/** Builds the hexagon size for the current zoom (only that one, like main.ts), then colors it. */
async function updateHexes() {
  const res = hexRes();
  const key = `${state.from}-${state.to}`, run = ++hexRun;
  for (const other of Object.keys(hexKey).map(Number)) {
    // sizes built for other years are emptied, so zooming never shows old numbers under the new years
    if (other === res || hexKey[other] === key) continue;
    delete hexKey[other];
    map.getSource<GeoJSONSource>(`hex${other}`)!.setData({ type: "FeatureCollection", features: [] });
  }
  if (!res) return updateLegend();
  if (hexKey[res] !== key) {
    const totals = await hexTotals(res, state);
    if (run !== hexRun) return; // a newer change won
    map.getSource<GeoJSONSource>(`hex${res}`)!.setData({ type: "FeatureCollection", features: [...totals].map(([hex, t]) =>
      ({ type: "Feature", properties: t, geometry: { type: "Polygon", coordinates: [hexBoundary(hex, res)] } })) });
    hexKey[res] = key;
    hexSums[res] = totals;
  }
  // one color scale for both states, so a color means the same number in each
  hexBreaks[res] = colorBreaks([...hexSums[res].values()].map((t) => t[shown()]));
  map.setPaintProperty(`hex${res}`, "fill-color", hexColor(shown(), hexBreaks[res]));
  updateLegend();
}

// ---------- dots: one layer per state and year ----------
/** A dot style value by severity, with that state's rules (the first group a crash fits wins, as in main.ts). */
function bySeverity(us: UsState, values: (string | number)[], other: string | number): ExpressionSpecification {
  const pairs = DOTS.flatMap((d, i) => {
    const rule = us.severityGroups[d.group];
    // a shorter list stops early: the groups after it get `other`
    return rule && i < values.length ? [["in", ["get", rule.column ?? "severity"], ["literal", rule.values]], values[i]] : [];
  });
  return ["case", ...pairs, other] as unknown as ExpressionSpecification;
}
const dotLayers = new Map<string, { side: Side; year: number }>(); // layer id -> whose crashes, which year

function updateDots() {
  for (const [id, { year }] of dotLayers) {
    if (year >= state.from && year <= state.to) continue;
    map.removeLayer(id);
    map.removeSource(id);
    dotLayers.delete(id);
  }
  for (const side of SIDES) {
    for (const year of yearRange(state)) {
      const id = `dots-${side.us.key}${year}`;
      if (dotLayers.has(id)) continue;
      map.addSource(id, { type: "vector", url: `pmtiles://${new URL(fresh(`${side.us.tilesDir}/${year}.pmtiles`), document.baseURI).href}` });
      const style = (pick: (d: { color: string; radius: readonly number[] }) => string | number, other: string | number) =>
        bySeverity(side.us, DOTS.map(pick), other);
      map.addLayer({ id, type: "circle", source: id, "source-layer": "crashes", minzoom: DOT_ZOOM,
        layout: { "circle-sort-key": bySeverity(side.us, [2, 1, 0], 0) },
        paint: {
          "circle-color": style((d) => d.color, OTHER_DOT.color),
          "circle-radius": ["interpolate", ["linear"], ["zoom"],
            DOT_ZOOM, style((d) => d.radius[0], OTHER_DOT.radius[0]), 17, style((d) => d.radius[1], OTHER_DOT.radius[1])],
          "circle-opacity": bySeverity(side.us, [1, 1], 0.75),
          "circle-stroke-color": "#000", "circle-stroke-width": 0.85,
        } });
      dotLayers.set(id, { side, year });
    }
  }
}

// ---------- crash cards ----------
const popup = new Popup({ maxWidth: "300px" });
function showCards(features: MapGeoJSONFeature[], at: LngLat) {
  const fatal = (f: MapGeoJSONFeature) =>
    Number(dotLayers.get(f.layer.id)!.side.us.severityGroups.killed!.values.includes(f.properties.severity));
  const crashes = [...new Map(features.map((f) => [`${f.layer.id}:${f.properties.crn}`, f])).values()] // tiles can repeat one
    .sort((a, b) => fatal(b) - fatal(a)); // fatal crashes first, as in main.ts
  let index = 0;
  const render = () => {
    const f = crashes[index];
    const { side, year } = dotLayers.get(f.layer.id)!;
    const card = crashCard(side.codes, f.properties as CrashProps, year, side.unfinished, side.us.agency);
    const box = el("div", { className: "card" });
    if (crashes.length > 1) {
      const move = (step: number) => () => { index = (index + step + crashes.length) % crashes.length; render(); };
      const prev = el("button", { type: "button", textContent: "←", onclick: move(-1) });
      const next = el("button", { type: "button", textContent: "→", onclick: move(1) });
      prev.setAttribute("aria-label", "Previous crash");
      next.setAttribute("aria-label", "Next crash");
      box.append(el("nav", {}, prev, `${index + 1} of ${crashes.length} crashes here`, next));
    }
    box.append(el("div", { className: "card-badge", textContent: `${side.us.name}, ${year}` }), el("h3", { textContent: card.title }),
      ...card.lines.map((t, i) => el("p", { className: i === 0 ? "card-when" : "", textContent: t })),
      el("div", { className: "footer" }, ...card.footer.map((t) => el("div", { textContent: t }))));
    popup.setDOMContent(box);
  };
  render();
  popup.setLngLat(at).addTo(map);
}
const dotsNear = (x: number, y: number, slop: number) => map.getZoom() < DOT_ZOOM ? []
  : map.queryRenderedFeatures([[x - slop, y - slop], [x + slop, y + slop]], { layers: [...dotLayers.keys()] });
map.on("click", (e) => {
  const hits = dotsNear(e.point.x, e.point.y, 6);
  if (hits.length) showCards(hits, e.lngLat);
});
map.on("mousemove", (e) => { map.getCanvas().style.cursor = dotsNear(e.point.x, e.point.y, 0).length ? "pointer" : ""; });
// Keyboard, as in main.ts: with the map focused, Enter reads the crashes in the middle of the screen.
map.getCanvas().addEventListener("keydown", (e) => {
  if (e.key !== "Enter") return;
  const { x, y } = map.project(map.getCenter());
  const hits = dotsNear(x, y, 20);
  if (hits.length) showCards(hits, map.getCenter());
});

// ---------- the panel ----------
if (innerWidth <= 640) $<HTMLDetailsElement>("panel").open = false; // phones: start with the whole map visible
for (const id of ["from", "to"]) {
  const select = $<HTMLSelectElement>(id);
  for (const y of YEARS) {
    const open = SIDES.some((s) => s.unfinished.includes(y));
    select.append(el("option", { value: String(y), textContent: open ? `${y}*` : String(y) }));
  }
  select.onchange = () => {
    const from = Number($<HTMLSelectElement>("from").value), to = Number($<HTMLSelectElement>("to").value);
    setState({ from: Math.min(from, to), to: Math.max(from, to) });
  };
}
for (const m of Object.keys(MEASURE_WORDS) as Shown[]) {
  const b = el("button", { type: "button", textContent: MEASURE_WORDS[m], onclick: () => setState({ show: m }) });
  b.dataset.measure = m;
  $("show").append(b);
}

$("share-view").onclick = () => void shareView($("share-status"));

/** Each state's totals on its own row: never added together. */
function updateTotals() {
  $("totals").replaceChildren(...SIDES.map((side) => {
    const t = sumTable(side.byYear, state.from, state.to, []).get("");
    const open = side.unfinished.filter((y) => y >= state.from && y <= state.to);
    const note = !open.length ? "" : side.us.key === "pa" ? ` *${open[0]} is preliminary.`
      : ` *${yearsText({ from: open[0], to: open[open.length - 1] })} still being updated by ${side.us.agency}.`;
    const kpi = (value: number, label: string) => el("div", { className: "kpi-card" },
      el("div", { className: "kpi-value", textContent: fmt(value) }), el("div", { className: "kpi-label", textContent: label }));
    return el("div", {}, el("div", { className: "kpi-grid" }, kpi(t?.crashes ?? 0, "Crashes"), kpi(t?.deaths ?? 0, "Deaths")),
      el("div", { className: "kpi-note", textContent: `${side.us.name} (${side.us.agency}), ${yearsText(state)}.${note}` }));
  }));
}

function swatch(className: string, style: string) {
  const s = el("span", { className });
  s.setAttribute("style", style);
  return s;
}

function updateLegend() {
  if (map.getZoom() >= DOT_ZOOM) {
    const rows = [...DOTS.map((d) => ({ ...d, label: STATES.pa.severityGroups[d.group]!.label })),
      { ...OTHER_DOT, label: "No one hurt / unknown" }];
    $("legend").replaceChildren(el("div", { className: "legend-title", textContent: "Each dot is one crash. Click one (or press Enter) to read about it." }),
      ...rows.map((d) => el("div", { className: "legend-row" }, swatch("swatch dot", `background:${d.color};width:${d.size}px;height:${d.size}px`), d.label)));
    return;
  }
  const res = hexRes() || 5;
  const breaks = hexBreaks[res] ?? [];
  const colors = hexColors(breaks), labels = legendLabels(breaks);
  const bar = el("div", { className: "legend-bar" }, ...colors.map((color, i) =>
    Object.assign(el("span", { className: "legend-seg", title: labels[i] }), { style: `background:${color};opacity:${HEX_OPACITY_MAX}` })));
  bar.style.gridTemplateColumns = `repeat(${colors.length}, 1fr)`;
  $("legend").replaceChildren(
    el("div", { className: "legend-title", textContent: `${MEASURE_WORDS[shown()]} per hexagon (${HEX_AREA[res]}), ${yearsText(state)}` }),
    bar,
    el("div", { className: "legend-ticks" }, el("span", { textContent: labels[0] ?? "1" }),
      ...(labels.length > 1 ? [el("span", { textContent: labels[labels.length - 1] })] : [])),
    el("div", { className: "legend-hint", textContent: "Zoom in to see each crash." }));
}

function setState(change: Partial<State>) {
  state = { ...state, ...change };
  history.replaceState(null, "", `${location.pathname}${stateToSearch(state, YEARS, null)}${location.hash}`);
  render();
}

function render() {
  $<HTMLSelectElement>("from").value = String(state.from);
  $<HTMLSelectElement>("to").value = String(state.to);
  for (const b of $("show").querySelectorAll<HTMLButtonElement>("button")) b.setAttribute("aria-pressed", String(b.dataset.measure === shown()));
  updateTotals();
  void mapReady.then(() => { updateDots(); return refreshHexes(); });
}

const refreshHexes = () => updateHexes().then(() => { $("status").textContent = ""; },
  (err) => { $("status").textContent = `Couldn't load the map data: ${(err as Error).message}`; });
map.on("zoomend", () => void mapReady.then(refreshHexes));
render();
