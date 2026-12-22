// The right-hand panel (Stage 6): charts, the place report card, compare, and guided tours.
// Every number follows the years and filters in the left panel. With no filters on, numbers come from the
// small ready-made summary files; with filters (or for one place), DuckDB counts them in the browser.
// Everything here is about the one state the page shows (usStates.ts), except Compare's "PA vs MA".
import type { GeoJSONSource, LngLatBoundsLike, MapLibreMap, PaddingOptions } from "maplibre-gl";
import { countyName, type Codes } from "./card";
import { SPOT_FEET, SPOT_MILES, changeText, changeWindows } from "./change";
import { bars, clock, columns } from "./charts";
import { spotPlace, spotRule, type Hotspots, type Spot } from "./hotspots";
import { withinSql } from "./near";
import { milesDriven, perMiles, perPeople, personYears, placePeople, rateText, roundRate, statePeople, type People, type PlacesFile } from "./rates";
import { colorBreaks, noTotals, sumTable, toCsv, type Table, type Totals } from "./stats";
import { MEASURES, MEASURE_ONE, isFiltered, parseState, whereSql, yearRange, type Measure, type State } from "./state";
import { STATES, US, measureSql, sqlValue, type UsState } from "./usStates";
import { $, el, fmt, loadOnce, query, yearsText } from "./ui";

export type Ctx = {
  map: MapLibreMap;
  codes: Codes;
  years: number[];
  places: PlacesFile;
  miles: Table; // [year, county, miles driven a day]
  getState: () => State;
  setState: (change: Partial<State>) => void;
  measureWords: Record<Measure, string>;
  unfinished: number[]; // years still getting reports
  hotspots: Hotspots;
  /** Flies the map to a hot spot (keeping it clear of the panels) and opens its card. */
  goToSpot: (spot: Spot, padding: number | PaddingOptions) => void;
  /** Draws (or, with null, removes) the circle around the Before / after spot. */
  drawSpot: (at: [number, number] | null) => void;
  unfinishedYear: { year: number; share: number }; // the newest year, and how much of it the data covers (0 to 1)
};
type Code = number | string; // PennDOT codes are numbers, MassDOT's are names
const data = (file: string, us: UsState = US) => `${us.dataDir}/${file}`;
const INJURY = US.measures[2];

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

const range = (from: number, to: number) => yearRange({ from, to });

/** Totals grouped by a spec's columns, for years from..to with the filters, plus `where` (one place). */
async function grouped(spec: Spec, s: State, from: number, to: number, where = ""): Promise<Map<string, Totals>> {
  if (!isFiltered(s) && !where) {
    const file = await loadOnce<Table | Record<string, Table>>(data(`${spec.file}.json`));
    return sumTable(spec.part ? (file as Record<string, Table>)[spec.part] : (file as Table), from, to, spec.json);
  }
  const cols = spec.sql.join(", ");
  const rows = await query(range(from, to), `select ${cols}, ${measureSql()}
    from crashes where ${whereSql(s)} ${where ? `and ${where}` : ""} group by all`);
  return new Map(rows.map((r) => [spec.sql.map((c) => r[c] ?? "").join(","), { ...noTotals(), ...r } as Totals]));
}

