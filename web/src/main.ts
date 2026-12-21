// Keystone Crash Map: the map page. Reads the files the Python pipeline made (web/public/data and /tiles) for ONE
// state, Pennsylvania or Massachusetts (usStates.ts says which, from the address).
import {
  GeolocateControl, MapLibreMap, NavigationControl, Popup, addProtocol, setWorkerUrl,
  type ExpressionSpecification, type FilterSpecification, type GeoJSONSource, type IControl, type LngLat,
  type MapGeoJSONFeature, type PaddingOptions,
} from "maplibre-gl";
// MapLibre unpacks tiles in a background "worker". Vite repackages libraries while developing, which hides
// that file from MapLibre, so we tell it where the file is ("?url" = give me its web address).
import workerUrl from "maplibre-gl/dist/maplibre-gl-worker.mjs?url";
import "maplibre-gl/dist/maplibre-gl.css";
import { Protocol } from "pmtiles";
import { findAddress } from "./address";
import { hexBoundary } from "./hexgrid";
import { NEAR_MILES, circle, nearestSpot, withinSql } from "./near";
import { crashCard, matchingStories, wordsAsCodes, type Codes, type CrashProps, type Story } from "./card";
import { SPOT_MILES } from "./change";
import { hourName } from "./charts";
import { HOTSPOT_LAYERS, addHotspotLayers, setHotspotTheme, spotCard, spotPlace, type Hotspots, type Spot } from "./hotspots";
import { downloadCsv, initInsights } from "./insights";
import {
  CODE_FILTERS, FLAG_GROUPS, MEASURE_ONE, isFiltered, parseState, stateToSearch, whereSql, yearRange, type Measure, type SeverityGroup, type State,
} from "./state";
import { STATES, US, inState, measureSql } from "./usStates";
import { colorBreaks, findPlace, legendLabels, sumTable, type Table } from "./stats";
import { $, cantStart, el, fmt, fresh, loadJson, loadOnce, plainMapIfDown, query, shareView, yearsText } from "./ui";
import "./style.css";

// A page opened before a new deploy asks for code files the deploy replaced ("Failed to fetch dynamically imported
// module"), say when a tour first starts the filter engine. Reload to get the new files; at most once a minute, so a
// real outage shows its error instead of reloading forever.
window.addEventListener("vite:preloadError", (e) => {
  if (Date.now() - Number(sessionStorage.getItem("reloadedAt")) < 60_000) return;
  sessionStorage.setItem("reloadedAt", String(Date.now()));
  e.preventDefault();
  location.reload();
});

// Lets MapLibre read our .pmtiles files (it asks for small parts of the file, not the whole thing).
addProtocol("pmtiles", new Protocol().tile);
setWorkerUrl(workerUrl);

const DOT_ZOOM = 13; // dots from here (Stage 4 tiles start at zoom 13); hexagons below
// Each hexagon size covers a range of zoom levels: big ones zoomed out, small ones zoomed in.
// The smallest size stays half a zoom step past DOT_ZOOM, fading out over the dots, so there's never an empty map.
const HEX_FADE_OUT = DOT_ZOOM + 0.5;
const HEX_ZOOMS: Record<number, [number, number]> = { 5: [0, 8], 6: [8, 10.5], 7: [10.5, HEX_FADE_OUT] };
const HEX_SIZES: Record<number, string> = { 5: "about 250 km²", 6: "about 36 km²", 7: "about 5 km²" };
const BASEMAPS = { dark: "https://tiles.openfreemap.org/styles/dark", light: "https://tiles.openfreemap.org/styles/positron" };
// Hexagon colors: "magma", a color scale that still reads in order for color-blind people.
const HEX_COLORS = ["#3b0f70", "#8c2981", "#de4968", "#fe9f6d", "#fcfdbf"];
// Hexagons fade as you zoom in, so streets and town names show more and more, but stay easy to see until the
// crash dots appear at DOT_ZOOM; then they fade out over the dots (decision 67). The legend shows the
// zoomed-out strength, so its colors stay easy to read.
const HEX_OPACITY_MAX = 0.8;
/** The hexagon strength by zoom, times k (0 to 1), which fades a size in or out when the sizes swap. */
const hexOpacity = (k: number): ExpressionSpecification => ["interpolate", ["linear"], ["zoom"],
  6, HEX_OPACITY_MAX * k, 12, 0.45 * k, DOT_ZOOM, 0.35 * k, HEX_FADE_OUT, 0];
const HEX_SWAP_MS = 350; // how long one size takes to fade into the next (decision 69)
// Dot colors: Okabe-Ito, made to be told apart by color-blind people; size also shows severity (decision 17).
// Massachusetts has no "serious injury" level (usStates.ts), so its dots and legend skip that color.
const DOT_STYLE: Partial<Record<SeverityGroup, { color: string; size: number; radius: [number, number] }>> = {
  killed: { color: "#D55E00", size: 14, radius: [6, 10] },
  serious: { color: "#E69F00", size: 11, radius: [4.5, 8] },
  injury: { color: "#F0E442", size: 8, radius: [3, 6] },
};
const OTHER_DOT = { color: "#56B4E9", size: 8, radius: [3, 6] as [number, number] };
const DOT_LEGEND = [
  ...(["killed", "serious", "injury"] as const).filter((g) => US.severityGroups[g])
    .map((g) => ({ label: US.severityGroups[g]!.label, ...DOT_STYLE[g]! })),
  { label: "No one hurt / unknown", ...OTHER_DOT },
];
const MEASURE_WORDS: Record<Measure, string> = { crashes: "Crashes", deaths: "Deaths", serious_injuries: "Serious injuries", injuries: "People injured" };
/** "1 death", "12 deaths". */
const counted = (n: number, m: Measure) => `${fmt(n)} ${n === 1 ? MEASURE_ONE[m] : MEASURE_WORDS[m].toLowerCase()}`;
const INJURY = US.measures[2]; // this state's injury measure
const killedValues = US.severityGroups.killed?.values ?? [];

// open_years: Massachusetts has several years MassDOT is still updating; Pennsylvania only the newest one.
type Meta = { years: number[]; preliminary_year: number; open_years?: number[]; newest_year_share?: number; built: string };
type HexTotals = Map<string, Record<Measure, number>>;
const data = (file: string) => `${US.dataDir}/${file}`;

