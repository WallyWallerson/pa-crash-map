// The "all states" page (both.html), which the site opens on: every state in usStates.ts on one map. Map only:
// hexagons, crash dots and crash cards, with each state's totals kept apart. The only filter is "fatal crashes", because
// it means the same in every state (decision 93). The other filters, charts and stories stay on each state's own page.
// New York and California have no hexagons: their towns are shaded instead, on the same color scale (decisions 92 and 156). So are Colorado's, in years when
// too few of its crashes have a map point (decision 142). The map opens on the eastern states; a button jumps to the western ones. New Hampshire and Rhode Island
// only have their fatal crashes, as dots that also show zoomed out (`fatalOnly`). Hexagons stop at these borders
// and at the outer edge of the states, and stay whole between two states that both have them (decision 100).
//
// The states share the hexagon grid (hexgrid.ts), so their hexagons can sit on one map. A hexagon on a border that
// two states share adds up both states' crashes in it.
import { LngLatBounds, MapLibreMap, NavigationControl, Popup, setWorkerUrl, type ExpressionSpecification, type GeoJSONSource, type LngLat, type MapGeoJSONFeature } from "maplibre-gl";
import workerUrl from "maplibre-gl/dist/maplibre-gl-worker.mjs?url";
import "maplibre-gl/dist/maplibre-gl.css";
import { wordsAsCodes, type Codes } from "./card";
import { addStateBorders, DOT_ZOOM, DOTS, HEX_FADE_OUT, HEX_ZOOMS, dotLayer, dotLegend, hexColor, hexLayer, hexLegend, hexOpacity, hexShapes, hexSizeAt, hexSwapper, perHexagon, showCrashCards, statePicker, swatch, townName, unfinishedNote, type HexCuts } from "./look";
import { defaultState, parseState, stateToSearch, yearRange, type State } from "./state";
import { REGIONS } from "./outlines";
import { colorBreaks, noTotals, poorlyMapped, type Totals, type Table } from "./stats";
import { tileUrl } from "./tiles";
import { STATES, listName, sharedYears, type UsState } from "./usStates";
import { $, cantStart, el, fmt, fresh, loadJson, loadOnce, plainMapIfDown, shareView, yearsText } from "./ui";
import "./style.css";

setWorkerUrl(workerUrl);

// Only these two: injuries mean something different in each state. On this page "deaths" (its name in links) counts fatal
// CRASHES, not people: Connecticut and New York State only say whether a crash was fatal.
const MEASURE_WORDS = { crashes: "All crashes", deaths: "Fatal crashes" } as const;
const COLUMNS = { crashes: "crashes", deaths: "fatal_crashes" } as const; // their names in the data files
type Shown = keyof typeof MEASURE_WORDS;

// ---------- every state's small files ----------
type Meta = { years: number[]; preliminary_year: number; open_years?: number[] };
type Side = { us: UsState; meta: Meta; codes: Codes; byYear: Table; unfinished: number[] };
const data = (us: UsState, file: string) => `${us.dataDir}/${file}`;

async function loadSide(us: UsState): Promise<Side> {
  const [meta, byYear] = await Promise.all([loadJson<Meta>(data(us, "meta.json")), loadJson<Table>(data(us, "by_year.json"))]);
  // PennDOT's files hold number codes; MassDOT's hold the words themselves (see main.ts)
  const codes = us.key === "pa" ? await loadJson<Codes>(data(us, "codes.json"))
    : wordsAsCodes(await loadJson<Record<string, string[]>>(data(us, "labels.json")), us.mapOnly ? undefined : await loadJson<Table>(data(us, "places.json")));
  return { us, meta, codes, byYear, unfinished: meta.open_years ?? [meta.preliminary_year] };
}
const SIDES = await Promise.all(Object.values(STATES).map(loadSide)).catch(cantStart);
const YEARS = sharedYears(SIDES.map((s) => s.meta.years), 2);
const isWest = ({ us }: Side) => REGIONS.West.includes(us.key);
// It opens on years that every eastern state has, so at first a color never means "fewer years of data" there (decision 152).
const START = defaultState(sharedYears(SIDES.filter((s) => !isWest(s)).map((s) => s.meta.years)));
let state: State = parseState(location.search, YEARS, STATES.pa, START);
/** The chosen years that this state has data for. */
const yearsOf = (side: Side) => yearRange(state).filter((y) => side.meta.years.includes(y));
/** States that are colored by town, always or in some years, and whether this one is in the chosen years. */
const TOWN_SIDES = SIDES.filter(({ us }) => us.towns || us.mapGaps);
const inTowns = (side: Side) => !!side.us.towns || (!!side.us.mapGaps && poorlyMapped(side.byYear, yearsOf(side)));
const townLayer = (side: Side) => `towns-${side.us.key}`;
const FATAL_ONLY = SIDES.filter((s) => s.us.fatalOnly).map((s) => s.us.name).join(" and ");
const shown = (): Shown => (state.show === "deaths" ? "deaths" : "crashes");

