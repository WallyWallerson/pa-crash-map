// Stage 9: intersection hot spots. The list is made by pipeline/hotspots.py (decision 70); this file draws them
// on the map and writes the words on a hot spot's card.
import type { ExpressionSpecification, MapLibreMap } from "maplibre-gl";
import { countyName, label, titleCase, type Card, type Codes } from "./card";
import { STATES, type UsState } from "./usStates";

/** One hot spot from data/hotspots.json. Counts are for the years `from`..`to`, except crashes_all_years. */
export type Spot = {
  rank: number; name: string; county: number | string; municipality: number | string; lon: number; lat: number;
  crashes: number; deaths: number; crashes_all_years: number;
  serious_injuries?: number; // Pennsylvania: people seriously injured
  injuries?: number; // Massachusetts: people injured (MassDOT doesn't count serious injuries separately)
  types: [number | string, number][]; // [collision type code (MA: MassDOT's words), crashes], most common first
  stories?: string[]; // safety stories that more than half of its crashes match (Stage 10)
};
/** method: how crashes were put together into one intersection. "names" (Pennsylvania and Oregon, pipeline/hotspots.py):
 *  same two street names within radius_m. "point" (Massachusetts, pipeline/hotspots_ma.py): crashes MassDOT
 *  placed on the same intersection point. "node" (Virginia, pipeline/hotspots_va.py): VDOT's own number for each intersection.
 *  "distance" (Vermont, pipeline/hotspots_vt.py): every intersection crash within radius_m, whatever the street names.
 *  "primary" (Maine, pipeline/hotspots_me.py): MaineDOT's number for a whole intersection, however many corners it has.
 *  "junction" (Utah, pipeline/hotspots_ut.py): like "distance", with a longer list.
 *  "near" (Maryland, pipeline/hotspots_md.py): like "distance", but around the middle of the corner's own street names.
 *  "roads" (Colorado, pipeline/hotspots_co.py): the same as "near". */
export type Hotspots = { from: number; to: number; all_from: number; radius_m: number; method?: "names" | "point" | "node" | "distance" | "junction" | "primary" | "near" | "roads"; spots: Spot[] };

const feet = (h: Hotspots) => Math.round((h.radius_m * 3.281) / 50) * 50;

/** How one intersection is counted, in plain words (the hot spot card and the list's "How is one intersection counted?"). */
export function spotRule(h: Hotspots, agency = "PennDOT"): string {
  if (h.method === "node") {
    return "Counts the intersection crashes VDOT placed within 250 feet of this intersection, by its own number for it (the \"node\": " +
      "the nearest intersection on VDOT's map of all roads). Intersection crashes without that number aren't counted.";
  }
  if (h.method === "distance" || h.method === "junction") {
    return `Counts the crashes police marked as at an intersection or a roundabout, within ${feet(h)} feet of this point. The name is the two ` +
      "streets police wrote most often there. Two intersections very close together can count as one.";
  }
  if (h.method === "primary") {
    return "Counts the crashes MaineDOT coded to this intersection, by its own number for it. A big intersection made of several smaller " +
      "ones, like a traffic circle, has one number.";
  }
  if (h.method === "near") {
    return "Counts the crashes police marked as at an intersection or related to one, and placed within 250 feet of the middle of this one. " +
      `Only from ${h.all_from} on: older reports used "intersection" for about twice as many crashes.`;
  }
  if (h.method === "roads") {
    return "Counts the crashes police marked as at an intersection, related to one or in a roundabout, and placed within 250 feet of the middle of " +
      `this one. Only from ${h.all_from} on: before that, too many crashes at intersections have no map point.`;
  }
  return h.method === "point"
    ? "Counts crashes MassDOT placed on this intersection's point on the map (\"At Intersection\"). Crashes it placed by " +
      "a street address nearby aren't counted, so the real number can be higher."
    : `Counts crashes ${agency} marked as at an intersection of these two streets, within about ${h.radius_m} m ` +
      `(${feet(h)} feet) of each other.`;
}

export const HOTSPOT_LAYERS = ["hotspots-glow", "hotspots-core", "hotspots-ring-casing", "hotspots-ring", "hotspots-label"];
const GLOW = "#22d3ee"; // cyan: stands apart from the purple-to-yellow hexagons and the dot colors
const RING_FROM = 12; // the glow fades into a ring from this zoom on
const RING_TO = 13; // DOT_ZOOM in main.ts: from here each crash is a dot, so the ring marks the corner

const plural = (n: number, one: string, many: string) => `${n.toLocaleString("en-US")} ${n === 1 ? one : many}`;

/** "Baltimore Av & Union Av" and "Lansdowne Borough, Delaware County". */
export function spotPlace(codes: Codes, s: Spot) {
  const town = label(codes, "municipality", s.municipality);
  const county = label(codes, "county", s.county);
  return { name: titleCase(s.name), where: [town, county && countyName(county)].filter(Boolean).join(", ") };
}

/** The words on a hot spot's card. Only counts from the data; never anything about one particular crash.
 *  unfinished: the years still getting reports (PennDOT: the newest; MassDOT: its "open" years). */