const NO_SPOTS: Hotspots = { from: 0, to: 0, all_from: 0, radius_m: 0, spots: [] };
const [meta, codes, byYear, places, hotspots, stories, miles] = await Promise.all([
  loadJson<Meta>(data("meta.json")),
  // PennDOT's files hold number codes (codes.json turns them into words); MassDOT's hold the words themselves
  US.key === "pa" ? loadJson<Codes>(data("codes.json")) : loadJson<Record<string, string[]>>(data("labels.json")),
  loadJson<Table>(data("by_year.json")), loadJson<Table & { population_years?: number[] }>(data("places.json")),
  US.hotspots ? loadJson<Hotspots>(data("hotspots.json")) : NO_SPOTS, // a state without hot spots yet shows none
  loadOnce<Story[]>(data("tours.json")), // small; the Stories tab reads the same copy
  US.miles ? loadJson<Table>(data("miles.json")) : { columns: [], rows: [] }, // miles driven by county, for crash rates (Stage 11)
]).then(([m, c, y, p, h, st, mi]) =>
  [m, US.key === "pa" ? c as Codes : wordsAsCodes(c as Record<string, string[]>, p), y, p, h, st, mi] as const).catch(cantStart);
const unfinished = meta.open_years ?? [meta.preliminary_year]; // years still getting reports
let state = parseState(location.search, meta.years);

// ---------- which state: always visible, never mixed (Stage MA-4) ----------
for (const node of document.querySelectorAll<HTMLElement>("[data-us]")) node.hidden = node.dataset.us !== US.key;
const brand = $("brand").textContent ?? "";
document.title = `${brand}: every reported crash in ${US.name}`;
$("map").setAttribute("aria-label", `Map of ${US.name} crashes`);
$("panel").querySelector("h2")!.textContent = `Explore ${US.name}`;
{ // every state on one map, map only (both.html)
  const b = el("button", { type: "button", title: "Show all states on one map",
    onclick: () => location.assign(`${location.pathname.replace(/[^/]*$/, "")}both.html`) },
  el("span", { className: "long", textContent: "All states" }), el("span", { className: "short", textContent: "All" }));
  b.setAttribute("aria-label", "All states");
  b.setAttribute("aria-pressed", "false");
  $("state-switch").append(b);
}
for (const us of Object.values(STATES)) {
  const b = el("button", { type: "button", title: `Show ${us.name} crashes` },
    el("span", { className: "long", textContent: us.name }), el("span", { className: "short", textContent: us.key.toUpperCase() }));
  b.setAttribute("aria-label", us.name);
  b.setAttribute("aria-pressed", String(us.key === US.key));
  // a fresh page for the other state: no filters, years or map position carried over (they mean different things)
  b.onclick = () => { if (us.key !== US.key) location.assign(`${location.pathname}?state=${us.key}`); };
  $("state-switch").append(b);
}

// ---------- the map ----------
const map = new MapLibreMap({
  container: "map",
  style: BASEMAPS.dark,
  bounds: US.bounds,
  fitBoundsOptions: { padding: innerWidth > 640 ? { left: 360, right: 60, top: 60, bottom: 30 } : 20 }, // beside the panel
  hash: true, // the address bar remembers where you are, so links and reloads keep the view
});
plainMapIfDown(map);
map.addControl(new NavigationControl(), "top-right");
// "Near me" (decision 24): the browser asks permission; the location never leaves the device.
map.addControl(new GeolocateControl({ positionOptions: { enableHighAccuracy: false } }), "top-right");

/** A light/dark button in the same column as MapLibre's buttons (decision 34). */
const SUN_SVG = `<svg viewBox="0 0 20 20" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" aria-hidden="true"><circle cx="10" cy="10" r="3.5"/><path d="M10 2.5v2M10 15.5v2M2.5 10h2M15.5 10h2M4.7 4.7l1.4 1.4M13.9 13.9l1.4 1.4M15.3 4.7l-1.4 1.4M6.1 13.9l-1.4 1.4"/></svg>`;
const MOON_SVG = `<svg viewBox="0 0 20 20" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M16.2 12.6A6.5 6.5 0 0 1 7.4 3.8a6.5 6.5 0 1 0 8.8 8.8Z"/></svg>`;
let themeButton: HTMLButtonElement | null = null;
class ThemeToggle implements IControl {
  onAdd() {
    const button = el("button", { type: "button", className: "theme-toggle", title: "Switch between light and dark map" });
    button.setAttribute("aria-label", "Switch between light and dark map");
    button.innerHTML = SUN_SVG;
    button.onclick = () => setLight(!isLight());
    themeButton = button;
    return el("div", { className: "maplibregl-ctrl maplibregl-ctrl-group" }, button);
  }
  onRemove() { themeButton = null; }
}
map.addControl(new ThemeToggle(), "top-right");

const ourSource = (id: string) => id.startsWith("hex") || id.startsWith("dots") || id === "place" || id === "hotspots" || id === "near" || id === "spot";
function setLight(light: boolean) {
  document.documentElement.classList.toggle("light", light);
  if (themeButton) themeButton.innerHTML = light ? MOON_SVG : SUN_SVG;
  // Swap the background map but keep our hexagons and dots on top.
  map.setStyle(light ? BASEMAPS.light : BASEMAPS.dark, {
    transformStyle: (prev, next) => prev ? {
      ...next,
      sources: { ...next.sources, ...Object.fromEntries(Object.entries(prev.sources).filter(([id]) => ourSource(id))) },
      layers: [...next.layers, ...prev.layers.filter((l) => "source" in l && ourSource(l.source as string))],
    } : next,
  });
}

// ---------- hexagons ----------
/** Adds up each hexagon's crashes, deaths and injuries (serious ones in PA) over the chosen years (and filters). */
async function hexTotals(res: number, s: State): Promise<HexTotals> {
  const totals: HexTotals = new Map();
  const add = (hex: string, crashes: number, deaths: number, injured: number) => {
    const t = totals.get(hex) ?? { crashes: 0, deaths: 0, serious_injuries: 0, injuries: 0 };
    t.crashes += crashes; t.deaths += deaths; t[INJURY] += injured;
    totals.set(hex, t);
  };
  if (isFiltered(s)) {
    const rows = await query(yearRange(s), `select r${res} as hex, ${measureSql()}
      from crashes where r${res} is not null and ${whereSql(s)} group by 1`);
    for (const r of rows) add(r.hex as string, r.crashes as number, r.deaths as number, r[INJURY] as number);
  } else {
    // No filters: the small ready-made files from Stage 3 are much faster than asking DuckDB.
    // Each file is downloaded once (all 60 together are about 6.6 MB), so going back to some years is instant.
    for (const t of await Promise.all(yearRange(s).map((y) => loadOnce<Table>(data(`hex/r${res}/${y}.json`))))) {
      for (const [hex, c, d, sv] of t.rows) add(hex as string, c as number, d as number, sv as number);
    }
  }
  return totals;
}

function hexShapes(res: number, totals: HexTotals): GeoJSON.FeatureCollection {
  return {
    type: "FeatureCollection",
    features: [...totals].map(([hex, t]) => {
      return { type: "Feature", properties: t, geometry: { type: "Polygon", coordinates: [hexBoundary(hex, res)] } };
    }),
  };
}