statePicker(null);

// ---------- the map ----------
// It opens on the eastern states. The western ones are far away, so a button jumps to them and back.
const boxOf = (sides: Side[]) => sides.reduce((box, { us }) => box.extend(us.bounds), new LngLatBounds());
const EAST = boxOf(SIDES.filter((s) => !isWest(s))), WEST = boxOf(SIDES.filter(isWest));
const FIT = { padding: innerWidth > 640 ? { left: 360, right: 60, top: 60, bottom: 30 } : 20 };
const map = new MapLibreMap({
  container: "map",
  style: "https://tiles.openfreemap.org/styles/dark",
  bounds: EAST,
  fitBoundsOptions: FIT,
  hash: true,
});
plainMapIfDown(map);
map.addControl(new NavigationControl(), "top-right");
const inWest = () => map.getCenter().lng < -102; // the West region's eastern edge (Colorado, New Mexico)
const jump = el("button", { type: "button", className: "about-button glass pill", onclick: () => map.fitBounds(inWest() ? EAST : WEST, FIT) });
$("state-picker").style.cssText = "display: flex; gap: 8px";
const nameJump = () => { jump.textContent = inWest() ? "Eastern states" : "Western states"; };
nameJump();
map.on("moveend", nameJump);
$("state-picker").append(jump);

// ---------- hexagons: one layer per size, every state's totals in it ----------
type HexTotals = Map<string, Totals>;
const hexKey: Record<number, string> = {}; // what each size was last built for
const hexSums: Record<number, HexTotals> = {};
const hexBreaks: Record<number, number[]> = {};
const hexRes = () => hexSizeAt(map.getZoom());
const hexes = hexSwapper(map, (res) => { if (res) colorTowns(res); updateLegend(); });

async function hexTotals(res: number): Promise<HexTotals> {
  const totals: HexTotals = new Map();
  const files = SIDES.filter((side) => !side.us.mapOnly && !inTowns(side)).flatMap((side) => yearsOf(side).map((y) => loadOnce<Table>(data(side.us, `hex/r${res}/${y}.json`))));
  for (const t of await Promise.all(files)) {
    const [crashes, fatal] = [t.columns.indexOf(COLUMNS.crashes), t.columns.indexOf(COLUMNS.deaths)];
    for (const row of t.rows) {
      const sum = totals.get(row[0] as string) ?? noTotals();
      sum.crashes += row[crashes] as number; sum.deaths += row[fatal] as number;
      totals.set(row[0] as string, sum);
    }
  }
  return totals;
}

// The panel fills in at once; the map's own layers wait until the background map has loaded.
const mapReady = map.once("load").then(() => {
  for (const res of Object.keys(HEX_ZOOMS)) {
    map.addSource(`hex${res}`, { type: "geojson", data: { type: "FeatureCollection", features: [] } });
    map.addLayer(hexLayer(`hex${res}`));
  }
  addStateBorders(map);
});

/** A town's color: the crashes one hexagon would hold if the town's crashes were spread evenly over it.
 *  So a color means the same number of crashes per area in a town and in a hexagon. */
function colorTowns(res: number) {
  for (const side of TOWN_SIDES) {
    const id = townLayer(side);
    if (!inTowns(side)) {
      if (map.getLayer(id)) map.setPaintProperty(id, "fill-color", "rgba(0,0,0,0)");
      continue;
    }
    if (!map.getLayer(id)) { // downloaded only when it's needed
      map.addSource(id, { type: "geojson", data: new URL(fresh(data(side.us, "towns.geojson")), document.baseURI).href });
      map.addLayer({ id, type: "fill", source: id, maxzoom: HEX_FADE_OUT,
        paint: { "fill-opacity": hexOpacity(), "fill-outline-color": "rgba(0,0,0,0.35)" } }, "hex5"); // under the hexagons, borders and dots
    }
    const counts = yearsOf(side).map((y) => ["get", `${shown() === "deaths" ? "f" : "c"}${y}`] as ExpressionSpecification);
    map.setPaintProperty(id, "fill-color", hexColor(["*", ["+", 0, ...counts], perHexagon(res)] as ExpressionSpecification, hexBreaks[res]));
  }
}