export function spotCard(codes: Codes, h: Hotspots, s: Spot, unfinished: number[], us: UsState = STATES.pa): Card {
  const years = `${h.from}–${h.to}`;
  const { name, where } = spotPlace(codes, s);
  const lines = [
    where,
    `#${s.rank} of the ${h.spots.length} intersections with the most crashes in ${years}.`,
    `${years}: ${plural(s.crashes, "crash", "crashes")} · ` + (us.words ? // Vermont: how many crashes, not people
      `${plural(s.deaths, "fatal crash", "fatal crashes")} · ${plural(s.injuries ?? 0, "injury crash", "injury crashes")}.` :
      `${plural(s.deaths, "person", "people")} killed · ` + (s.injuries !== undefined ? `${plural(s.injuries, "person", "people")} injured.`
        : `${plural(s.serious_injuries ?? 0, "person", "people")} seriously injured.`)),
  ];
  const types = s.types.map(([code, n]) => `${codes.collision_type?.[String(code)] ?? "Not recorded"} ${Math.round((100 * n) / s.crashes)}%`);
  if (types.length) lines.push(`Most common kinds of crash: ${types.join(" · ")}.`);
  if (h.all_from < h.from) lines.push(`All years (${h.all_from}–${h.to}): ${plural(s.crashes_all_years, "crash", "crashes")}.`);
  const footer = [spotRule(h, us.agency)];
  const open = unfinished.filter((y) => y >= h.from && y <= h.to);
  if (open.length) footer.push(us.stopped ? `${open[0]} is not complete: ${us.stopped}.` : `${open.length === 1 ? `${open[0]} data is` : `${open[0]}–${open[open.length - 1]} data are`} ` +
    `preliminary: ${us.agency} is still receiving reports.`);
  return { title: `Hot spot: ${name}`, lines, footer };
}

/** The hot spots as map points. */
export function spotShapes(h: Hotspots): GeoJSON.FeatureCollection {
  return {
    type: "FeatureCollection",
    features: h.spots.map((s) => ({
      type: "Feature", properties: { rank: s.rank, name: `#${s.rank} ${titleCase(s.name)}` },
      geometry: { type: "Point", coordinates: [s.lon, s.lat] },
    })),
  };
}

/** Zoomed out: a soft cyan glow with a bright middle. Zoomed in: a ring around the intersection and its name.
 *  Added once; the map keeps them when it switches between light and dark (main.ts). */
export function addHotspotLayers(map: MapLibreMap, h: Hotspots) {
  map.addSource("hotspots", { type: "geojson", data: spotShapes(h) });
  const fadeOut = (from: number): ExpressionSpecification => ["interpolate", ["linear"], ["zoom"], RING_FROM, from, RING_TO, 0];
  const fadeIn = (to: number): ExpressionSpecification => ["interpolate", ["linear"], ["zoom"], RING_FROM, 0, RING_TO, to];
  map.addLayer({ id: "hotspots-glow", type: "circle", source: "hotspots", maxzoom: RING_TO, paint: {
    "circle-color": GLOW, "circle-blur": 1, "circle-opacity": fadeOut(0.75),
    "circle-radius": ["interpolate", ["linear"], ["zoom"], 6, 9, 10, 16, RING_TO, 22],
  } });
  map.addLayer({ id: "hotspots-core", type: "circle", source: "hotspots", maxzoom: RING_TO, paint: {
    "circle-color": "#e9fdff", "circle-radius": ["interpolate", ["linear"], ["zoom"], 6, 2.5, 12, 4],
    "circle-stroke-color": "#000", "circle-stroke-width": 1, "circle-opacity": fadeOut(1), "circle-stroke-opacity": fadeOut(1),
  } });
  // From zoom 15 the ring doubles with each zoom step, like the map, so it keeps circling the same corner
  // (about 45 m from the middle in Pennsylvania). Below that it stays big enough to see.
  const ringRadius: ExpressionSpecification = ["interpolate", ["exponential", 2], ["zoom"], RING_FROM, 6, 15, 12, 20, 384];
  const ring = (id: string, color: string, width: number, opacity: ExpressionSpecification) => map.addLayer({
    id, type: "circle", source: "hotspots", minzoom: RING_FROM, paint: {
      "circle-radius": ringRadius, "circle-color": "rgba(0,0,0,0)",
      "circle-stroke-color": color, "circle-stroke-width": width, "circle-stroke-opacity": opacity,
    },
  });
  ring("hotspots-ring-casing", "#000", 5, fadeIn(0.6)); // a dark edge so the ring shows on the light map too
  ring("hotspots-ring", GLOW, 3, fadeIn(1));
  map.addLayer({ id: "hotspots-label", type: "symbol", source: "hotspots", minzoom: 14, layout: {
    "text-field": ["get", "name"], "text-font": ["Noto Sans Bold"], "text-size": 12,
    "text-anchor": "top", "text-offset": [0, 2.2], "text-max-width": 12,
  }, paint: { "text-color": GLOW, "text-halo-color": "#000", "text-halo-width": 1.5 } });
}

/** The name label in colors that suit the map: cyan on black for the dark map, dark teal on white for the light one. */
export function setHotspotTheme(map: MapLibreMap, light: boolean) {
  if (!map.getLayer("hotspots-label")) return;
  map.setPaintProperty("hotspots-label", "text-color", light ? "#0e7490" : GLOW);
  map.setPaintProperty("hotspots-label", "text-halo-color", light ? "#fff" : "#000");
}