const hexBreaks: Record<number, number[]> = {};
/** The colors in use, one more than there are breaks. Busiest = brightest on the dark map, darkest on the light one. */
const isLight = () => document.documentElement.classList.contains("light");
const hexColorsFor = (breaks: number[]) => {
  const colors = isLight() ? [...HEX_COLORS].reverse() : HEX_COLORS;
  return colors.slice(colors.length - 1 - breaks.length);
};

function hexColor(measure: Measure, breaks: number[]): ExpressionSpecification {
  const [first, ...rest] = hexColorsFor(breaks);
  const step = breaks.length ? ["step", ["get", measure], first, ...breaks.flatMap((b, i) => [b, rest[i]])] : first;
  return ["case", ["==", ["get", measure], 0], "rgba(0,0,0,0)", step] as ExpressionSpecification;
}

/** The hexagon size for the current zoom (5, 6 or 7), or 0 when zoomed in far enough for dots. */
const hexRes = () => Number(Object.entries(HEX_ZOOMS).find(([, [lo, hi]]) => map.getZoom() >= lo && map.getZoom() < hi)?.[0] ?? 0);
const hexData: Record<number, { key: string; totals: HexTotals }> = {}; // what each size was last built for
const hexBuild: Record<number, number> = {}; // counts builds per size, so a slow old build can't overwrite a newer one
let shownRes = 0; // the hexagon size on screen (0 = none yet)

let fadeFrame = 0;
/** Shows one hexagon size and hides the others. A size is only shown once its data is ready, so while the next
 *  size downloads and builds, the old one stays on screen instead of leaving the map empty (decision 68).
 *  A new size fades in while the old one fades out (decision 69), unless the visitor asked for less motion. */
function showOnly(res: number) {
  const from = shownRes;
  shownRes = res;
  cancelAnimationFrame(fadeFrame);
  const has = (r: number) => r > 0 && !!map.getLayer(`hex${r}`);
  const fade = (r: number, k: number) => map.setPaintProperty(`hex${r}`, "fill-opacity", hexOpacity(k));
  const show = (r: number, on: boolean) => map.setLayoutProperty(`hex${r}`, "visibility", on ? "visible" : "none");
  for (const r of Object.keys(HEX_ZOOMS).map(Number)) {
    if (has(r) && r !== res && r !== from) show(r, false);
  }
  if (!has(res)) {
    if (has(from)) show(from, false);
    return;
  }
  show(res, true);
  if (from === res || matchMedia("(prefers-reduced-motion: reduce)").matches) {
    fade(res, 1);
    if (from !== res && has(from)) show(from, false);
    return;
  }
  const start = performance.now();
  const step = (now: number) => {
    const t = Math.min(1, (now - start) / HEX_SWAP_MS);
    fade(res, t);
    if (has(from)) fade(from, 1 - t);
    if (t < 1) fadeFrame = requestAnimationFrame(step);
    else if (has(from)) show(from, false);
  };
  step(start);
}

/** The lowest of these layers on the map (to put a new layer under all of them), or undefined for the top. */
function lowestOf(ids: string[]) {
  const order = map.getStyle().layers.map((l) => l.id);
  return ids.filter((id) => map.getLayer(id)).sort((x, y) => order.indexOf(x) - order.indexOf(y))[0];
}

/** Only the hexagon size for the current zoom is downloaded and built (Stage 7 speed-up): the other sizes wait
 *  until you zoom to them. Each size is kept until the years or filters change. */
async function updateHexes(s: State, isCurrent: () => boolean) {
  const res = hexRes();
  const key = `${s.from}-${s.to}-${whereSql(s)}`;
  for (const other of Object.keys(HEX_ZOOMS).map(Number)) {
    // hidden sizes built for older settings are emptied, so they're rebuilt before they're shown again;
    // the size on screen keeps its old numbers until the new ones are ready, so the map never goes blank
    if (other !== res && other !== shownRes && hexData[other] && hexData[other].key !== key) {
      delete hexData[other];
      map.getSource<GeoJSONSource>(`hex${other}`)?.setData({ type: "FeatureCollection", features: [] });
    }
  }
  if (!res) return updateLegend();
  const id = `hex${res}`;
  if (hexData[res]?.key !== key || !map.getSource(id)) {
    const build = (hexBuild[res] = (hexBuild[res] ?? 0) + 1);
    let totals: HexTotals;
    try {
      totals = await hexTotals(res, s);
    } catch (err) {
      // the download failed (say, a phone lost signal): rather no hexagons than old numbers under the new legend
      if (isCurrent() && build === hexBuild[res] && hexData[shownRes]?.key !== key) showOnly(0);
      throw err;
    }
    if (!isCurrent() || build !== hexBuild[res]) return;
    hexData[res] = { key, totals };
    const source = map.getSource<GeoJSONSource>(id);
    if (source) source.setData(hexShapes(res, totals));
    else {
      map.addSource(id, { type: "geojson", data: hexShapes(res, totals) });
      // No minzoom/maxzoom per size: showOnly() switches sizes once the next one is ready. All sizes stop at
      // HEX_FADE_OUT, where the dots have taken over.
      map.addLayer({
        id, type: "fill", source: id, maxzoom: HEX_FADE_OUT, layout: { visibility: "none" },
        paint: { "fill-opacity": hexOpacity(0), "fill-outline-color": "rgba(0,0,0,0.35)" }, // showOnly() fades it in
      }, lowestOf(["place-casing", ...HOTSPOT_LAYERS, ...dotLayerIds()])); // under the dots, hot spots and a town border
    }
  }
  hexBreaks[res] = colorBreaks([...hexData[res].totals.values()].map((t) => t[s.show]));
  map.setPaintProperty(id, "fill-color", hexColor(s.show, hexBreaks[res]));
  // swap only if the zoom still wants this size (it may have moved on while the data loaded)
  if (hexRes() === res) showOnly(res);
  updateLegend();
}

// ---------- dots ----------
const DOT_GROUPS = (["killed", "serious", "injury"] as const).filter((g) => US.severityGroups[g]);
/** A map style value that depends on the dot's severity group: one value per group in DOT_GROUPS order
 *  (killed, serious, injury; a shorter list stops early), then `other` for everything else. */
function bySeverity<T extends string | number>(values: T[], other: T): ExpressionSpecification {
  // the first group the dot fits wins, so a Massachusetts crash with a serious worst injury is a serious dot
  const pairs = values.flatMap((v, i) => {
    const rule = US.severityGroups[DOT_GROUPS[i]]!;
    return [["in", ["get", rule.column ?? "severity"], ["literal", rule.values]], v];
  });
  return ["case", ...pairs, other] as unknown as ExpressionSpecification;
}
const dotLayers = new Set<number>(); // years that have a dot layer on the map
const dotLayerIds = () => [...dotLayers].map((y) => `dots${y}`);

