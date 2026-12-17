// The right-hand panel (Stage 6): charts, the place report card, compare, and guided tours.
// Every number follows the years and filters in the left panel. With no filters on, numbers come from the
// small ready-made summary files; with filters (or for one place), DuckDB counts them in the browser.
import type { GeoJSONSource, LngLatBoundsLike, MapLibreMap } from "maplibre-gl";
import type { Codes } from "./card";
import { bars, clock, columns } from "./charts";
import { isFiltered, parseState, whereSql, type Measure, type State } from "./state";
import { colorBreaks, sumTable, toCsv, type Table, type Totals } from "./stats";
import { $, el, fmt, loadJson, query } from "./ui";

export type Ctx = {
  map: MapLibreMap;
  codes: Codes;
  years: number[];
  places: Table;
  getState: () => State;
  setState: (change: Partial<State>) => void;
  measureWords: Record<Measure, string>;
};

// Which summary file (and columns) answers each kind of question, and the same question for DuckDB.
type Spec = { file: string; part?: string; json: string[]; sql: string[] };
const SPECS = {
  year: { file: "by_year", json: ["year"], sql: ["year"] },
  month: { file: "by_month", json: ["month"], sql: ["month"] },
  clock: { file: "by_hour_day", json: ["day_of_week", "hour"], sql: ["day_of_week", "hour"] },
  county: { file: "by_county", json: ["county"], sql: ["county"] },
  weather: { file: "by_conditions", part: "weather", json: ["code"], sql: ["weather1"] },
  illumination: { file: "by_conditions", part: "lighting", json: ["code"], sql: ["illumination"] },
  road_condition: { file: "by_conditions", part: "road_surface", json: ["code"], sql: ["road_condition"] },
  collision_type: { file: "by_conditions", part: "collision_type", json: ["code"], sql: ["collision_type"] },
} satisfies Record<string, Spec>;
const CONDITIONS = { collision_type: "Type of crash", weather: "Weather", illumination: "Lighting", road_condition: "Road surface" };
type Condition = keyof typeof CONDITIONS;
const MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];

const range = (from: number, to: number) => Array.from({ length: to - from + 1 }, (_, i) => from + i);
const files = new Map<string, Promise<unknown>>();
const cached = <T,>(path: string) => (files.get(path) ?? files.set(path, loadJson<T>(path)).get(path)!) as Promise<T>;

/** Totals grouped by a spec's columns, for years from..to with the filters, plus `where` (one place). */
async function grouped(spec: Spec, s: State, from: number, to: number, where = ""): Promise<Map<string, Totals>> {
  if (!isFiltered(s) && !where) {
    const file = await cached<Table | Record<string, Table>>(`/data/${spec.file}.json`);
    return sumTable(spec.part ? (file as Record<string, Table>)[spec.part] : (file as Table), from, to, spec.json);
  }
  const cols = spec.sql.join(", ");
  const rows = await query(range(from, to), `select ${cols}, count(*)::int as crashes,
    coalesce(sum(fatal_count), 0)::int as deaths, coalesce(sum(serious_injury_count), 0)::int as serious_injuries
    from crashes where ${whereSql(s)} ${where ? `and ${where}` : ""} group by all`);
  return new Map(rows.map((r) => [spec.sql.map((c) => r[c] ?? "").join(","), r as unknown as Totals]));
}

const total = (m: Map<string, Totals>) => [...m.values()].reduce(
  (a, t) => ({ crashes: a.crashes + t.crashes, deaths: a.deaths + t.deaths, serious_injuries: a.serious_injuries + t.serious_injuries }),
  { crashes: 0, deaths: 0, serious_injuries: 0 });

/** 7 x 24 numbers for the crash clock (crashes with an unknown day or hour are left out). */
function clockGrid(m: Map<string, Totals>, measure: Measure): number[][] {
  const grid = Array.from({ length: 7 }, () => Array<number>(24).fill(0));
  for (const [key, t] of m) {
    const [day, hour] = key.split(",");
    if (hour !== "" && Number(day) >= 1 && Number(day) <= 7) grid[Number(day) - 1][Number(hour)] = t[measure];
  }
  return grid;
}

