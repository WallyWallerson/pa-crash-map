// Draws the flat-map hexagons made by pipeline/hexgrid.py (same math: keep the two files in step).
// They're laid out on the flat web map itself, so every hexagon is straight, pointy side up, in neat rows.

const EARTH_RADIUS = 6378137; // meters, the Web Mercator number every web map uses
/** Middle-to-corner size of each hexagon size in flat-map meters (5 = biggest, 7 = smallest). */
export const HEX_SIZES: Record<number, number> = { 5: 13000, 6: 4900, 7: 1850 };

/** A hexagon's area on the flat map, in km² (the same everywhere; on the ground it covers less, the further north the less). */
export const hexFlatKm2 = (res: number) => (1.5 * Math.sqrt(3) * HEX_SIZES[res] ** 2) / 1e6;

/** The 6 corners of hexagon "q,r", plus the first one again to close the shape, as [longitude, latitude]. */
export function hexBoundary(id: string, res: number): [number, number][] {
  const [q, r] = id.split(",").map(Number);
  const size = HEX_SIZES[res];
  const cx = size * Math.sqrt(3) * (q + r / 2); // the hexagon's middle on the flat map
  const cy = size * 1.5 * r;
  const ring: [number, number][] = [];
  for (let i = 0; i <= 6; i++) {
    const angle = (Math.PI / 3) * i + Math.PI / 6; // corners at 30°, 90°, 150°...: a corner points straight up
    const x = cx + size * Math.cos(angle);
    const y = cy + size * Math.sin(angle);
    // flat-map meters back to longitude/latitude
    ring.push([(x / EARTH_RADIUS) * (180 / Math.PI), (2 * Math.atan(Math.exp(y / EARTH_RADIUS)) - Math.PI / 2) * (180 / Math.PI)]);
  }
  return ring;
}
