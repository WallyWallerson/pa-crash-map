// Small page helpers shared by the map, the charts and the side panels.

export async function loadJson<T>(path: string): Promise<T> {
  const res = await fetch(path);
  if (!res.ok) throw new Error(`Couldn't load ${path} (${res.status})`);
  return res.json();
}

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