function updateDotLayers(s: State) {
  for (const year of [...dotLayers]) {
    if (year >= s.from && year <= s.to) continue;
    map.removeLayer(`dots${year}`);
    map.removeSource(`dots${year}`);
    dotLayers.delete(year);
  }
  for (const year of yearRange(s)) {
    if (dotLayers.has(year)) continue;
    map.addSource(`dots${year}`, { type: "vector", url: `pmtiles://${new URL(fresh(`${US.tilesDir}/${year}.pmtiles`), document.baseURI).href}` });
    map.addLayer({
      id: `dots${year}`, type: "circle", source: `dots${year}`, "source-layer": "crashes", minzoom: DOT_ZOOM,
      layout: { "circle-sort-key": bySeverity([2, 1], 0) }, // fatal on top, then serious
      paint: {
        "circle-color": bySeverity(DOT_GROUPS.map((g) => DOT_STYLE[g]!.color), OTHER_DOT.color),
        "circle-radius": ["interpolate", ["linear"], ["zoom"],
          DOT_ZOOM, bySeverity(DOT_GROUPS.map((g) => DOT_STYLE[g]!.radius[0]), OTHER_DOT.radius[0]),
          17, bySeverity(DOT_GROUPS.map((g) => DOT_STYLE[g]!.radius[1]), OTHER_DOT.radius[1])],
        "circle-opacity": bySeverity([1, 1], 0.75),
        "circle-stroke-color": isLight() ? "#fff" : "#000",
        "circle-stroke-width": 0.85,
      },
    });
    if (isFiltered(s)) map.setFilter(`dots${year}`, ["boolean", false]); // hidden until updateDotFilter knows which ones match
    dotLayers.add(year);
  }
  for (const id of dotLayerIds()) map.setPaintProperty(id, "circle-stroke-color", isLight() ? "#fff" : "#000");
}

/** With filters on, ask DuckDB which crashes on screen match, and hide the other dots. */
let dotFilterId = 0;
async function updateDotFilter(s: State, isCurrent: () => boolean) {
  const id = ++dotFilterId; // every map move or render asks again; only the newest answer counts
  let filter: FilterSpecification | null = null;
  if (isFiltered(s)) {
    filter = ["boolean", false]; // zoomed out, dots aren't shown anyway
    if (map.getZoom() >= DOT_ZOOM - 0.5) {
      const b = map.getBounds();
      const rows = await query(yearRange(s), `select crn from crashes where location_status = 'ok' and ${whereSql(s)}
        and lat between ${b.getSouth().toFixed(5)} and ${b.getNorth().toFixed(5)}
        and lon between ${b.getWest().toFixed(5)} and ${b.getEast().toFixed(5)}`);
      if (!isCurrent() || id !== dotFilterId) return;
      const crns = rows.map((r) => r.crn as string);
      if (crns.length) filter = ["match", ["get", "crn"], crns, true, false];
    }
  }
  for (const id of dotLayerIds()) map.setFilter(id, filter);
}

// ---------- crash card (decisions 19-22) ----------
const popup = new Popup({ maxWidth: "300px" });

/** "Read the story" buttons for the safety stories a crash or hot spot matches (Stage 10), or nothing. */
function storyLinks(ids: string | string[] | undefined): HTMLElement[] {
  const found = matchingStories(ids, stories);
  if (!found.length) return [];
  return [el("div", { className: "story-links" }, ...found.map((s) => el("button", { type: "button", className: "chip",
    textContent: `Story: ${s.title} →`, onclick: () => { popup.remove(); void insights.openStory(s.id); } })))];
}

/** A crash dot's color, from its tile properties (the same rule as bySeverity). */
function dotColorFor(props: Record<string, unknown>): string {
  for (const g of DOT_GROUPS) {
    const rule = US.severityGroups[g]!;
    if (rule.values.includes(props[rule.column ?? "severity"] as never)) return DOT_STYLE[g]!.color;
  }
  return OTHER_DOT.color;
}

function showCards(features: MapGeoJSONFeature[], at: LngLat) {
  // The same crash can be found twice where tiles meet; fatal crashes go first.
  const byCrn = new Map(features.map((f) => [String(f.properties.crn), f]));
  const fatal = (f: MapGeoJSONFeature) => Number(killedValues.includes(f.properties.severity));
  const crashes = [...byCrn.values()].sort((a, b) => fatal(b) - fatal(a));
  let index = 0;
  const render = () => {
    const f = crashes[index];
    const year = Number(f.layer.id.replace("dots", ""));
    const card = crashCard(codes, f.properties as CrashProps, year, unfinished, US.agency);
    const box = el("div", { className: "card" });
    if (crashes.length > 1) {
      const move = (step: number) => () => { index = (index + step + crashes.length) % crashes.length; render(); };
      const prev = el("button", { type: "button", textContent: "←", onclick: move(-1) });
      const next = el("button", { type: "button", textContent: "→", onclick: move(1) });
      prev.setAttribute("aria-label", "Previous crash");
      next.setAttribute("aria-label", "Next crash");
      box.append(el("nav", {}, prev, `${index + 1} of ${crashes.length} crashes here`, next));
    }
    const badge = el("div", { className: "card-badge" },
      swatch("card-badge-dot", `background:${dotColorFor(f.properties)}`),
      `${year}`);
    box.append(
      badge,
      el("h3", { textContent: card.title }),
      ...card.lines.map((t, i) => el("p", { className: i === 0 ? "card-when" : "", textContent: t })),
      ...storyLinks(String(f.properties.stories ?? "")),
      el("div", { className: "footer" }, ...card.footer.map((t) => el("div", { textContent: t }))),
    );
    popup.setDOMContent(box);
  };
  render();
  popup.setLngLat(at).addTo(map);
}

// ---------- hot spots (Stage 9) ----------
const spotByRank = new Map(hotspots.spots.map((s) => [s.rank, s]));
const hotspotLayersHere = () => HOTSPOT_LAYERS.filter((id) => map.getLayer(id));

function showSpotCard(spot: Spot) {
  const card = spotCard(codes, hotspots, spot, unfinished, US.agency);
  popup.setDOMContent(el("div", { className: "card" }, el("h3", { textContent: card.title }),
    ...card.lines.map((t) => el("p", { textContent: t })), ...storyLinks(spot.stories),
    el("button", { type: "button", className: "chip", textContent: "Before and after a road change →",
      onclick: () => { popup.remove(); insights.openChange({ name: spotPlace(codes, spot).name, at: [spot.lon, spot.lat] }); } }),
    el("div", { className: "footer" }, ...card.footer.map((t) => el("div", { textContent: t })))));
  popup.setLngLat([spot.lon, spot.lat]).addTo(map);
}