let hexRun = 0;
/** Builds the hexagon size for the current zoom (only that one, like main.ts), then colors it. */
async function updateHexes() {
  const res = hexRes();
  const key = `${state.from}-${state.to}`, run = ++hexRun;
  for (const other of Object.keys(hexKey).map(Number)) {
    // sizes built for other years are emptied, so zooming never shows old numbers under the new years
    // (the one on screen stays until the new one is ready, so the map never goes blank)
    if (other === res || other === hexes.shown() || hexKey[other] === key) continue;
    delete hexKey[other];
    map.getSource<GeoJSONSource>(`hex${other}`)!.setData({ type: "FeatureCollection", features: [] });
  }
  if (!res) return updateLegend();
  if (hexKey[res] !== key) {
    let totals: HexTotals, cuts: HexCuts;
    try {
      [totals, cuts] = await Promise.all([hexTotals(res), loadOnce<HexCuts>(`data/hexcuts_all/r${res}.json`)]);
    } catch (err) {
      // the download failed: rather no colors than old years' colors next to the new years' totals (as in main.ts)
      if (run === hexRun && hexKey[hexes.shown()] !== key) {
        hexes.showOnly(0);
        for (const id of TOWN_SIDES.map(townLayer)) if (map.getLayer(id)) map.setPaintProperty(id, "fill-color", "rgba(0,0,0,0)");
      }
      updateLegend();
      throw err;
    }
    if (run !== hexRun) return; // a newer change won
    map.getSource<GeoJSONSource>(`hex${res}`)!.setData(hexShapes(res, totals, cuts));
    hexKey[res] = key;
    hexSums[res] = totals;
  }
  // one color scale for every state, so a color means the same number in each
  hexBreaks[res] = colorBreaks([...hexSums[res].values()].map((t) => t[shown()]));
  map.setPaintProperty(`hex${res}`, "fill-color", hexColor(shown(), hexBreaks[res]));
  // swap only if the zoom still wants this size (it may have moved on while the data loaded)
  if (hexRes() === res) hexes.showOnly(res);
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
    for (const year of yearsOf(side)) {
      const id = `dots-${side.us.key}${year}`;
      if (!dotLayers.has(id)) {
        map.addSource(id, { type: "vector", url: tileUrl(`${side.us.tilesDir}/${year}.pmtiles`) });
        map.addLayer(dotLayer(side.us, id));
        dotLayers.set(id, { side, year });
      }
      map.setFilter(id, shown() === "deaths" ? ["in", ["get", "severity"], ["literal", side.us.severityGroups.killed!.values]] : null);
    }
  }
}

// ---------- crash cards ----------
const popup = new Popup({ maxWidth: "300px" });
const showCards = (features: MapGeoJSONFeature[], at: LngLat) => showCrashCards(map, popup, features, at,
  (f) => { const { side, year } = dotLayers.get(f.layer.id)!; return { us: side.us, codes: side.codes, year, unfinished: side.unfinished }; },
  ({ us, year }) => `${us.name}, ${year}`);
