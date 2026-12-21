// The "all states" page (both.html), which the site opens on: every state in usStates.ts on one map. Map only:
// hexagons, crash dots and crash cards, with each state's totals kept apart. Filters, charts and stories stay on each
// state's own page, because the states record crashes differently (usStates.ts).
//
// The states share the hexagon grid (hexgrid.ts), so their hexagons can sit on one map. A hexagon on a border that
// two states share adds up both states' crashes in it.
import { LngLatBounds, MapLibreMap, NavigationControl, Popup, addProtocol, setWorkerUrl, type GeoJSONSource, type LngLat, type MapGeoJSONFeature } from "maplibre-gl";
import workerUrl from "maplibre-gl/dist/maplibre-gl-worker.mjs?url";
import "maplibre-gl/dist/maplibre-gl.css";
import { Protocol } from "pmtiles";
import { wordsAsCodes, type Codes } from "./card";
import { DOT_ZOOM, HEX_ZOOMS, dotLayer, dotLegend, hexColor, hexLegend, hexOpacity, hexShapes, hexSizeAt, showCrashCards, stateButtons, unfinishedNote } from "./look";
import { parseState, stateToSearch, yearRange, type State } from "./state";
import { colorBreaks, noTotals, sumTable, type Totals, type Table } from "./stats";
import { STATES, sharedYears, type UsState } from "./usStates";
import { $, cantStart, el, fmt, fresh, loadJson, loadOnce, plainMapIfDown, shareView, yearsText } from "./ui";
import "./style.css";

addProtocol("pmtiles", new Protocol().tile);
setWorkerUrl(workerUrl);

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

stateButtons(null);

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
type HexTotals = Map<string, Totals>;
const hexKey: Record<number, string> = {}; // what each size was last built for
const hexSums: Record<number, HexTotals> = {};
const hexBreaks: Record<number, number[]> = {};
const hexRes = () => hexSizeAt(map.getZoom());

async function hexTotals(res: number, s: State): Promise<HexTotals> {
  const totals: HexTotals = new Map();
  const files = SIDES.flatMap((side) => yearRange(s).map((y) => loadOnce<Table>(data(side.us, `hex/r${res}/${y}.json`))));
  for (const t of await Promise.all(files)) {
    for (const [hex, c, d] of t.rows) {
      const sum = totals.get(hex as string) ?? noTotals();
      sum.crashes += c as number; sum.deaths += d as number;
      totals.set(hex as string, sum);
    }
  }
  return totals;
}

// The panel fills in at once; the map's own layers wait until the background map has loaded.
const mapReady = map.once("load").then(() => {
  for (const [res, [lo, hi]] of Object.entries(HEX_ZOOMS)) {
    map.addSource(`hex${res}`, { type: "geojson", data: { type: "FeatureCollection", features: [] } });
    map.addLayer({ id: `hex${res}`, type: "fill", source: `hex${res}`, minzoom: lo, maxzoom: hi,
      paint: { "fill-opacity": hexOpacity(), "fill-outline-color": "rgba(0,0,0,0.35)" } });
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
    map.getSource<GeoJSONSource>(`hex${res}`)!.setData(hexShapes(res, totals));
    hexKey[res] = key;
    hexSums[res] = totals;
  }
  // one color scale for both states, so a color means the same number in each
  hexBreaks[res] = colorBreaks([...hexSums[res].values()].map((t) => t[shown()]));
  map.setPaintProperty(`hex${res}`, "fill-color", hexColor(shown(), hexBreaks[res]));
  updateLegend();
}

// ---------- dots: one layer per state and year ----------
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
      map.addLayer(dotLayer(side.us, id));
      dotLayers.set(id, { side, year });
    }
  }
}

// ---------- crash cards ----------
const popup = new Popup({ maxWidth: "300px" });
const showCards = (features: MapGeoJSONFeature[], at: LngLat) => showCrashCards(map, popup, features, at,
  (f) => { const { side, year } = dotLayers.get(f.layer.id)!; return { us: side.us, codes: side.codes, year, unfinished: side.unfinished }; },
  ({ us, year }) => `${us.name}, ${year}`);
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
    const kpi = (value: number, label: string) => el("div", { className: "kpi-card" },
      el("div", { className: "kpi-value", textContent: fmt(value) }), el("div", { className: "kpi-label", textContent: label }));
    return el("div", {}, el("div", { className: "kpi-grid" }, kpi(t?.crashes ?? 0, "Crashes"), kpi(t?.deaths ?? 0, "Deaths")),
      el("div", { className: "kpi-note", textContent: `${side.us.name} (${side.us.agency}), ${yearsText(state)}.${unfinishedNote(side.us, side.unfinished, state)}` }));
  }));
}

function updateLegend() {
  if (map.getZoom() >= DOT_ZOOM) return $("legend").replaceChildren(...dotLegend(STATES.pa)); // Pennsylvania has every dot color
  const res = hexRes() || 5;
  $("legend").replaceChildren(
    ...hexLegend(MEASURE_WORDS[shown()], res, hexBreaks[res] ?? [], yearsText(state)),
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
  (err) => { $("status").textContent = `Couldn't load the map data: ${(err as Error).message}`; })
  .finally(() => { $("loading").hidden = true; });
map.on("zoomend", () => void mapReady.then(refreshHexes));
render();