export function initInsights(ctx: Ctx) {
  const { map, codes } = ctx;
  const panel = $<HTMLDetailsElement>("insights");
  const tabs = ["charts", "place", "compare", "tours"] as const;
  type Tab = (typeof tabs)[number];
  let tab: Tab = "charts";
  let place: { kind: "county" | "town"; code: number } | null = null;
  let condition: Condition = "collision_type";
  let perPerson = false;
  let renderId = 0;

  // ----- places: names and 2020 population (U.S. Census Bureau) -----
  const placeInfo = new Map<string, { name: string; population: number; box: LngLatBoundsLike }>();
  for (const [kind, code, name, population, w, s, e, n] of ctx.places.rows) {
    const county = kind === "county" ? code : Math.floor((code as number) / 1000); // town 2301 is in county 2
    const full = kind === "county" ? `${name} County` : `${name}, ${codes.county?.[String(county)]} County`;
    placeInfo.set(`${kind}:${code}`, { name: full, population: population as number, box: [w, s, e, n] as LngLatBoundsLike });
  }
  const countyItems = ctx.places.rows.filter((r) => r[0] === "county")
    .map((r) => ({ code: r[1] as number, name: `${r[2]} County` })).sort((a, b) => a.name.localeCompare(b.name));

  // ----- tabs -----
  for (const t of tabs) {
    const b = $(`tab-${t}-button`);
    b.onclick = () => { tab = t; panel.open = true; void update(); };
  }
  panel.addEventListener("toggle", () => { if (panel.open) void update(); });

  async function update(): Promise<void> {
    const id = ++renderId;
    const isCurrent = () => id === renderId;
    for (const t of tabs) {
      $(`tab-${t}-button`).setAttribute("aria-pressed", String(t === tab));
      $(`tab-${t}`).hidden = t !== tab;
    }
    $("tab-place-button").hidden = !place;
    if (!panel.open) return;
    const box = $(`tab-${tab}`);
    const status = $("insights-status");
    const slow = setTimeout(() => { status.textContent = "Counting… (the first time loads an 8 MB engine)"; }, 400);
    try {
      const content = await (tab === "charts" ? chartsTab() : tab === "place" ? placeTab() : tab === "compare" ? compareTab() : toursTab());
      if (isCurrent()) { box.replaceChildren(...content); status.textContent = ""; }
    } catch (err) {
      console.error(err);
      if (isCurrent()) status.textContent = `Something went wrong: ${(err as Error).message}`;
    } finally {
      clearTimeout(slow);
    }
  }

  const words = (s: State) => ctx.measureWords[s.show];
  const yearsText = (s: State) => (s.from === s.to ? `${s.from}` : `${s.from}–${s.to}`);
  const filteredNote = (s: State) => (isFiltered(s) ? " (matching your filters)" : "");

  /** Crashes and deaths per year (or per month when only one year is chosen). `years` reuses a per-year query already made. */
  async function timeCharts(s: State, where = "", years?: Promise<Map<string, Totals>>): Promise<HTMLElement[]> {
    const byMonth = s.from === s.to;
    const m = await (byMonth ? grouped(SPECS.month, s, s.from, s.to, where) : years ?? grouped(SPECS.year, s, s.from, s.to, where));
    const keys = byMonth ? range(1, 12) : range(s.from, s.to);
    const items = (measure: Measure) => keys.map((k) => ({ label: byMonth ? MONTHS[k - 1] : `’${String(k).slice(2)}`, value: m.get(String(k))?.[measure] ?? 0 }));
    const per = byMonth ? `per month, ${s.from}` : "per year";
    return [columns(`Crashes ${per}`, items("crashes"), "crashes"), columns(`Deaths ${per}`, items("deaths"), "deaths")];
  }

  /** The crash clock, with a line saying how many crashes it leaves out because their hour wasn't recorded. */
  function clockChart(s: State, m: Map<string, Totals>): HTMLElement {
    const grid = clockGrid(m, s.show);
    const chart = clock(`Crash clock: ${words(s).toLowerCase()} by day and hour`, grid, words(s).toLowerCase());
    const missing = total(m)[s.show] - grid.flat().reduce((a, v) => a + v, 0);
    if (missing > 0) chart.append(el("p", { className: "muted", textContent: `Not shown: ${fmt(missing)} ${words(s).toLowerCase()} with no recorded hour.` }));
    return chart;
  }

  async function conditionChart(s: State, where = "", picker = true): Promise<HTMLElement> {
    const m = await grouped(SPECS[condition], s, s.from, s.to, where);
    const items = [...m].map(([code, t]) => ({ label: codes[condition]?.[code] ?? "Not recorded", value: t[s.show] }))
      .filter((i) => i.value > 0).sort((a, b) => b.value - a.value).slice(0, 8);
    const chart = bars(`${words(s)} by ${CONDITIONS[condition].toLowerCase()}`, items, words(s).toLowerCase());
    if (picker) {
      const select: HTMLSelectElement = document.createElement("select");
      for (const [k, v] of Object.entries(CONDITIONS)) select.add(new Option(v, k, false, k === condition));
      select.addEventListener("change", () => { condition = select.value as Condition; void update(); });
      select.setAttribute("aria-label", "What to group the bars by");
      chart.querySelector("h3")?.after(select);
    }
    return chart;
  }

  async function chartsTab(): Promise<HTMLElement[]> {
    const s = ctx.getState();
    const [time, clockData, cond, counties] = await Promise.all([
      timeCharts(s), grouped(SPECS.clock, s, s.from, s.to), conditionChart(s), grouped(SPECS.county, s, s.from, s.to)]);
    const nYears = s.to - s.from + 1;
    const leaders = [...counties].map(([code, t]) => {
      const pop = placeInfo.get(`county:${code}`)?.population ?? 0;
      // per 100,000 people a year: the usual way to compare places of different sizes
      const value = perPerson ? Math.round((t[s.show] / nYears / pop) * 1e6) / 10 : t[s.show];
      return { label: codes.county?.[code] ?? code, value, key: code };
    }).sort((a, b) => b.value - a.value).slice(0, 10);
    const perInput: HTMLInputElement = document.createElement("input");
    perInput.type = "checkbox";
    perInput.checked = perPerson;
    perInput.addEventListener("change", () => { perPerson = perInput.checked; void update(); });
    const perBox = el("label", { className: "check" }, perInput, " Per 100,000 people a year");
    const board = bars(`Top 10 counties by ${words(s).toLowerCase()}${perPerson ? " per 100,000 people a year" : ""}`, leaders,
      perPerson ? `${words(s).toLowerCase()} per 100,000 people a year` : words(s).toLowerCase(),
      (item) => openPlace("county", Number(item.key)));
    board.querySelector("h3")!.after(perBox);
    return [
      el("p", { className: "muted", textContent: `${yearsText(s)}, all of Pennsylvania${filteredNote(s)}. Click a county for its report card.` }),
      ...time,
      clockChart(s, clockData),
      cond, board,
      el("p", { className: "muted", textContent: "Population: 2020 Census (U.S. Census Bureau)." }),
    ];
  }

  // ----- the place report card (a town or a county) -----
  function openPlace(kind: "county" | "town", code: number) {
    place = { kind, code };
    tab = "place";
    panel.open = true;
    map.fitBounds(placeInfo.get(`${kind}:${code}`)!.box, { padding: clearOfPanels(), maxZoom: 15 });
    void showOutline();
    void update();
  }

  /** Map padding that keeps a place out from behind the panels. On phones the panels sit above and below the map
   *  instead. On middle-sized screens there's no room between both panels, so the Explore panel is folded away
   *  (one click opens it again). */
  function clearOfPanels() {
    if (innerWidth <= 640) return 40;
    const explore = $<HTMLDetailsElement>("panel");
    const padding = () => {
      const left = explore.getBoundingClientRect();
      return { left: explore.open ? left.right + 20 : 20, right: innerWidth - panel.getBoundingClientRect().left + 20,
        top: explore.open ? 60 : left.bottom + 20, bottom: 30 };
    };
    const room = (p: { left: number; right: number }) => innerWidth - p.left - p.right >= 200;
    if (!room(padding())) explore.open = false;
    return room(padding()) ? padding() : 40;
  }

  async function showOutline() {
    const empty: GeoJSON.FeatureCollection = { type: "FeatureCollection", features: [] };
    let shape = empty;
    if (place?.kind === "town") {
      const towns = await cached<GeoJSON.FeatureCollection>("/data/towns.geojson"); // 0.6 MB, only loaded now
      shape = { type: "FeatureCollection", features: towns.features.filter((f) => f.properties?.code === place!.code) };
    }
    const source = map.getSource<GeoJSONSource>("place");
    if (source) source.setData(shape);
    else if (shape.features.length) {
      map.addSource("place", { type: "geojson", data: shape });
      // a dark line under a white dashed one, so the border shows on both the dark and the light map
      map.addLayer({ id: "place-casing", type: "line", source: "place", paint: { "line-color": "#000", "line-width": 4.5, "line-opacity": 0.7 } });
      map.addLayer({ id: "place", type: "line", source: "place", paint: { "line-color": "#fff", "line-width": 2.5, "line-dasharray": [2, 1] } });
    }
  }

  async function placeTab(): Promise<HTMLElement[]> {
    if (!place) return [];
    const s = ctx.getState();
    const info = placeInfo.get(`${place.kind}:${place.code}`)!;
    const where = `${place.kind === "county" ? "county" : "municipality"} = ${Math.trunc(place.code)}`;
    const years = range(s.from, s.to);
    const hereByYear = grouped(SPECS.year, s, s.from, s.to, where); // asked once, used by the facts and the year charts
    const [time, clockData, cond, here, state, streets] = await Promise.all([
      timeCharts(s, where, hereByYear), grouped(SPECS.clock, s, s.from, s.to, where), conditionChart(s, where, false),
      hereByYear, grouped(SPECS.year, s, s.from, s.to),
      query(years, `select street, count(*)::int as n from crashes where ${whereSql(s)} and ${where}
                    and street is not null group by 1 order by 2 desc, 1 limit 5`),
    ]);
    const t = total(here), pa = total(state);
    const paPeople = ctx.places.rows.filter((r) => r[0] === "county").reduce((a, r) => a + (r[3] as number), 0);
    const perYear = (n: number, people: number, per: number) => ((n / years.length / people) * per).toFixed(1);
    const facts = el("ul", { className: "facts" },
      el("li", {}, el("strong", { textContent: fmt(t.crashes) }), ` crashes, `, el("strong", { textContent: fmt(t.deaths) }),
        ` deaths and `, el("strong", { textContent: fmt(t.serious_injuries) }), ` serious injuries in ${yearsText(s)}${filteredNote(s)}.`),
      el("li", { textContent: `${perYear(t.crashes, info.population, 1000)} crashes a year per 1,000 people (Pennsylvania: ${perYear(pa.crashes, paPeople, 1000)}).` }),
      el("li", { textContent: `${perYear(t.deaths, info.population, 100000)} deaths a year per 100,000 people (Pennsylvania: ${perYear(pa.deaths, paPeople, 100000)}).` }),
    );
    const streetList = streets.length
      ? bars("Streets with the most crashes", streets.map((r) => ({ label: String(r.street), value: r.n as number })), "crashes")
      : el("p", { className: "muted", textContent: "No street names recorded." });
    const download = el("button", { type: "button", className: "chip", textContent: "Download these crashes (CSV)" });
    download.onclick = () => void downloadCsv(ctx, s, where, `crashes-${info.name.replace(/[^A-Za-z0-9]+/g, "-")}-${s.from}-${s.to}.csv`, download);
    return [
      el("h3", { className: "place-name", textContent: info.name }),
      el("p", { className: "muted", textContent: `${fmt(info.population)} people (2020 Census). People who crash here may live elsewhere, so the per-person numbers are only a rough guide.` }),
      facts, ...time,
      clockChart(s, clockData),
      cond, streetList, download,
    ];
  }

  // ----- compare: two counties or two years -----
  let compare = { mode: "county" as "county" | "year", a: 67, b: 2, yearA: 0, yearB: 0 };
  async function compareTab(): Promise<HTMLElement[]> {
    const s = ctx.getState();
    if (!compare.yearA) compare = { ...compare, yearA: s.from, yearB: s.to };
    const side = async (which: "a" | "b") => {
      if (compare.mode === "county") {
        const code = which === "a" ? compare.a : compare.b;
        const where = `county = ${Math.trunc(code)}`;
        const [y, c] = await Promise.all([grouped(SPECS.year, s, s.from, s.to, where), grouped(SPECS.clock, s, s.from, s.to, where)]);
        return { name: `${codes.county?.[String(code)]} County`, t: total(y), grid: clockGrid(c, s.show), people: placeInfo.get(`county:${code}`)!.population, years: s.to - s.from + 1 };
      }
      const year = which === "a" ? compare.yearA : compare.yearB;
      const [y, c] = await Promise.all([grouped(SPECS.year, s, year, year), grouped(SPECS.clock, s, year, year)]);
      return { name: String(year), t: total(y), grid: clockGrid(c, s.show), people: 0, years: 1 };
    };
    const [A, B] = await Promise.all([side("a"), side("b")]);

    const modeButtons = el("div", { className: "segmented" }, ...(["county", "year"] as const).map((m) => {
      const b = el("button", { type: "button", textContent: m === "county" ? "Two counties" : "Two years",
        onclick: () => { compare.mode = m; void update(); } });
      b.setAttribute("aria-pressed", String(compare.mode === m));
      return b;
    }));
    const picker = (which: "a" | "b") => {
      const sel: HTMLSelectElement = document.createElement("select"); // el() makes TypeScript give up on select boxes
      if (compare.mode === "county") {
        for (const c of countyItems) sel.append(el("option", { value: String(c.code), textContent: c.name, selected: c.code === compare[which] }));
        sel.onchange = () => { compare[which] = Number(sel.value); void update(); };
      } else {
        const key = which === "a" ? "yearA" : "yearB";
        for (const y of ctx.years) sel.append(el("option", { value: String(y), textContent: String(y), selected: y === compare[key] }));
        sel.onchange = () => { compare[key] = Number(sel.value); void update(); };
      }
      sel.setAttribute("aria-label", which === "a" ? "First to compare" : "Second to compare");
      return sel;
    };
    const row = (label: string, f: (x: typeof A) => string) => el("tr", {}, el("th", { scope: "row", textContent: label }),
      el("td", { textContent: f(A) }), el("td", { textContent: f(B) }));
    const table = el("table", { className: "compare" },
      el("thead", {}, el("tr", {}, el("th"), el("th", { scope: "col", textContent: A.name }), el("th", { scope: "col", textContent: B.name }))),
      el("tbody", {},
        row("Crashes", (x) => fmt(x.t.crashes)), row("Deaths", (x) => fmt(x.t.deaths)), row("Serious injuries", (x) => fmt(x.t.serious_injuries)),
        row("Deaths per 1,000 crashes", (x) => (x.t.crashes ? ((x.t.deaths / x.t.crashes) * 1000).toFixed(1) : "–")),
        ...(compare.mode === "county" ? [row("Crashes a year per 1,000 people", (x) => ((x.t.crashes / x.years / x.people) * 1000).toFixed(1))] : [])));
    const shared = colorBreaks([...A.grid.flat(), ...B.grid.flat()]); // one color scale for both clocks
    return [
      modeButtons,
      el("div", { className: "compare-pick" }, picker("a"), el("span", { textContent: "vs" }), picker("b")),
      el("p", { className: "muted", textContent: compare.mode === "county" ? `${yearsText(s)}${filteredNote(s)}.` : `All of Pennsylvania${filteredNote(s)}.` }),
      table,
      clock(`${A.name}: ${words(s).toLowerCase()} by day and hour`, A.grid, words(s).toLowerCase(), shared),
      clock(`${B.name}: ${words(s).toLowerCase()} by day and hour`, B.grid, words(s).toLowerCase(), shared),
      el("p", { className: "muted", textContent: "Both clocks use the same colors, so a color means the same number in either one." }),
    ];
  }

  // ----- guided tours (numbers come from the data: see pipeline/tours.py) -----
  type Tour = { title: string; summary: string; steps: { text: string; search: string; center: [number, number]; zoom: number }[] };
  let tour: { t: Tour; step: number } | null = null;
  async function toursTab(): Promise<HTMLElement[]> {
    const all = await cached<Tour[]>("/data/tours.json");
    if (!tour) {
      return [el("p", { className: "muted", textContent: "Short stories from the data. Each one moves the map and sets the filters." }),
        ...all.map((t) => el("button", { type: "button", className: "tour", onclick: () => go({ t, step: 0 }) },
          el("strong", { textContent: t.title }), el("span", { textContent: t.summary })))];
    }
    const { t, step } = tour;
    const nav = el("div", { className: "tour-nav" },
      el("button", { type: "button", className: "chip", textContent: "← Back", disabled: step === 0, onclick: () => go({ t, step: step - 1 }) }),
      el("span", { className: "muted", textContent: `${step + 1} of ${t.steps.length}` }),
      step < t.steps.length - 1
        ? el("button", { type: "button", className: "chip", textContent: "Next →", onclick: () => go({ t, step: step + 1 }) })
        : el("button", { type: "button", className: "chip", textContent: "Finish", onclick: () => go(null) }));
    return [el("h3", { className: "place-name", textContent: t.title }), el("p", { textContent: t.steps[step].text }), nav,
      el("button", { type: "button", className: "link", textContent: "End tour", onclick: () => go(null) })];
  }
  function go(next: { t: Tour; step: number } | null) {
    tour = next;
    if (next) {
      const step = next.t.steps[next.step];
      ctx.setState(parseState(step.search, ctx.years)); // parseState checks every value, like a link would be checked
      map.flyTo({ center: step.center, zoom: step.zoom, duration: 2500 });
    }
    void update();
  }

  return {
    update,
    openPlace,
    /** Search picked a place: "county:2" or "town:2301". */
    openByKey: (key: string) => {
      const [kind, code] = key.split(":");
      openPlace(kind as "county" | "town", Number(code));
    },
    placeInfo,
  };
}