/** Flies to a hot spot, close enough to see each crash, then opens its card. */
function goToSpot(spot: Spot, padding: number | PaddingOptions = 40) {
  popup.remove();
  // offset: put the corner below the middle, so its card (which opens above it) clears the panels at the top
  map.flyTo({ center: [spot.lon, spot.lat], zoom: Math.max(map.getZoom(), 17), padding, offset: [0, 110], duration: 2500 });
  map.once("moveend", () => showSpotCard(spot));
}

// ---------- near me (Stage 12) ----------
// The browser gives the location to this page only. It's used on this device to draw the circle, measure to the
// hot spots and count crashes with DuckDB. The crash files are one block each (pipeline/summaries.py), so the
// browser downloads the same parts of them wherever you are: nothing about the location is sent or saved.
const nearStatus = $("near-status");

/** A dashed circle around a point, or none: "near" = 1 mile around the person, "spot" = the Before / after spot. */
function drawCircle(id: "near" | "spot", here: [number, number] | null, miles: number) {
  const data: GeoJSON.FeatureCollection = { type: "FeatureCollection", features: here
    ? [{ type: "Feature", properties: {}, geometry: { type: "LineString", coordinates: circle(here, miles) } }] : [] };
  const source = map.getSource(id) as GeoJSONSource | undefined;
  if (source) return source.setData(data);
  map.addSource(id, { type: "geojson", data });
  map.addLayer({ id, type: "line", source: id, paint: { "line-color": "#22d3ee", "line-width": 2, "line-dasharray": [2, 2] } });
}

/** Counts the crashes near a point and shows them on a card. address: where it is, or none for the person's location. */
async function showNear(here: [number, number], address?: string) {
  if (!inState(US, here)) {
    nearStatus.textContent = `You seem to be outside ${US.name}. This map only has crashes in ${US.name}.`;
    return;
  }
  const s = state;
  nearStatus.textContent = "Counting the crashes nearby… (the first time loads an 8 MB engine)";
  const [t] = await query(yearRange(s), `select count(*)::int as crashes, coalesce(sum(fatal_count), 0)::int as deaths,
    coalesce(sum(${US.injurySql}), 0)::int as injured from crashes
    where location_status = 'ok' and ${whereSql(s)} and ${withinSql(here, NEAR_MILES)}`);
  const spot = nearestSpot(hotspots.spots, here);
  const box = el("div", { className: "card" }, el("h3", { textContent: address ? `Near ${address}` : "Near you" }),
    el("p", { textContent: `Within ${NEAR_MILES} mile, ${yearsText(s)}: ${counted(t.crashes as number, "crashes")} · ` +
      `${counted(t.deaths as number, "deaths")} · ${counted(t.injured as number, INJURY)}.` +
      (isFiltered(s) ? " Only crashes that match your filters." : "") +
      // inState() is a box, so it also holds a bit of the neighboring states
      (t.crashes === 0 && !address ? ` If you're just outside ${US.name}, this map has no crashes there.` : "") }));
  if (spot) {
    const place = spotPlace(codes, spot.spot);
    box.append(el("p", { textContent: `Nearest hot spot: #${spot.spot.rank} ${place.name} (${place.where}), ` +
      `${spot.miles.toFixed(1)} miles away.` }),
      el("button", { type: "button", className: "chip", textContent: "Go to that hot spot →", onclick: () => goToSpot(spot.spot) }));
  }
  box.append(el("div", { className: "footer" },
    el("div", { textContent: (address ? "The U.S. Census Bureau found this address; check that it's the one you meant. "
      : "Your location stays on this device: it isn't sent or saved. ") + `Crashes are counted where ${US.agency} mapped them.` }),
    ...(unfinished.some((y) => y >= s.from && y <= s.to)
      ? [el("div", { textContent: `Includes years ${US.agency} is still receiving reports for (marked * in the year lists).` })] : [])));
  nearStatus.textContent = "";
  popup.remove();
  drawCircle("near", here, NEAR_MILES);
  // zoom 13.2: the whole 1-mile circle fits on a phone screen. offset: put the person below the middle, so the
  // card (which opens above them) clears the panels at the top, like a hot spot's card.
  map.flyTo({ center: here, zoom: 13.2, offset: [0, 110], duration: 2000 });
  map.once("moveend", () => {
    popup.setDOMContent(box).setLngLat(here).addTo(map);
    popup.once("close", () => drawCircle("near", null, 0)); // the circle goes away with its card
  });
}

$("near-me").onclick = () => {
  if (!("geolocation" in navigator)) {
    nearStatus.textContent = "This browser can't share its location.";
    return;
  }
  nearStatus.textContent = "Asking your browser where you are…";
  navigator.geolocation.getCurrentPosition(
    (pos) => showNear([pos.coords.longitude, pos.coords.latitude]).catch((err) => {
      console.error(err);
      nearStatus.textContent = `Something went wrong counting the crashes: ${(err as Error).message}`;
    }),
    (err) => {
      nearStatus.textContent = err.code === err.PERMISSION_DENIED
        ? "Your browser didn't share your location. To use Near me, allow location for this site in your browser's settings."
        : "Your browser couldn't find your location. Please try again.";
    },
    { enableHighAccuracy: false, timeout: 15000, maximumAge: 60000 });
};

// ---------- near an address (decision 85): only what's typed here is sent, and only on this button ----------
$<HTMLFormElement>("near-address").onsubmit = async (e) => {
  e.preventDefault();
  const button = $<HTMLButtonElement>("address-go"), text = $<HTMLInputElement>("address").value.trim();
  if (!text || button.disabled) return;
  button.disabled = true;
  nearStatus.textContent = "Asking the U.S. Census Bureau where that is…";
  try {
    const found = await findAddress(text, US);
    const here = found.find((m) => m.state === US.key.toUpperCase());
    if (here) await showNear(here.at, here.name);
    else nearStatus.textContent = found.length ? `${found[0].name} isn't in ${US.name}. This map only has crashes in ${US.name}.`
      : "The Census Bureau couldn't find that. Try a house number, street and town, or two streets like \"Main St and 2nd St, town\".";
  } catch (err) {
    console.error(err);
    nearStatus.textContent = `Something went wrong: ${(err as Error).message}`;
  } finally {
    button.disabled = false;
  }
};

/** The hot spot under a point on the screen, if any. */
function spotAt(x: number, y: number, slop: number) {
  const hit = map.queryRenderedFeatures([[x - slop, y - slop], [x + slop, y + slop]], { layers: hotspotLayersHere() })[0];
  return hit ? spotByRank.get(Number(hit.properties.rank)) : undefined;
}

