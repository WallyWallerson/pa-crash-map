// Joins the hexagons of nearly empty areas into bigger shapes, so the map has fewer holes there. Busy areas keep the normal size.
// Only used by the example page (hex-examples.html) for now.
//
// A hexagon and its 6 neighbors make a "flower" of 7, and flowers fit together with no gaps, just like single hexagons.
// So no crash is counted twice or lost, which would happen with real bigger hexagons: those don't line up with the small ones.
import { hexBoundary } from "./hexgrid";
import type { HexCuts } from "./look";

type Cell = [q: number, r: number];
export type MergedHex = { crashes: number; cells: number }; // cells: how many normal hexagons were joined (1 = a normal one)

const FLOWER: Cell[] = [[0, 0], [1, 0], [0, 1], [-1, 1], [-1, 0], [0, -1], [1, -1]];
const idOf = ([q, r]: Cell) => `${q},${r}`;
const cellOf = (id: string) => id.split(",").map(Number) as Cell;

/** The flower a hexagon belongs to. Flowers are numbered like hexagons: "1,0" is next to "0,0". */
export function flowerOf([q, r]: Cell): Cell {
  const [mq, mr] = FLOWER.map(([dq, dr]) => [q + dq, r + dr]).find(([a, b]) => (3 * a + b) % 7 === 0)!; // the flower's middle
  return [(3 * mq + mr) / 7, (2 * mr - mq) / 7];
}
/** The 7 hexagons in a flower. */
export const petals = ([i, j]: Cell): Cell[] => FLOWER.map(([dq, dr]) => [2 * i - j + dq, i + 3 * j + dr]);

const around = ([q, r]: Cell) => FLOWER.slice(1).map(([dq, dr]) => idOf([q + dq, r + dr]));

/** Is a hexagon at least partly inside the state? hexcuts lists every hexagon around the state that isn't completely inside it. */
function insideTest(cuts: HexCuts) {
  const cells = Object.keys(cuts).map(cellOf);
  const range = (values: number[]) => [values.reduce((a, b) => Math.min(a, b)), values.reduce((a, b) => Math.max(a, b))];
  const [south, north] = range(cells.map(([, r]) => r)), [west, east] = range(cells.map(([q, r]) => q + r / 2));
  return ([q, r]: Cell) => cuts[idOf([q, r])] !== null && r >= south && r <= north && q + r / 2 >= west && q + r / 2 <= east;
}

/** Joins the blank hexagons of a flower with its quiet ones (fewer than `busy` crashes). Busy hexagons always stay as they are, and so
 *  does a flower without blanks. A flower with nothing but blanks joins the smallest shape next to it, until no empty one is left.
 *  Returns groups of hexagon ids; a group of 1 is a normal hexagon. */
export function mergeBlank(totals: Map<string, { crashes: number }>, cuts: HexCuts, busy: number): { ids: string[]; crashes: number }[] {
  const inside = insideTest(cuts);
  const group = (cells: Cell[]) => ({ ids: cells.map(idOf), crashes: cells.reduce((sum, c) => sum + (totals.get(idOf(c))?.crashes ?? 0), 0) });
  type Group = ReturnType<typeof group>;
  const single: Group[] = [], joined = new Map<string, Group>(); // joined: by flower
  // every flower in the state, starting from the ones with crashes and walking to their neighbors
  const flowers = new Set([...totals.keys()].map((id) => idOf(flowerOf(cellOf(id)))));
  for (const id of flowers) { // a Set also visits what is added on the way
    const flower = cellOf(id), cells = petals(flower).filter(inside);
    if (!cells.length) continue;
    for (const next of around(flower)) flowers.add(next);
    const all = cells.map((c) => group([c])), quiet = cells.filter((_, i) => all[i].crashes < busy);
    if (all.every((g) => g.crashes)) { single.push(...all); continue; }
    single.push(...all.filter((g) => g.crashes >= busy));
    joined.set(id, group(quiet));
  }
  let empty = [...joined].filter(([, g]) => !g.crashes);
  for (let before = Infinity; empty.length && empty.length < before;) {
    before = empty.length;
    const moves = empty.map(([id, g]) => ({ id, g, to: around(cellOf(id)).map((n) => joined.get(n)).filter((n) => n?.crashes).sort((x, y) => x!.ids.length - y!.ids.length)[0] }));
    for (const { id, g, to } of moves) if (to) { to.ids.push(...g.ids); joined.set(id, to); }
    empty = moves.filter((m) => !m.to).map((m) => [m.id, m.g]);
  }
  return [...single, ...new Set(joined.values())].filter((g) => g.crashes > 0);
}

/** One outline around a group of hexagons: every side that two of them share is dropped, and the rest are joined into rings. */
export function groupShape(ids: string[], res: number, cuts: HexCuts): GeoJSON.MultiPolygon {
  const whole = (id: string): GeoJSON.Position[][] => [hexBoundary(id, res)];
  const rings = ids.flatMap((id) => {
    const cut = cuts[id];
    return !cut ? whole(id) : cut.type === "Polygon" ? cut.coordinates : (cut as GeoJSON.MultiPolygon).coordinates.flat();
  });
  if (ids.length === 1) return { type: "MultiPolygon", coordinates: rings.map((ring) => [ring]) };
  const sides = new Map<string, Set<string>>(); // corner -> the corners its sides go to
  for (const ring of rings) {
    // corners rounded to about 10 m, as in the hexcuts files, so neighbors' corners match
    const corners = ring.map((p) => p.map((v) => v.toFixed(4)).join(",")).filter((p, i, all) => p !== all[i - 1]);
    const area = ring.slice(1).reduce((sum, [x, y], i) => sum + ring[i][0] * y - x * ring[i][1], 0);
    if (area < 0) corners.reverse(); // all the same way around, so a shared side is walked once each way
    corners.slice(1).forEach((to, i) => {
      const from = corners[i];
      if (sides.get(to)?.delete(from)) return;
      sides.set(from, (sides.get(from) ?? new Set()).add(to));
    });
  }
  const shapes: GeoJSON.Position[][][] = [];
  for (const [start, ends] of sides) {
    while (ends.size) {
      const ring = [start];
      do {
        const next = sides.get(ring[ring.length - 1])!, to = next.values().next().value!;
        next.delete(to);
        ring.push(to);
      } while (ring[ring.length - 1] !== start);
      shapes.push([ring.map((p) => p.split(",").map(Number))]); // shortcut: a hole would be filled in; that needs a busy hexagon with one joined shape all around it
    }
  }
  return { type: "MultiPolygon", coordinates: shapes };
}

export const mergedShapes = (res: number, totals: Map<string, { crashes: number }>, cuts: HexCuts, busy: number): GeoJSON.FeatureCollection<GeoJSON.MultiPolygon, MergedHex> => ({
  type: "FeatureCollection",
  features: mergeBlank(totals, cuts, busy).map(({ ids, crashes }) =>
    ({ type: "Feature", properties: { crashes, cells: ids.length }, geometry: groupShape(ids, res, cuts) })),
});
