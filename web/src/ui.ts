// Small page helpers shared by the map, the charts and the side panels.

declare const __BUILD__: string; // set in vite.config.ts
/** A data file's address with this build's tag (?v=...). The files keep their names on every publish, and
 *  browsers keep copies for a while: without the tag, new code could read an old copy and break. */
export const fresh = (path: string) => `${path}?v=${__BUILD__}`;

export async function loadJson<T>(path: string): Promise<T> {
  const res = await fetch(fresh(path));
  if (!res.ok) throw new Error(`Couldn't load ${path} (${res.status})`);
  return res.json();
}

const loaded = new Map<string, Promise<unknown>>();
/** Like loadJson, but each file is downloaded once and kept. A failed download is forgotten, so the next try
 *  downloads it again instead of failing forever (say, after a phone loses signal for a moment). */
export function loadOnce<T>(path: string): Promise<T> {
  if (!loaded.has(path)) loaded.set(path, loadJson<T>(path).catch((err) => { loaded.delete(path); throw err; }));
  return loaded.get(path) as Promise<T>;
}

/** "2024" or "2021–2025". */
export const yearsText = (s: { from: number; to: number }) => (s.from === s.to ? `${s.from}` : `${s.from}–${s.to}`);

export const $ = <T extends HTMLElement>(id: string) => document.getElementById(id) as T;

/** Makes a page element. Text always goes in as text (never as HTML), so data can't turn into code. */
export function el<K extends keyof HTMLElementTagNameMap>(tag: K, props: Partial<HTMLElementTagNameMap[K]> = {}, ...kids: (Node | string)[]) {
  const node = Object.assign(document.createElement(tag), props);
  node.append(...kids);
  return node;
}

export const fmt = (n: number) => n.toLocaleString("en-US");

/** DuckDB in the browser, loaded the first time it's needed (8 MB), so the map itself loads faster. */
export const query = async (years: number[], sql: string) => (await import("./db")).query(years, sql);