const dotsNear = (x: number, y: number, slop: number) => map.queryRenderedFeatures([[x - slop, y - slop], [x + slop, y + slop]], { layers: [...dotLayers.keys()] });
map.on("click", (e) => {
  const hits = dotsNear(e.point.x, e.point.y, 6);
  if (hits.length) return showCards(hits, e.lngLat);
  // a town: its real numbers, because its color is a calculated one
  const top = map.getZoom() < DOT_ZOOM ? map.queryRenderedFeatures(e.point, { layers: [...TOWN_SIDES.filter(inTowns).map(townLayer), ...Object.keys(HEX_ZOOMS).map((r) => `hex${r}`)].filter((id) => map.getLayer(id)) })[0] : undefined;
  const side = TOWN_SIDES.find((t) => townLayer(t) === top?.layer.id);
  if (!side || !top) return;
  const years = yearsOf(side), sum = (letter: string) => years.reduce((n, y) => n + (top.properties[`${letter}${y}`] as number), 0);
  popup.setDOMContent(el("div", { className: "card" }, el("h3", { textContent: townName(top.properties) }),
    el("p", { textContent: years.length ? `${yearsText({ from: years[0], to: years[years.length - 1] })}: ${fmt(sum("c"))} crashes, ${fmt(sum("f"))} of them fatal (${side.us.agency}).`
      : `${side.us.name} has no data for these years.` }),
    ...(side.us.undercount ? [el("p", { textContent: side.us.undercount })] : []))).setLngLat(e.lngLat).addTo(map);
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

/** Each state's totals on its own row: never added together. Under it, what is different about these years. */
function updateTotals() {
  const cell = (side: Side, m: Shown) => {
    const { columns, rows } = side.byYear, years = yearsOf(side), column = columns.indexOf(COLUMNS[m]);
    if (column < 0) return el("td", { className: "muted", textContent: "not published" }); // never 0: there are crashes, but no numbers
    return el("td", { textContent: years.length ? fmt(rows.filter((r) => years.includes(r[0] as number)).reduce((n, r) => n + (r[column] as number), 0)) : "no data" });
  };
  const notes = SIDES.map((side) => {
    const years = yearsOf(side), all = side.meta.years;
    const missing = years.length === yearRange(state).length ? ""
      : ` ${side.us.name} only has ${yearsText({ from: all[0], to: all[all.length - 1] })}${years.length ? ", so it counts fewer years here" : ""}.`;
    const open = unfinishedNote(side.us, side.unfinished, state);
    return missing + (open && ` ${side.us.name}:${open}`) + (side.us.undercount ? ` ${side.us.undercount}` : "");
  }).join("").trim();
  $("totals").replaceChildren(
    el("table", { className: "compare" },
      el("thead", {}, el("tr", {}, el("th", { textContent: yearsText(state) }), el("th", { scope: "col", textContent: "Crashes" }), el("th", { scope: "col", textContent: "Fatal" }))),
      el("tbody", {}, ...SIDES.map((side) => el("tr", {}, el("th", { scope: "row", textContent: listName(side.us) }), cell(side, "crashes"), cell(side, "deaths"))))),
    ...(notes ? [el("div", { className: "kpi-note", textContent: notes })] : []));
}

function updateLegend() {
  const hint = (text: string) => el("div", { className: "legend-hint", textContent: text });
  if (map.getZoom() >= DOT_ZOOM) return $("legend").replaceChildren(...dotLegend(STATES.pa), // Pennsylvania has every dot color
    hint("In New York, only crashes in New York City and fatal crashes have dots. The state doesn't publish where the others happened. " +
      `In ${FATAL_ONLY}, only fatal crashes have dots. The other crashes there aren't published. ` +
      TOWN_SIDES.filter((side) => side.us.mapGaps && inTowns(side)).map((side) => side.us.mapGaps).join(" ")));
  const res = hexes.shown() || hexRes() || 5;
  const gaps = TOWN_SIDES.filter((side) => side.us.mapGaps && inTowns(side)).map((side) => ` ${side.us.name} is colored by town too in these years, because too few of its crashes have a map point.`);
  $("legend").replaceChildren(
    ...hexLegend(MEASURE_WORDS[shown()], res, hexBreaks[res] ?? [], yearsText(state)),
    el("div", { className: "legend-row" }, swatch("swatch dot", `background:${DOTS.killed.color};width:8px;height:8px`),
      `${FATAL_ONLY}: each dot is one fatal crash. Other crashes: not published.`),
    hint("Zoom in to see each crash. New York is colored by town, because the state only publishes each crash's town: the color " +
      "is what a hexagon would show if the town's crashes were spread evenly. Click a town for its numbers." + gaps.join("")));
}

function setState(change: Partial<State>) {
  state = { ...state, ...change };
  history.replaceState(null, "", `${location.pathname}${stateToSearch(state, YEARS, null, START)}${location.hash}`);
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
// Crossing into another hexagon size while zooming: build that size now, not when the zoom ends.
let lastRes = hexRes();
map.on("zoom", () => {
  if (hexRes() === lastRes) return;
  lastRes = hexRes();
  void mapReady.then(refreshHexes);
});
map.on("zoomend", () => void mapReady.then(refreshHexes)); // the legend, and another try if a download failed
render();
