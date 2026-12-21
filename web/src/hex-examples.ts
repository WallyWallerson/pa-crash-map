// The example page (hex-examples.html): today's hexagons next to a version with bigger shapes in nearly empty areas (hexmerge.ts).
// Same Pennsylvania crashes, years and colors on both sides, and the two maps move together.
import { MapLibreMap, NavigationControl, setWorkerUrl, type ExpressionSpecification, type GeoJSONSource } from "maplibre-gl";
import workerUrl from "maplibre-gl/dist/maplibre-gl-worker.mjs?url";
import "maplibre-gl/dist/maplibre-gl.css";
import { mergedShapes } from "./hexmerge";
import { addStateBorders, DOT_ZOOM, hexColor, hexLegend, hexOpacity, hexShapes, hexSizeAt, swatch, type HexCuts } from "./look";
import { parseState, yearRange, type Measure } from "./state";
import { colorBreaks, type Table } from "./stats";
import { STATES } from "./usStates";
import { $, el, fmt, loadJson, loadOnce, plainMapIfDown, yearsText } from "./ui";
import "./style.css";

setWorkerUrl(workerUrl);

const PA = STATES.pa, data = (file: string) => `${PA.dataDir}/${file}`;
const state = parseState(location.search, (await loadJson<{ years: number[] }>(data("meta.json"))).years, PA); // ?from=2024&to=2025 works here too

const [normal, merged] = ["normal", "merged"].map((container) => {
  const map = new MapLibreMap({ container, style: "https://tiles.openfreemap.org/styles/dark", center: [-77.95, 41.4], zoom: 10.5, maxZoom: DOT_ZOOM });
  plainMapIfDown(map);
  map.addControl(new NavigationControl(), "top-right");
  return map;
});

// Moving one map moves the other. `following` stops the second map from answering back.
let following = false;
for (const [from, to] of [[normal, merged], [merged, normal]]) {
  from.on("move", () => {
    if (following) return;
    following = true;
    to.jumpTo({ center: from.getCenter(), zoom: from.getZoom(), bearing: from.getBearing(), pitch: from.getPitch() });
    following = false;
  });
}

async function hexTotals(res: number) {
  const totals = new Map<string, Record<Measure, number>>();
  for (const t of await Promise.all(yearRange(state).map((y) => loadOnce<Table>(data(`hex/r${res}/${y}.json`))))) {
    for (const [hex, crashes] of t.rows as [string, number][]) {
      totals.set(hex, { crashes: (totals.get(hex)?.crashes ?? 0) + crashes, deaths: 0, serious_injuries: 0, injuries: 0 });
    }
  }
  return totals;
}

/** Two more shades, darker than the darkest normal one, for joined shapes that average less than 1 crash per normal hexagon. */
const LOW = [{ under: 0.5, color: "#1f1750", label: "Average under 0.5" }, { under: 1, color: "#2f1268", label: "Average 0.5 to 1" }];

let shownRes = 0;
async function update() {
  const res = hexSizeAt(normal.getZoom());
  if (res === shownRes) return;
  shownRes = res;
  const [totals, cuts] = await Promise.all([hexTotals(res), loadOnce<HexCuts>(data(`hexcuts/r${res}.json`))]);
  if (res !== shownRes) return; // zoomed on to another size meanwhile
  const breaks = colorBreaks([...totals.values()].map((t) => t.crashes));
  normal.getSource<GeoJSONSource>("hex")!.setData(hexShapes(res, totals, cuts));
  merged.getSource<GeoJSONSource>("hex")!.setData(mergedShapes(res, totals, cuts, breaks[0] ?? Infinity));
  normal.setPaintProperty("hex", "fill-color", hexColor("crashes", breaks));
  // a joined shape is colored by its average per normal hexagon, so a color means the same on both maps
  const average = ["/", ["get", "crashes"], ["get", "cells"]] as ExpressionSpecification;
  merged.setPaintProperty("hex", "fill-color", ["case", ...LOW.flatMap(({ under, color }) => [["<", average, under], color]), hexColor(average, breaks)] as unknown as ExpressionSpecification);
  $("normal-legend").replaceChildren(...hexLegend("Crashes", res, breaks, yearsText(state)));
  $("merged-legend").replaceChildren(...hexLegend("Crashes", res, breaks, yearsText(state)),
    ...LOW.map(({ color, label }) => el("div", { className: "legend-row" }, swatch("swatch", `background:${color}`), label)),
    el("div", { className: "legend-hint", textContent: "A bigger shape's color is its average per normal hexagon. Hover for its real count." }));
}

const tip = $("hex-tip");
const ready = [normal, merged].map((map) => new Promise<void>((done) => map.once("style.load", () => {
  map.addSource("hex", { type: "geojson", data: { type: "FeatureCollection", features: [] } });
  map.addLayer({ id: "hex", type: "fill", source: "hex", paint: { "fill-opacity": hexOpacity(), "fill-outline-color": "rgba(0,0,0,0.35)" } });
  addStateBorders(map, "pa");
  map.on("mousemove", (e) => {
    const p = map.queryRenderedFeatures(e.point, { layers: ["hex"] })[0]?.properties as { crashes: number; cells?: number } | undefined;
    tip.hidden = !p;
    if (!p) return;
    tip.replaceChildren(
      el("div", { className: "hex-tip-main", textContent: `${fmt(p.crashes)} ${p.crashes === 1 ? "crash" : "crashes"}` }),
      el("div", { className: "hex-tip-sub", textContent: (p.cells ?? 1) > 1 ? `in ${p.cells} hexagons joined together` : "in this hexagon" }));
    tip.style.left = `${Math.min(e.originalEvent.clientX + 14, innerWidth - 210)}px`;
    tip.style.top = `${Math.max(e.originalEvent.clientY - 54, 12)}px`;
  });
  map.getCanvas().addEventListener("mouseleave", () => { tip.hidden = true; });
  done();
})));
const refresh = () => update().catch((err: Error) => { shownRes = 0; $("status").textContent = `The crash data didn't load (${err.message}).`; });
await Promise.all(ready);
await refresh();
normal.on("zoom", refresh);