const total = (m: Map<string, Totals>) => [...m.values()].reduce((a, t) => {
  for (const k of MEASURES) a[k] += t[k];
  return a;
}, noTotals());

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
  const tabs = ["charts", "place", "hotspots", "compare", "tours"] as const;
  type Tab = (typeof tabs)[number];
  let tab: Tab = "charts";
  let place: { kind: "county" | "town"; code: Code } | null = null;
  let condition: Condition = "collision_type";
  let rateMode: "people" | "miles" | "count" = "people"; // the top-10 counties chart: rates by default (Stage 11)
  let renderId = 0;

  // ----- places: names and population (U.S. Census Bureau) -----
  const popFirst = ctx.places.population_years?.[0] ?? 2020;
  const inCountyCol = ctx.places.columns.indexOf("county"); // Massachusetts: the county each town is in
  const placeInfo = new Map<string, { name: string; population: number; people: People | null; box: LngLatBoundsLike }>();
  for (const r of ctx.places.rows) {
    const [kind, code, name, population, w, s, e, n] = r;
    const byYear = placePeople(ctx.places, r)?.byYear;
    // PA: town 2301 is in county 2. MA: places.json names each town's county.
    const county = kind === "county" ? code : inCountyCol >= 0 ? r[inCountyCol] : Math.floor((code as number) / 1000);
    const full = kind === "county" ? countyName(String(name)) : `${name}, ${countyName(String(codes.county?.[String(county)]))}`;
    const people = byYear ? { first: popFirst, byYear: byYear as unknown as number[] } : null;
    placeInfo.set(`${kind}:${code}`, { name: full, population: population as number, people, box: [w, s, e, n] as LngLatBoundsLike });
  }
  const items = (kind: "county" | "town") => ctx.places.rows.filter((r) => r[0] === kind)
    .map((r) => ({ code: r[1] as Code, name: placeInfo.get(`${kind}:${r[1]}`)!.name, people: r[3] as number }))
    .sort((a, b) => a.name.localeCompare(b.name));
  const countyItems = items("county"), townItems = items("town");
  const biggestTowns = townItems.filter((t) => !t.name.startsWith("Outside a town")).sort((a, b) => b.people - a.people);

  // ----- rates (Stage 11): per 10,000 people a year, and per 100 million miles driven (counties only) -----
  const paPeople = statePeople(ctx.places); // pa = the whole state shown
  const milesOf = new Map<string, Map<number, number>>(); // county code -> year -> miles driven a day
  const paMiles = new Map<number, number>();
  for (const [year, county, daily] of ctx.miles.rows as [number, Code, number][]) {
    if (!milesOf.has(String(county))) milesOf.set(String(county), new Map());
    milesOf.get(String(county))!.set(year, daily);
    paMiles.set(year, (paMiles.get(year) ?? 0) + daily);
  }
  const countyWord = US.counties ?? "counties";
  const milesYears = [...paMiles.keys()].sort();
  const milesSpan = `${milesYears[0]}–${milesYears[milesYears.length - 1]}`;
  /** Why there's no rate per mile driven for these years (no US.miles: none for this state yet). */
  const noMilesText = US.miles ? `Rates per mile driven need years in ${milesSpan}.` : `No rates per mile driven for ${US.name} yet.`;
  /** Rate per 10,000 people a year (NaN if the place has no population number). */
  const peopleRate = (n: number, p: People | null, s: { from: number; to: number }) => (p ? perPeople(n, personYears(p, s.from, s.to, ctx.unfinishedYear)) : NaN);
  /** Rate per 100 million miles driven, or null when the state has no miles for one of the years. */
  const milesRate = (n: number, daily: Map<number, number> | undefined, s: { from: number; to: number }) => {
    const m = daily ? milesDriven(daily, s.from, s.to) : null;
    return m === null ? null : perMiles(n, m);
  };
  const { year: newest, share } = ctx.unfinishedYear;
  const RATE_SOURCES = "Population: U.S. Census Bureau (the April 2020 count, then its yearly estimates; years before 2020 " +
    "use the 2020 count, years after the last estimate use that one)." +
    (US.miles ? ` Miles driven: ${US.milesSource}, all public roads in each county${US.counties ? " or city" : ""}, ${milesSpan}.` : "") +
    (share < 1 ? ` ${newest} isn't over: rates count ${Math.round(share * 100)}% of that year, the part that had passed when the ` +
      "data was downloaded. Its latest crashes may still be missing, so its rate can still be a little low." : "");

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
    const spotShown = panel.open && tab === "compare" && compare.mode === "change" ? changeSpot : null;
    if (spotShown !== spotDrawn) ctx.drawSpot((spotDrawn = spotShown)?.at ?? null);
    if (!panel.open) return;
    const box = $(`tab-${tab}`);
    const status = $("insights-status");
    const slow = setTimeout(() => { if (isCurrent()) status.textContent = "Counting… (the first time loads an 8 MB engine)"; }, 400);
    try {
      const content = await (tab === "charts" ? chartsTab() : tab === "place" ? placeTab() : tab === "hotspots" ? hotspotsTab()
        : tab === "compare" ? compareTab() : toursTab());
      if (isCurrent()) { box.replaceChildren(...content); status.textContent = ""; }
    } catch (err) {
      console.error(err);
      if (isCurrent()) status.textContent = `Something went wrong: ${(err as Error).message}`;
    } finally {
      clearTimeout(slow);
    }
  }

  /** What to say when these years lie on both sides of a change in which crashes the state counts, or [] if they don't. */
  const ruleChangeNote = (from: number, to: number) => (US.ruleChange && Math.min(from, to) <= US.ruleChange.year && Math.max(from, to) >= US.ruleChange.year
    ? [el("p", { className: "muted", textContent: US.ruleChange.text })] : []);

  const words = (s: State) => ctx.measureWords[s.show];
  const filteredNote = (s: State) => (isFiltered(s) ? " (matching your filters)" : "");

  /** Crashes and deaths per year (or per month when only one year is chosen). `years` reuses a per-year query already made. */
  async function timeCharts(s: State, where = "", years?: Promise<Map<string, Totals>>): Promise<HTMLElement[]> {
    const byMonth = s.from === s.to;
    const m = await (byMonth ? grouped(SPECS.month, s, s.from, s.to, where) : years ?? grouped(SPECS.year, s, s.from, s.to, where));
    const keys = byMonth ? range(1, 12) : range(s.from, s.to);
    const items = (measure: Measure) => keys.map((k) => ({ label: byMonth ? MONTHS[k - 1] : `’${String(k).slice(2)}`, value: m.get(String(k))?.[measure] ?? 0 }));
    const per = byMonth ? `per month, ${s.from}` : "per year";
    return [columns(`Crashes ${per}`, items("crashes"), "crashes"), columns(`${ctx.measureWords.deaths} ${per}`, items("deaths"), "deaths"),
      ...ruleChangeNote(s.from, s.to)];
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
      // Maryland's crash table has no weather, so labels.json has none either
      for (const [k, v] of Object.entries(CONDITIONS).filter(([k]) => codes[k])) select.add(new Option(v, k, false, k === condition));
      select.addEventListener("change", () => { condition = select.value as Condition; void update(); });
      select.setAttribute("aria-label", "What to group the bars by");
      chart.querySelector("h3")?.after(select);
    }
    if (US.typeNote && condition === "collision_type") chart.append(el("p", { className: "muted", textContent: US.typeNote }));
    return chart;
  }

  async function chartsTab(): Promise<HTMLElement[]> {
    const s = ctx.getState();
    const [time, clockData, cond, counties] = await Promise.all([
      timeCharts(s), grouped(SPECS.clock, s, s.from, s.to), conditionChart(s), grouped(SPECS.county, s, s.from, s.to)]);
    // Rates compare places of different sizes; counts show where the most crashes are (Stage 11)
    const milesOk = milesDriven(paMiles, s.from, s.to) !== null;
    const mode = rateMode === "miles" && !milesOk ? "people" : rateMode;
    const unit = { people: " a year per 10,000 people", miles: " per 100 million miles driven", count: "" }[mode];
    const leaders = [...counties].map(([code, t]) => {
      const n = t[s.show];
      const value = mode === "count" ? n : mode === "people" ? peopleRate(n, placeInfo.get(`county:${code}`)?.people ?? null, s)
        : milesRate(n, milesOf.get(code), s)!;
      return { label: codes.county?.[code] ?? code, value: mode === "count" ? value : roundRate(value), key: code };
    }).filter((i) => i.label !== "" && Number.isFinite(i.value)) // "": MassDOT crashes with no county
      .sort((a, b) => b.value - a.value).slice(0, 10);
    const modeButtons = el("div", { className: "segmented" }, ...(["people", "miles", "count"] as const).map((m) => {
      const b = el("button", { type: "button", textContent: { people: "Per 10,000 people", miles: "Per miles driven", count: "Number" }[m],
        onclick: () => { rateMode = m; void update(); } });
      b.setAttribute("aria-pressed", String(mode === m));
      if (m === "miles" && !milesOk) {
        b.disabled = true;
        b.title = US.miles ? `Miles driven are here for ${milesSpan} only` : noMilesText;
      }
      return b;
    }));
    const board = bars(`Top 10 ${countyWord} by ${words(s).toLowerCase()}${unit}`, leaders, `${words(s).toLowerCase()}${unit}`,
      (item) => openPlace("county", US.key === "pa" ? Number(item.key) : String(item.key)));
    board.querySelector("h3")!.after(modeButtons);
    if (!milesOk) modeButtons.after(el("p", { className: "muted", textContent: noMilesText }));
    return [
      el("p", { className: "muted", textContent: `${yearsText(s)}, all of ${US.name}${filteredNote(s)}. Click a ${US.counties ? "county or city" : "county"} for its report card.` }),
      ...time,
      clockChart(s, clockData),
      cond, board,
      el("p", { className: "muted", textContent: RATE_SOURCES }),
    ];
  }

  // ----- the place report card (a town or a county) -----
  function openPlace(kind: "county" | "town", code: Code) {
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
      const towns = await loadOnce<GeoJSON.FeatureCollection>(data("towns.geojson")); // 0.6 MB, only loaded now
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
    const where = `${place.kind === "county" ? "county" : "municipality"} = ${sqlValue(place.code)}`;
    const years = range(s.from, s.to);
    const hereByYear = grouped(SPECS.year, s, s.from, s.to, where); // asked once, used by the facts and the year charts
    const [time, clockData, cond, here, state, streets] = await Promise.all([
      timeCharts(s, where, hereByYear), grouped(SPECS.clock, s, s.from, s.to, where), conditionChart(s, where, false),
      hereByYear, grouped(SPECS.year, s, s.from, s.to),
      query(years, `select street, count(*)::int as n from crashes where ${whereSql(s)} and ${where}
                    and street is not null group by 1 order by 2 desc, 1 limit 5`),
    ]);
    const t = total(here), pa = total(state); // pa = the whole state
    const injuryWords = t[INJURY] === 1 ? MEASURE_ONE[INJURY] : ctx.measureWords[INJURY].toLowerCase();
    const deathWords = ctx.measureWords.deaths.toLowerCase();
    const isCounty = place.kind === "county";
    const placeMiles = isCounty ? milesOf.get(String(place.code)) : undefined;
    const [hereMiles, paMilesRate] = [milesRate(t.crashes, placeMiles, s), milesRate(pa.crashes, paMiles, s)];
    const rateFacts = [
      info.people && el("li", { textContent: `${rateText(peopleRate(t.crashes, info.people, s))} crashes and ` +
        `${rateText(peopleRate(t.deaths, info.people, s))} ${deathWords} a year per 10,000 people (${US.name}: ` +
        `${rateText(peopleRate(pa.crashes, paPeople, s))} and ${rateText(peopleRate(pa.deaths, paPeople, s))}).` }),
      !US.miles ? el("li", { textContent: noMilesText })
        : !isCounty ? el("li", { textContent: `No rate per mile driven: miles driven are counted for whole ${countyWord}, not towns.` })
        : hereMiles === null ? el("li", { textContent: noMilesText })
        : el("li", { textContent: `${rateText(hereMiles)} crashes and ${rateText(milesRate(t.deaths, placeMiles, s)!)} ${deathWords} per ` +
            `100 million miles driven (${US.name}: ${rateText(paMilesRate!)} and ${rateText(milesRate(pa.deaths, paMiles, s)!)}).` }),
    ].filter((x) => !!x) as HTMLElement[];
    const facts = el("ul", { className: "facts" },
      el("li", {}, el("strong", { textContent: fmt(t.crashes) }), t.crashes === 1 ? " crash, " : " crashes, ",
        el("strong", { textContent: fmt(t.deaths) }), ` ${t.deaths === 1 ? MEASURE_ONE.deaths : deathWords} and `,
        el("strong", { textContent: fmt(t[INJURY]) }), ` ${injuryWords} in ${yearsText(s)}${filteredNote(s)}.`),
      ...rateFacts,
    );
    const streetList = streets.length
      ? bars("Streets with the most crashes", streets.map((r) => ({ label: String(r.street), value: r.n as number })), "crashes")
      : el("p", { className: "muted", textContent: "No street names recorded." });
    const download = el("button", { type: "button", className: "chip", textContent: "Download these crashes (CSV)" });
    download.onclick = () => void downloadCsv(ctx, s, where, `crashes-${info.name.replace(/[^A-Za-z0-9]+/g, "-")}-${s.from}-${s.to}.csv`, download);
    return [
      el("h3", { className: "place-name", textContent: info.name }),
      el("p", { className: "muted", textContent: (info.people ? `${fmt(info.people.byYear[info.people.byYear.length - 1])} people ` +
        `(Census ${info.people.byYear.length > 1 ? "estimate" : "count"}, ${popFirst + info.people.byYear.length - 1}). ` : "") +
        "People who crash here may live elsewhere, so the per-person numbers are only a rough guide. " +
        "Places with few people, like small towns, can swing a lot by chance: a few crashes more or less changes their rate a lot." }),
      facts, ...time,
      clockChart(s, clockData),
      cond, streetList, download,
      el("p", { className: "muted", textContent: RATE_SOURCES }),
    ];
  }

  // ----- compare: two counties, two towns, two years, or Pennsylvania vs Massachusetts -----
  type Mode = "county" | "town" | "year" | "states" | "change";
  const MODE_WORDS: Record<Mode, string> = { county: US.counties ? "Counties, cities" : "Counties", town: "Towns", year: "Years", states: "PA vs MA", change: "Before/after" };
  const compare: { mode: Mode; county: Code[]; town: Code[]; year: number[] } = {
    mode: "county", county: [...US.compareCounties], town: biggestTowns.slice(0, 2).map((t) => t.code), year: [],
  };
  /** One side of a compare. people/daily: for its rates (null/undefined: none); from..to: the years it covers. */
  type Side = { name: string; t: Totals; grid: number[][]; people: People | null; daily?: Map<number, number>; from: number; to: number; has: Measure[] };

  /** One place (county or town) of this state, for the years and filters chosen. */
  async function placeSide(kind: "county" | "town", code: Code, s: State): Promise<Side> {
    const where = `${kind === "county" ? "county" : "municipality"} = ${sqlValue(code)}`;
    const [y, c] = await Promise.all([grouped(SPECS.year, s, s.from, s.to, where), grouped(SPECS.clock, s, s.from, s.to, where)]);
    const info = placeInfo.get(`${kind}:${code}`)!;
    return { name: info.name, t: total(y), grid: clockGrid(c, s.show), people: info.people, from: s.from, to: s.to, has: US.measures,
      daily: kind === "county" ? milesOf.get(String(code)) : undefined };
  }

  /** A whole state from its summary files. Filters aren't used: the states' filters don't mean the same things. */
  async function stateSide(us: UsState, from: number, to: number, show: Measure): Promise<Side> {
    const [y, c, p] = await Promise.all([loadOnce<Table>(data("by_year.json", us)), loadOnce<Table>(data("by_hour_day.json", us)),
      loadOnce<PlacesFile>(data("places.json", us))]);
    return { name: us.name, t: total(sumTable(y, from, to, ["year"])), grid: clockGrid(sumTable(c, from, to, ["day_of_week", "hour"]), show),
      people: statePeople(p), from, to, has: us.measures, daily: us === US && US.miles ? paMiles : undefined };
  }

  // ----- before / after a road change at one spot (decision 86) -----
  type ChangeSpot = { name: string; at: [number, number] };
  let changeSpot: ChangeSpot | null = null, spotDrawn: ChangeSpot | null = null;
  const complete = ctx.years.filter((y) => !ctx.unfinished.includes(y));
  let changeYear = complete[Math.max(0, complete.length - 6)]; // the newest year with 5 complete years after it

  async function changeTab(): Promise<HTMLElement[]> {
    const pick = el("button", { type: "button", className: "chip", textContent: "Use the middle of the map" });
    const hint = el("p", { className: "muted", textContent: "Pick a spot: move the map until an intersection is in the middle, " +
      "then press the button. A hot spot's card has a button for this too." });
    hint.setAttribute("aria-live", "polite");
    pick.onclick = () => {
      if (map.getZoom() < 15) { hint.textContent = "Zoom in closer first, until you can see the intersection."; return; }
      const { lng, lat } = map.getCenter();
      changeSpot = { name: `The spot at ${lat.toFixed(4)}, ${lng.toFixed(4)}`, at: [lng, lat] };
      void update();
    };
    if (!changeSpot) return [modeButtons(), hint, pick];
    const year: HTMLSelectElement = document.createElement("select");
    for (const y of complete.filter((y) => changeWindows(y, complete))) year.add(new Option(String(y), String(y), false, y === changeYear));
    year.onchange = () => { changeYear = Number(year.value); void update(); };
    year.setAttribute("aria-label", "Year of the road change");
    const w = changeWindows(changeYear, complete)!;
    const [rows, all] = await Promise.all([
      query(range(w.before[0], w.after[1]), `select year, ${measureSql()} from crashes
        where location_status = 'ok' and ${withinSql(changeSpot.at, SPOT_MILES)} group by year`),
      loadOnce<Table>(data("by_year.json"))]);
    const here = new Map(rows.map((r) => [String(r.year), { ...noTotals(), ...r } as Totals]));
    const sum = ([from, to]: [number, number]) => total(new Map(range(from, to).map((y) => [String(y), here.get(String(y)) ?? noTotals()])));
    const [b, a] = [sum(w.before), sum(w.after)];
    const [allB, allA] = [w.before, w.after].map(([from, to]) => sumTable(all, from, to, []).get("")!.crashes / w.years);
    const each = (n: number) => (n / w.years).toFixed(1);
    const span = ([from, to]: [number, number]) => yearsText({ from, to });
    const row = (label: string, x: string, y: string) => el("tr", {}, el("th", { scope: "row", textContent: label }),
      el("td", { textContent: x }), el("td", { textContent: y }));
    const table = el("table", { className: "compare" },
      el("thead", {}, el("tr", {}, el("th"), el("th", { scope: "col", textContent: `Before: ${span(w.before)}` }),
        el("th", { scope: "col", textContent: `After: ${span(w.after)}` }))),
      el("tbody", {}, row("Crashes a year", each(b.crashes), each(a.crashes)), row("Crashes", fmt(b.crashes), fmt(a.crashes)),
        row(ctx.measureWords.deaths, fmt(b.deaths), fmt(a.deaths)), row(ctx.measureWords[INJURY], fmt(b[INJURY]), fmt(a[INJURY]))));
    const [hereChange, allChange] = [changeText(b.crashes, a.crashes), changeText(allB, allA)];
    return [
      modeButtons(),
      el("h3", { className: "place-name", textContent: changeSpot.name }),
      el("label", { className: "field" }, el("span", { className: "field-label", textContent: "Year of the road change (you need to know it)" }), year),
      table,
      el("p", { textContent: `Crashes here after ${changeYear}: ${hereChange ?? "nothing to compare, because there were none before"}. ` +
        `All of ${US.name}, same years: ${allChange}.` }),
      columns(`Crashes within ${SPOT_FEET} feet, per year`, range(w.before[0], w.after[1]).map((y) =>
        ({ label: `’${String(y).slice(2)}`, value: here.get(String(y))?.crashes ?? 0 })), "crashes"),
      el("p", { className: "muted", textContent: "This can't show that a road change caused the difference. This site has no data about road " +
        "work or how many cars pass. One spot's numbers also move a lot by chance, and a spot picked because it had many " +
        "crashes often has fewer later even if nothing changed." }),
      ...ruleChangeNote(w.before[0], w.after[1]),
      el("p", { className: "muted", textContent: `Counts every crash ${US.agency} mapped within ${SPOT_FEET} feet of the spot (the dashed circle), so ` +
        `numbers can differ from a hot spot's card. ${changeYear} itself and years still getting reports are left out of the ` +
        "comparison. Your filters aren't used here." }),
      hint, pick,
    ];
  }

  async function compareTab(): Promise<HTMLElement[]> {
    if (compare.mode === "change") return changeTab();
    const s = ctx.getState();
    if (!compare.year.length) compare.year = [s.from, s.to];
    const mode = compare.mode;
    let A: Side, B: Side, note: string;
    if (mode === "states") {
      // only the years both states have
      const metas = await Promise.all([STATES.pa, STATES.ma].map((us) => loadOnce<{ years: number[] }>(data("meta.json", us))));
      const from = Math.max(s.from, ...metas.map((m) => m.years[0])), to = Math.min(s.to, ...metas.map((m) => m.years[m.years.length - 1]));
      if (from > to) return [modeButtons(), el("p", { textContent: "The two states have no years in common within the years you picked." })];
      // a measure only one state has can't color both clocks, so they show crashes then
      const show = STATES.pa.measures.includes(s.show) && STATES.ma.measures.includes(s.show) ? s.show : "crashes";
      [A, B] = await Promise.all([stateSide(STATES.pa, from, to, show), stateSide(STATES.ma, from, to, show)]);
      note = `${yearsText({ from, to })}, every crash in each state${isFiltered(s) ? " (your filters aren't used here)" : ""}. ` +
        "The two states collect and code crash data differently: which crashes end up in the data may not be the same, " +
        "MassDOT has no separate count of serious injuries, and the states don't list the same details. So a difference " +
        "can come from how crashes are recorded, not only from what happened on the roads.";
    } else if (mode === "year") {
      const side = async (year: number) => {
        const [y, c] = await Promise.all([grouped(SPECS.year, s, year, year), grouped(SPECS.clock, s, year, year)]);
        return { name: String(year), t: total(y), grid: clockGrid(c, s.show), people: null, from: year, to: year, has: US.measures };
      };
      [A, B] = await Promise.all(compare.year.map(side));
      note = `All of ${US.name}${filteredNote(s)}.`;
    } else {
      [A, B] = await Promise.all(compare[mode].map((code) => placeSide(mode, code, s)));
      note = `${yearsText(s)}${filteredNote(s)}.`;
    }

    const picker = (i: 0 | 1) => {
      const sel: HTMLSelectElement = document.createElement("select"); // el() makes TypeScript give up on select boxes
      const label = i === 0 ? "First to compare" : "Second to compare";
      if (mode === "states") return el("strong", { textContent: i === 0 ? "Pennsylvania" : "Massachusetts" });
      if (mode === "year") {
        for (const y of ctx.years) sel.append(el("option", { value: String(y), textContent: String(y), selected: y === compare.year[i] }));
        sel.onchange = () => { compare.year[i] = Number(sel.value); void update(); };
      } else {
        for (const c of mode === "county" ? countyItems : townItems) {
          sel.append(el("option", { value: String(c.code), textContent: c.name, selected: c.code === compare[mode][i] }));
        }
        sel.onchange = () => { compare[mode][i] = US.key === "pa" ? Number(sel.value) : sel.value; void update(); };
      }
      sel.setAttribute("aria-label", label);
      return sel;
    };
    const both = (m: Measure) => A.has.includes(m) || B.has.includes(m);
    const value = (x: Side, m: Measure) => (x.has.includes(m) ? fmt(x.t[m]) : "not recorded");
    const row = (label: string, f: (x: Side) => string) => el("tr", {}, el("th", { scope: "row", textContent: label }),
      el("td", { textContent: f(A) }), el("td", { textContent: f(B) }));
    const table = el("table", { className: "compare" },
      el("thead", {}, el("tr", {}, el("th"), el("th", { scope: "col", textContent: A.name }), el("th", { scope: "col", textContent: B.name }))),
      el("tbody", {},
        row("Crashes", (x) => fmt(x.t.crashes)), row(ctx.measureWords.deaths, (x) => fmt(x.t.deaths)),
        ...(["serious_injuries", "injuries"] as const).filter(both).map((m) => row(ctx.measureWords[m], (x) => value(x, m))),
        row(`${ctx.measureWords.deaths} per 1,000 crashes`, (x) => (x.t.crashes ? ((x.t.deaths / x.t.crashes) * 1000).toFixed(1) : "–")),
        ...(mode !== "year" ? [
          row("Crashes a year per 10,000 people", (x) => rateText(peopleRate(x.t.crashes, x.people, x))),
          row(`${ctx.measureWords.deaths} a year per 10,000 people`, (x) => rateText(peopleRate(x.t.deaths, x.people, x))),
          ...(A.daily && B.daily ? [
            row("Crashes per 100 million miles driven", (x) => rateText(milesRate(x.t.crashes, x.daily, x) ?? NaN)),
            row(`${ctx.measureWords.deaths} per 100 million miles driven`, (x) => rateText(milesRate(x.t.deaths, x.daily, x) ?? NaN)),
          ] : []),
        ] : [])));
    const shown = mode === "states" && !(A.has.includes(s.show) && B.has.includes(s.show)) ? "crashes" : s.show;
    const what = ctx.measureWords[shown].toLowerCase();
    const shared = colorBreaks([...A.grid.flat(), ...B.grid.flat()]); // one color scale for both clocks
    return [
      modeButtons(),
      el("div", { className: "compare-pick" }, picker(0), el("span", { textContent: "vs" }), picker(1)),
      el("p", { className: "muted", textContent: note }),
      table, ...(mode === "year" ? ruleChangeNote(A.from, B.from) : []),
      clock(`${A.name}: ${what} by day and hour`, A.grid, what, shared),
      clock(`${B.name}: ${what} by day and hour`, B.grid, what, shared),
      el("p", { className: "muted", textContent: "Both clocks use the same colors, so a color means the same number in either one." }),
    ];
  }
  function modeButtons() {
    return el("div", { className: "segmented" }, ...(Object.keys(MODE_WORDS) as Mode[]).filter((m) => m !== "states" || US.key === "pa" || US.key === "ma").map((m) => {
      const b = el("button", { type: "button", textContent: MODE_WORDS[m], onclick: () => { compare.mode = m; void update(); } });
      b.setAttribute("aria-pressed", String(compare.mode === m));
      return b;
    }));
  }

  // ----- hot spots (Stage 9): the list is made by pipeline/hotspots.py and doesn't follow the filters -----
  async function hotspotsTab(): Promise<HTMLElement[]> {
    const h = ctx.hotspots;
    const pick = (spot: Spot) => {
      const padding = clearOfPanels();
      if (innerWidth <= 640) panel.open = false; // phones: fold the list away so the map shows
      ctx.goToSpot(spot, padding);
    };
    const list = el("ol", { className: "spots" }, ...h.spots.map((s) => {
      const { name, where } = spotPlace(codes, s);
      const button = el("button", { type: "button", className: "spot", onclick: () => pick(s) },
        el("span", { className: "spot-rank", textContent: `#${s.rank}` }),
        el("span", { className: "spot-name" }, el("strong", { textContent: name }), el("span", { textContent: where })),
        el("span", { className: "spot-count", textContent: fmt(s.crashes) }));
      button.setAttribute("aria-label", `Number ${s.rank}: ${name}, ${where}, ${fmt(s.crashes)} crashes. Show on the map.`);
      return el("li", {}, button);
    }));
    return [
      el("p", { className: "muted", textContent: `The ${h.spots.length} intersections in ${US.name} with the most crashes of ` +
        `any kind in ${h.from}–${h.to}. Click one to fly there. This list stays the same whatever years and filters you pick.` }),
      el("div", { className: "spots-head muted" }, el("span", { textContent: "Intersection" }), el("span", { textContent: "Crashes" })),
      list,
      el("details", { className: "as-table" }, el("summary", { textContent: "How is one intersection counted?" }),
        el("p", { className: "muted", textContent: (h.method && h.method !== "names" ? spotRule(h) :
          "PennDOT marks whether each crash happened at an intersection and lists the " +
          "streets involved. Crashes count for the same intersection when PennDOT marked them as at an intersection, " +
          `with the same two street names, mapped within about ${h.radius_m} m of each other. Crashes with only one street ` +
          "name, or no map location, can't be matched to an intersection and are left out.") +
          ` If there's a tie for the last place, the tied intersections are all left out, so the list can have fewer than ${h.method === "distance" ? 25 : 50}.` })),
    ];
  }

  // ----- guided tours (numbers come from the data: see pipeline/tours.py) -----
  type Tour = { id: string; title: string; summary: string; steps: { text: string; search: string; center: [number, number]; zoom: number }[] };
  let tour: { t: Tour; step: number } | null = null;
  async function toursTab(): Promise<HTMLElement[]> {
    const all = await loadOnce<Tour[]>(data("tours.json"));
    if (!tour) {
      return [el("p", { className: "muted", textContent: "Safety stories: patterns across many crashes, with the numbers " +
        "behind each one. Each story moves the map and sets the filters." }),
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
      el("button", { type: "button", className: "link", textContent: "End story", onclick: () => go(null) })];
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
    /** Opens a safety story at its first step (a link on a crash or hot spot card). */
    openStory: async (id: string) => {
      const t = (await loadOnce<Tour[]>(data("tours.json"))).find((x) => x.id === id);
      if (!t) return;
      tab = "tours";
      panel.open = true;
      go({ t, step: 0 });
    },
    /** Opens Before / after for a spot (the button on a hot spot card). */
    openChange: (spot: ChangeSpot) => {
      changeSpot = spot;
      compare.mode = "change";
      tab = "compare";
      panel.open = true;
      void update();
    },
    /** Search picked a place: "county:2" or "town:2301" (Massachusetts: "town:WEST SPRINGFIELD"). */
    openByKey: (key: string) => {
      const [kind, ...rest] = key.split(":");
      const code = rest.join(":");
      openPlace(kind as "county" | "town", US.key === "pa" ? Number(code) : code);
    },
    placeInfo,
  };
}

// ----- CSV download -----
const CSV_LIMIT = 100_000;
const CSV_COLUMNS: [string, string, string?][] = [ // [column in the file, CSV heading, code table for words]
  ...(US.crnHeading ? [["crn", US.crnHeading] as [string, string]] : []), ["year", "year"], ["month", "month"], ["day_of_week", "day_of_week", "day_of_week"],
  ["hour", "hour"], ["county", "county", "county"], ["municipality", "municipality", "municipality"], ["street", "street"],
  ["severity", "worst_injury", "severity"], ["fatal_count", US.words ? "fatal_crash" : "people_killed"],
  US.words ? ["nonfatal_injury_count", "injury_crash"] : US.measures[2] === "serious_injuries" ? ["serious_injury_count", "people_seriously_injured"] : ["nonfatal_injury_count", "people_injured"],
  ...(US.words ? [] : [["vehicle_count", "vehicles"] as [string, string]]), ["collision_type", "collision_type", "collision_type"],
  ...(US.key === "md" ? [] : [["weather1", "weather", "weather"] as [string, string, string]]), // not in Maryland's crash table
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