map.on("click", (e) => {
  const { x, y } = e.point;
  // A crash dot wins over the hot spot ring around it, so every crash can still be clicked.
  const hits = map.getZoom() >= DOT_ZOOM ? map.queryRenderedFeatures([[x - 6, y - 6], [x + 6, y + 6]], { layers: dotLayerIds() }) : [];
  if (hits.length) return showCards(hits, e.lngLat);
  const spot = spotAt(x, y, 4);
  if (spot) map.getZoom() < DOT_ZOOM ? goToSpot(spot) : showSpotCard(spot);
});
// Keyboard: with the map focused (Tab to it), arrow keys move it, + and - zoom, and Enter reads the crashes
// in the middle of the screen, so crash cards don't need a mouse.
map.getCanvas().addEventListener("keydown", (e) => {
  if (e.key !== "Enter") return;
  const { x, y } = map.project(map.getCenter());
  const hits = map.getZoom() >= DOT_ZOOM ? map.queryRenderedFeatures([[x - 20, y - 20], [x + 20, y + 20]], { layers: dotLayerIds() }) : [];
  if (hits.length) return showCards(hits, map.getCenter());
  const spot = spotAt(x, y, 20);
  if (spot) showSpotCard(spot);
});
const hexTip = $("hex-tip");
const hideHexTip = () => { hexTip.hidden = true; };
map.on("mousemove", (e) => {
  if (map.getZoom() >= DOT_ZOOM) {
    hideHexTip();
    const hit = map.queryRenderedFeatures(e.point, { layers: dotLayerIds() }).length > 0 || spotAt(e.point.x, e.point.y, 4) !== undefined;
    map.getCanvas().style.cursor = hit ? "pointer" : "";
    return;
  }
  const onSpot = spotAt(e.point.x, e.point.y, 4) !== undefined; // a hot spot's glow: click to fly there
  map.getCanvas().style.cursor = onSpot ? "pointer" : "";
  if (onSpot) return hideHexTip();
  const res = shownRes || hexRes();
  const layerId = res ? `hex${res}` : "";
  const hit = layerId && map.getLayer(layerId) ? map.queryRenderedFeatures(e.point, { layers: [layerId] })[0] : null;
  const props = hit?.properties as Record<string, number> | undefined;
  if (!props || !props[state.show]) return hideHexTip();
  const mainVal = props[state.show] ?? 0;
  const sub = state.show === "crashes"
    ? `${counted(props.deaths ?? 0, "deaths")} · ${fmt(props[INJURY] ?? 0)} ${INJURY === "serious_injuries" ? "serious" : "injured"}`
    : `${fmt(props.crashes ?? 0)} total ${props.crashes === 1 ? "crash" : "crashes"}`;
  hexTip.replaceChildren(
    el("div", { className: "hex-tip-main", textContent: counted(mainVal, state.show) }),
    el("div", { className: "hex-tip-sub", textContent: sub }),
  );
  hexTip.style.left = `${Math.min(e.originalEvent.clientX + 14, innerWidth - 180)}px`;
  hexTip.style.top = `${Math.max(e.originalEvent.clientY - 54, 12)}px`;
  hexTip.hidden = false;
});
map.getCanvas().addEventListener("mouseleave", hideHexTip);
map.on("zoomstart", hideHexTip);
map.on("dragstart", hideHexTip);

// ---------- the panel ----------
function setState(change: Partial<State>) {
  state = { ...state, ...change };
  history.replaceState(null, "", `${location.pathname}${stateToSearch(state, meta.years)}${location.hash}`);
  return render();
}

for (const id of ["from", "to"]) {
  const select = $<HTMLSelectElement>(id);
  for (const y of meta.years) {
    select.append(el("option", { value: String(y), textContent: unfinished.includes(y) ? `${y}*` : String(y) }));
  }
  select.onchange = () => {
    const from = Number($<HTMLSelectElement>("from").value), to = Number($<HTMLSelectElement>("to").value);
    setState({ from: Math.min(from, to), to: Math.max(from, to) });
  };
}

for (const m of US.measures) {
  const b = el("button", { type: "button", textContent: MEASURE_WORDS[m], onclick: () => setState({ show: m }) });
  b.dataset.measure = m;
  $("show").append(b);
}

const chips: [HTMLButtonElement, () => boolean][] = []; // each filter button + "is it on?"
function chip(text: string, title: string, isOn: () => boolean, toggle: () => void) {
  const b = el("button", { type: "button", className: "chip", textContent: text, title, onclick: toggle });
  chips.push([b, isOn]);
  return b;
}
const toggled = <T,>(list: T[], item: T) => (list.includes(item) ? list.filter((x) => x !== item) : [...list, item]);
const groups = $("filter-groups");
groups.append(el("h3", { textContent: "How bad" }), el("div", { className: "chips" },
  ...Object.entries(US.severityGroups).map(([g, rule]) => chip(rule.label, "",
    () => state.severity.includes(g as SeverityGroup), () => setState({ severity: toggled(state.severity, g as SeverityGroup) })))));
for (const [group, all] of Object.entries(FLAG_GROUPS)) {
  const flags = Object.entries(all).filter(([flag]) => US.flags.includes(flag)); // filters this state's data has
  if (!flags.length) continue;
  groups.append(el("h3", { textContent: group }), el("div", { className: "chips" },
    // the tooltip is the agency's own definition from its data dictionary (none yet for Massachusetts)
    ...flags.map(([flag, text]) => chip(text, codes.flags?.[flag] ?? CODE_FILTERS[flag]?.title ?? "",
      () => state.flags.includes(flag), () => setState({ flags: toggled(state.flags, flag) })))));
}
const hourSelect = $<HTMLSelectElement>("hour");
hourSelect.append(el("option", { value: "", textContent: "Any time" }),
  ...Array.from({ length: 24 }, (_, h) => el("option", { value: String(h), textContent: `${hourName(h)} (${h}:00–${h}:59)` })));
hourSelect.onchange = () => setState({ hour: hourSelect.value === "" ? null : Number(hourSelect.value) });
$("clear-filters").onclick = () => setState({ severity: [], flags: [], hour: null });

function updatePanel(s: State) {
  $<HTMLSelectElement>("from").value = String(s.from);
  $<HTMLSelectElement>("to").value = String(s.to);
  for (const b of $("show").querySelectorAll<HTMLButtonElement>("button")) {
    b.setAttribute("aria-pressed", String(b.dataset.measure === s.show));
  }
  for (const [b, isOn] of chips) b.setAttribute("aria-pressed", String(isOn()));
  hourSelect.value = s.hour === null ? "" : String(s.hour);
  const n = s.severity.length + s.flags.length + (s.hour === null ? 0 : 1);
  $("filter-count").textContent = n ? `(${n} on)` : "";
}

