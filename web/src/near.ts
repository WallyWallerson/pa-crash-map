// "Near me" (Stage 12): crashes within 1 mile of the person, and the nearest hot spot.
// The location never leaves the browser: it's only used here and in DuckDB, which runs on this device.
import type { Spot } from "./hotspots";

export const NEAR_MILES = 1;
const EARTH_MILES = 3958.8; // average radius of the Earth

/** Miles between two [lon, lat] points along the Earth's surface (the haversine formula). */
export function milesBetween([lon1, lat1]: [number, number], [lon2, lat2]: [number, number]): number {
  const rad = Math.PI / 180;
  const a = Math.sin(((lat2 - lat1) * rad) / 2) ** 2 +
    Math.cos(lat1 * rad) * Math.cos(lat2 * rad) * Math.sin(((lon2 - lon1) * rad) / 2) ** 2;
  return 2 * EARTH_MILES * Math.asin(Math.sqrt(a));
}

/** SQL that keeps crashes within `miles` of a point: a quick box first, then the same formula as milesBetween. */
export function withinSql([lon, lat]: [number, number], miles: number): string {
  const [x, y] = [lon.toFixed(5), lat.toFixed(5)]; // numbers only, so nothing else can get into the SQL
  const dLat = miles / 69, dLon = miles / (69 * Math.cos((lat * Math.PI) / 180)); // a degree of latitude is ~69 miles
  return `lat between ${(lat - dLat).toFixed(5)} and ${(lat + dLat).toFixed(5)}
    and lon between ${(lon - dLon).toFixed(5)} and ${(lon + dLon).toFixed(5)}
    and 2 * ${EARTH_MILES} * asin(sqrt(pow(sin(radians(lat - ${y}) / 2), 2)
      + cos(radians(${y})) * cos(radians(lat)) * pow(sin(radians(lon - ${x}) / 2), 2))) <= ${miles}`;
}

/** The closest hot spot and how far it is, or null if there are none. */
export function nearestSpot(spots: Spot[], here: [number, number]): { spot: Spot; miles: number } | null {
  let best: { spot: Spot; miles: number } | null = null;
  for (const spot of spots) {
    const miles = milesBetween(here, [spot.lon, spot.lat]);
    if (!best || miles < best.miles) best = { spot, miles };
  }
  return best;
}

// Pennsylvania's outer box. Outside it there are no crashes to count, so nothing is looked up.
const PA = { west: -80.53, south: 39.71, east: -74.68, north: 42.27 };
export const inPennsylvania = ([lon, lat]: [number, number]) =>
  lon >= PA.west && lon <= PA.east && lat >= PA.south && lat <= PA.north;

/** A circle of `miles` around a point, as map coordinates (for the dashed outline on the map). */
export function circle([lon, lat]: [number, number], miles: number, steps = 64): [number, number][] {
  const dLat = miles / 69, dLon = miles / (69 * Math.cos((lat * Math.PI) / 180));
  return Array.from({ length: steps + 1 }, (_, i) => {
    const t = (i / steps) * 2 * Math.PI;
    return [lon + dLon * Math.cos(t), lat + dLat * Math.sin(t)] as [number, number];
  });
}
