// Where the crash dots' map tiles are read from. Each year is one big .pmtiles file, and the map asks for small pieces.
// GitHub Pages can send a piece of a file. Cloudflare Pages can't be counted on for that, so its build
// (`npm run build:cloudflare`) cuts each file into parts (scripts/split.mjs), and this file fetches the parts it needs.
import { addProtocol } from "maplibre-gl";
import { PMTiles, Protocol, type Source } from "pmtiles";
import { fresh } from "./ui";

export const PART_BYTES = 131072; // the same number is in scripts/split.mjs

const protocol = new Protocol();
addProtocol("pmtiles", protocol.tile);

/** Reads bytes `offset` to `offset + length` of a file that was cut into parts called <file>/0, <file>/1, ... */
export async function readParts(getPart: (n: number) => Promise<Uint8Array>, offset: number, length: number): Promise<ArrayBuffer> {
  const first = Math.floor(offset / PART_BYTES), last = Math.floor((offset + length - 1) / PART_BYTES);
  const parts = await Promise.all(Array.from({ length: last - first + 1 }, (_, i) => getPart(first + i)));
  const bytes = new Uint8Array(length);
  let filled = 0;
  parts.forEach((part, i) => {
    const piece = part.subarray(i === 0 ? offset - first * PART_BYTES : 0).subarray(0, length - filled);
    bytes.set(piece, filled);
    filled += piece.length;
  });
  return bytes.buffer.slice(0, filled); // shorter when the file ends first
}

/** The map source address for one tile file, like "tiles/ma/2024.pmtiles". */
export function tileUrl(file: string): string {
  const url = new URL(fresh(file), document.baseURI).href;
  if (import.meta.env.MODE === "cloudflare" && !protocol.get(url)) {
    const getPart = async (n: number) => {
      const res = await fetch(fresh(`${file}/${n}`));
      if (res.status === 404 && n > 0) return new Uint8Array(); // past the end: the first read asks for a fixed size
      if (!res.ok) throw new Error(`Couldn't load the map's dots (${res.status})`);
      return new Uint8Array(await res.arrayBuffer());
    };
    const source: Source = { getKey: () => url, getBytes: async (offset, length) => ({ data: await readParts(getPart, offset, length) }) };
    protocol.add(new PMTiles(source));
  }
  return `pmtiles://${url}`;
}