async function updateTotals(s: State, isCurrent: () => boolean) {
  let crashes = 0, deaths = 0, injured = 0;
  if (isFiltered(s)) {
    const [r] = await query(yearRange(s), `select ${measureSql()} from crashes where ${whereSql(s)}`);
    [crashes, deaths, injured] = [r.crashes as number, r.deaths as number, r[INJURY] as number];
  } else {
    const t = sumTable(byYear, s.from, s.to, []).get(""); // no grouping: one total, under the empty key
    [crashes, deaths, injured] = [t?.crashes ?? 0, t?.deaths ?? 0, t?.[INJURY] ?? 0];
  }
  if (!isCurrent()) return;
  const open = unfinished.filter((y) => y >= s.from && y <= s.to);
  const prelim = !open.length ? "" : US.key === "pa" ? ` *${open[0]} is preliminary.`
    : ` *${yearsText({ from: open[0], to: open[open.length - 1] })} still being updated by ${US.agency}.`;
  const kpi = (value: number, label: string, dotColor?: string) => el("div", { className: "kpi-card" },
    el("div", { className: "kpi-value", textContent: fmt(value) }),
    el("div", { className: "kpi-label" }, ...(dotColor ? [swatch("kpi-dot", `background:${dotColor}`)] : []), label));
  const injuryShort = INJURY === "serious_injuries" ? "Serious inj." : "Injured";
  $("totals").replaceChildren(
    el("div", { className: "kpi-grid" },
      kpi(crashes, isFiltered(s) ? "Matching" : "Crashes", OTHER_DOT.color),
      kpi(deaths, "Deaths", DOT_STYLE.killed!.color),
      kpi(injured, injuryShort, (DOT_STYLE.serious ?? DOT_STYLE.injury)!.color),
    ),
    el("div", { className: "kpi-note", textContent: `${US.name}, ${yearsText(s)}.${prelim}` }),
  );
}

function swatch(className: string, style: string) {
  const s = el("span", { className });
  s.setAttribute("style", style);
  return s;
}

/** The hot spot line under the legend: what the glow (or ring) means and what to do with it. */
function hotspotLegend(zoomedIn: boolean) {
  const what = `one of the ${hotspots.spots.length} intersections with the most crashes in ${hotspots.from}–${hotspots.to}`;
  const list = el("button", { type: "button", className: "link", textContent: "See the list",
    onclick: () => $("tab-hotspots-button").click() }); // the tab button also opens the side panel
  return el("div", { className: "legend-row" }, swatch(`swatch ${zoomedIn ? "ring" : "glow"}`, ""),
    el("span", {}, zoomedIn ? `Hot spot: ${what}. Click inside the ring for its numbers. ` : `Hot spot: ${what}. Click one to zoom in. `, list));
}

function updateLegend() {
  const zoom = map.getZoom();
  $("show-label").textContent = zoom >= DOT_ZOOM ? "Map metric (zoom out for hexes)" : "Hexagons count";
  if (zoom >= DOT_ZOOM) {
    $("legend").replaceChildren(el("div", { className: "legend-title", textContent: "Each dot is one crash. Click one (or press Enter) to read about it." }),
      ...DOT_LEGEND.map((d) => el("div", { className: "legend-row" },
        swatch("swatch dot", `background:${d.color};width:${d.size}px;height:${d.size}px`), d.label)),
      hotspotLegend(true));
    return;
  }
  const res = shownRes || hexRes() || 5; // describe the hexagons on screen, even if the next size is still loading
  const breaks = hexBreaks[res] ?? [];
  const colors = hexColorsFor(breaks);
  const labels = legendLabels(breaks);
  const bar = el("div", { className: "legend-bar" },
    ...colors.map((color, i) => Object.assign(el("span", { className: "legend-seg", title: labels[i] }),
      { style: `background:${color};opacity:${HEX_OPACITY_MAX}` })));
  bar.style.gridTemplateColumns = `repeat(${colors.length}, 1fr)`;
  const ticks = el("div", { className: "legend-ticks" },
    el("span", { textContent: labels[0] ?? "1" }),
    ...(labels.length > 2 ? [el("span", { textContent: labels[Math.floor(labels.length / 2)] })] : []),
    ...(labels.length > 1 ? [el("span", { textContent: labels[labels.length - 1] })] : []),
  );
  $("legend").replaceChildren(
    el("div", { className: "legend-title", textContent: `${MEASURE_WORDS[state.show]} per hexagon (${HEX_SIZES[res]}), ${yearsText(state)}` }),
    bar,
    ticks,
    el("div", { className: "legend-hint", textContent: "Hover a hexagon for counts, or zoom in to see each crash." }),
    hotspotLegend(false),
  );
}

// ---------- the right-hand panel: charts, report cards, compare, tours (Stage 6) ----------
const insights = initInsights({
  map, codes, years: meta.years, places, miles, getState: () => state, setState: (c) => void setState(c), measureWords: MEASURE_WORDS,
  unfinished, hotspots, goToSpot, drawSpot: (at) => drawCircle("spot", at, SPOT_MILES),
  unfinishedYear: { year: meta.preliminary_year, share: meta.newest_year_share ?? 1 },
});

// ---------- search (decision 23): picking a place opens its report card ----------
for (const info of insights.placeInfo.values()) $("places").append(el("option", { value: info.name }));
$<HTMLInputElement>("search").addEventListener("change", (e) => {
  const text = (e.target as HTMLInputElement).value;
  // Easter egg: Tom the Turkey of Chilmark (index.html), Massachusetts only
  if (US.key === "ma" && /^\s*(tom|turkey|tom the turkey)\s*$/i.test(text)) {
    map.flyTo({ center: [-70.75, 41.36], zoom: 12, duration: 2500 });
    $<HTMLDialogElement>("tom").showModal();
    return;
  }
  const key = findPlace(text, insights.placeInfo);
  if (key) insights.openByKey(key);
  $("status").textContent = key || !text.trim() ? "" : `No county or town called "${text.trim()}" in ${US.name}.`;
});