// ----- CSV download -----
const CSV_LIMIT = 100_000;
const CSV_COLUMNS: [string, string, string?][] = [ // [column in the file, CSV heading, code table for words]
  ["crn", "penndot_crash_number"], ["year", "year"], ["month", "month"], ["day_of_week", "day_of_week", "day_of_week"],
  ["hour", "hour"], ["county", "county", "county"], ["municipality", "municipality", "municipality"], ["street", "street"],
  ["severity", "worst_injury", "severity"], ["fatal_count", "people_killed"], ["serious_injury_count", "people_seriously_injured"],
  ["vehicle_count", "vehicles"], ["collision_type", "collision_type", "collision_type"], ["weather1", "weather", "weather"],
  ["illumination", "lighting", "illumination"], ["road_condition", "road_surface", "road_condition"], ["lat", "latitude"], ["lon", "longitude"],
];

/** Downloads the crashes matching the filters (and `where`) as a CSV file, with codes turned into words. */
export async function downloadCsv(ctx: Pick<Ctx, "codes">, s: State, where: string, filename: string, button: HTMLButtonElement) {
  const before = button.textContent;
  button.disabled = true;
  button.textContent = "Getting crashes…";
  try {
    const rows = await query(range(s.from, s.to), `select ${CSV_COLUMNS.map(([c]) => c).join(", ")} from crashes
      where ${whereSql(s)} and ${where} order by year, crn limit ${CSV_LIMIT + 1}`);
    if (rows.length > CSV_LIMIT) {
      alert(`That's more than ${fmt(CSV_LIMIT)} crashes. Zoom in, pick fewer years, or add a filter, then try again.`);
      return;
    }
    const csv = toCsv(CSV_COLUMNS.map(([, h]) => h), rows.map((r) => CSV_COLUMNS.map(([c, , table]) =>
      table && r[c] !== null ? ctx.codes[table]?.[String(r[c])] ?? r[c] : r[c])));
    const link = el("a", { href: URL.createObjectURL(new Blob([csv], { type: "text/csv" })), download: filename });
    link.click();
    setTimeout(() => URL.revokeObjectURL(link.href), 10_000);
  } catch (err) {
    console.error(err);
    alert(`Couldn't make the file: ${(err as Error).message}`);
  } finally {
    button.disabled = false;
    button.textContent = before;
  }
}