// ---------- About the data (Stage 7): its numbers are counted from the data files, so they stay right ----------
$("open-about").onclick = async () => {
  const col = (name: string) => byYear.columns.indexOf(name);
  const pct = (part: number, whole: number) => `${((100 * part) / whole).toFixed(1)}%`;
  const all = byYear.rows.reduce((a, r) => a + (r[col("crashes")] as number), 0);
  const off = byYear.rows.reduce((a, r) => a + (r[col("not_on_map")] as number), 0);
  const worst = byYear.rows.reduce((a, r) => ((r[col("not_on_map")] as number) / (r[col("crashes")] as number) >
    (a[col("not_on_map")] as number) / (a[col("crashes")] as number) ? r : a));
  const first = meta.years[0], last = meta.years[meta.years.length - 1];
  for (const span of document.querySelectorAll(".about-years")) span.textContent = `${first} to ${last} (${fmt(all)} crashes)`;
  $("about-missing").textContent = `${fmt(off)} crashes (${pct(off, all)}) have no usable location, so they are in the ` +
    `totals and charts but not on the map. ${worst[0]} has the most: ${pct(worst[col("not_on_map")] as number, worst[col("crashes")] as number)}.`;
  $("about-prelim").textContent = US.key === "pa"
    ? `${meta.preliminary_year} is preliminary: PennDOT is still adding crash reports to it, so its numbers may still go up. ` +
      `It's marked with a * in the year lists.`
    : `${yearsText({ from: unfinished[0], to: unfinished[unfinished.length - 1] })} are "open" years: MassDOT is still ` +
      `updating them and says they are not final. They're marked with a * in the year lists.`;
  $("about-built").textContent = `Data built on ${new Date(`${meta.built}T12:00`).toLocaleDateString("en-US", { dateStyle: "long" })}, ` +
    `with crashes through ${last}.`;
  $<HTMLDialogElement>("about").showModal();
  // the crash clock's left-out crashes come from a bigger file, so it's only loaded when the window opens
  // (once: the charts panel shares it)
  const clock = await loadOnce<Table>(data("by_hour_day.json")).catch(() => null);
  if (!clock) {
    $("about-hour").textContent = "Couldn't load the numbers for crashes with no recorded hour. Close this window and open it again to retry.";
    return;
  }
  const unknown = clock.rows.reduce((a, r) => a + (r[clock.columns.indexOf("hour")] === null ? (r[clock.columns.indexOf("crashes")] as number) : 0), 0);
  $("about-hour").textContent = `${fmt(unknown)} crashes (${pct(unknown, all)}) have no recorded hour, so they're left out of the crash clocks ` +
    `and the time-of-day filter.`;
};

// ---------- time-lapse: show one year (or one hour of the day) at a time ----------
let stopPlaying: (() => void) | null = null;
async function play(kind: "years" | "hours") {
  if (stopPlaying) return stopPlaying(); // pressing a play button while playing stops it
  let stopped = false, takenOver = false;
  stopPlaying = () => { stopped = true; };
  const button = $(`play-${kind}`), label = button.textContent, spoken = button.getAttribute("aria-label"), overlay = $("playing");
  const saved = { from: state.from, to: state.to, hour: state.hour };
  button.textContent = "■ Stop";
  button.setAttribute("aria-label", "Stop"); // screen readers say the word, not "black square"
  overlay.hidden = false;
  for (const v of kind === "years" ? meta.years : Array.from({ length: 24 }, (_, h) => h)) {
    if (stopped) break;
    overlay.textContent = kind === "years" ? `${v}` : `${hourName(v)} to ${hourName((v + 1) % 24)}`;
    const drawn = setState(kind === "years" ? { from: v, to: v } : { hour: v });
    const ours = state;
    await drawn;
    await new Promise((r) => setTimeout(r, 900)); // time to look before the next step
    // someone picked other years or another hour meanwhile (a story does that too): stop, and keep what they picked
    takenOver = state.from !== ours.from || state.to !== ours.to || state.hour !== ours.hour;
    if (takenOver) break;
  }
  stopPlaying = null;
  overlay.hidden = true;
  button.textContent = label;
  button.setAttribute("aria-label", spoken ?? "");
  if (!takenOver) void setState(saved);
}
$("play-years").onclick = () => void play("years");
$("play-hours").onclick = () => void play("hours");

$("share-view").onclick = () => void shareView($("share-status"));

// ---------- CSV of the crashes on screen ----------
$<HTMLButtonElement>("download-view").onclick = (e) => {
  const b = map.getBounds();
  const where = `location_status = 'ok' and lat between ${b.getSouth().toFixed(5)} and ${b.getNorth().toFixed(5)}
    and lon between ${b.getWest().toFixed(5)} and ${b.getEast().toFixed(5)}`;
  void downloadCsv({ codes }, state, where, `${US.key}-crashes-${state.from}-${state.to}.csv`, e.currentTarget as HTMLButtonElement);
};

// ---------- putting it together ----------
let renderId = 0;
async function render() {
  const id = ++renderId;
  const isCurrent = () => id === renderId; // a newer change arrived while we waited: drop this result
  const s = state;
  updatePanel(s);
  updateDotLayers(s);
  setHotspotTheme(map, isLight()); // after a light/dark swap
  const status = $("status");
  const slow = isFiltered(s) ? setTimeout(() => { if (isCurrent()) status.textContent = "Loading the filter engine (8 MB, first time only)…"; }, 400) : 0;
  try {
    await Promise.all([updateHexes(s, isCurrent), updateTotals(s, isCurrent), updateDotFilter(s, isCurrent), insights.update()]);
    if (isCurrent()) status.textContent = "";
  } catch (err) {
    console.error(err);
    if (isCurrent()) status.textContent = `Something went wrong: ${(err as Error).message}`;
  } finally {
    clearTimeout(slow);
  }
}

if (innerWidth <= 640) $<HTMLDetailsElement>("panel").open = false; // phones: start with the whole map visible
// Phones: the two panels would cover each other, so opening one closes the other.
const panels = [$<HTMLDetailsElement>("panel"), $<HTMLDetailsElement>("insights")];
for (const p of panels) p.addEventListener("toggle", () => {
  if (p.open && innerWidth <= 640) for (const other of panels) if (other !== p) other.open = false;
});
updatePanel(state); // fill in the panel right away, before the map has finished loading
if (!isFiltered(state)) void updateTotals(state, () => !renderId); // (with filters on, the first render counts them)
map.on("load", () => { addHotspotLayers(map, hotspots); void render(); });
map.on("style.load", () => { if (renderId) void render(); }); // after a light/dark swap
map.on("zoomend", updateLegend);
// Crossing into another hexagon size while zooming: build that size now, not when the zoom ends.
let lastRes = -1;
map.on("zoom", () => {
  if (map.getZoom() < DOT_ZOOM && popup.isOpen()) popup.remove();
  if (!renderId || hexRes() === lastRes) return;
  lastRes = hexRes();
  const status = $("status");
  updateHexes(state, () => true).then(
    () => { if (status.textContent?.startsWith("Something went wrong")) status.textContent = ""; },
    (err) => {
      console.error(err);
      lastRes = -1; // try again on the next zoom
      status.textContent = `Something went wrong: ${(err as Error).message}`;
    });
});
map.on("moveend", () => {
  if (isFiltered(state)) updateDotFilter(state, () => true).catch((err) => {
    console.error(err);
    $("status").textContent = `Something went wrong: ${(err as Error).message}`;
  });
});
