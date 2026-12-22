# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Collaboration note

Visual design and CSS/UI polish are being handled separately by Antigravity (Gemini), while you handle all non-visual engineering (data pipelines, multi-state logic, DuckDB queries, git merges, testing, and deployment).

**Always read [docs/HANDOFF.md](docs/HANDOFF.md) at the start of a session** to see:
- Which visual files/classes were updated recently
- Ownership boundaries so we don't overwrite each other's work (`web/src/style.css` belongs to the visual lane)
- Your queued non-visual backlog

## What this is

Keystone Crash Map: a static website (Cloudflare Pages, https://keystone-crash-map.pages.dev/) that maps every
reportable Pennsylvania crash from PennDOT's public data, and every Massachusetts crash from MassDOT's (`?state=ma`).
There is no server: a Python pipeline builds static data files, and the browser does the rest (MapLibre for the
map, DuckDB-wasm for filtered queries).

The owner is a beginner in Python and TypeScript, working on Windows 11. Explain in plain words, and give commands
for Mac first, then Windows. Agreed rules and their history are in `docs/DECISIONS.md`, which is numbered: add new
decisions at the end, with the next free number, and refer to them by number in code comments.

## Commands

Python runs from the repo root, with the `.venv` active (`pytest.ini` sets `pythonpath = .`). On Windows, add
`-X utf8` to `python` when the output may contain non-ASCII text.

```
pytest                                          # all pipeline tests
pytest tests/test_tours.py::test_2020_and_walking  # one test
python -m pipeline.build       # everything: zips -> data/processed/crashes.parquet, then summaries, then tiles (slow)
python -m pipeline.summaries   # only web/public/data/* (JSON, hexagons, crash parquet files, places, hot spots, stories)
python -m pipeline.tiles       # only web/public/tiles/<year>.pmtiles (tippecanoe; through WSL on Windows)
python -m pipeline.miles       # re-read PennDOT miles-driven PDFs into pipeline/county_miles.csv (needs pdftotext)
python -m pipeline.download_ma # MassDOT crashes from its ArcGIS REST service (no account) into data/raw/ma; skips years
                               # already there, so name the open years to refresh them: ... download_ma 2024 2025 2026
python -m pipeline.summaries_ma  # only web/public/data/ma/*; pipeline.tiles_ma for web/public/tiles/ma
python -m pipeline.download_ny ; python -m pipeline.build_ny   # New York (all-states map only)
python -m pipeline.download_nh ; python -m pipeline.build_nh   # New Hampshire: fatal crashes only (all-states map only)
python -m pipeline.download_ct # then build_ct, summaries_ct, tiles_ct: Connecticut
python -m pipeline.download_de # then summaries_de (runs build_de first), tiles_de: Delaware; miles_de only for a new HPMS report
python -m pipeline.download_va # then build_va, summaries_va, tiles_va: Virginia (miles_va: its yearly miles driven)
python -m pipeline.summaries_md # Maryland, after downloading by hand (docs/md/DATA_NOTES.md); runs build_md first; then tiles_md. miles_md for a new miles table
python -m pipeline.download_vt # then summaries_vt (runs build_vt first), tiles_vt: Vermont (miles_vt: only for a new year of miles)
python -m pipeline.download_me # then build_me, summaries_me, tiles_me: Maine
python -m pipeline.download_or # then summaries_or (runs build_or first), tiles_or: Oregon
python -m pipeline.download_ut # then build_ut, summaries_ut, tiles_ut: Utah (miles_ut: only for a new year of miles)
python -m pipeline.download_ri ; python -m pipeline.build_ri   # Rhode Island (fatal crashes only, all-states map only)
python -m pipeline.download_co # then build_co, summaries_co, tiles_co: Colorado
python -m pipeline.download_ca # then build_ca, summaries_ca, tiles_ca: California (miles_ca: only for a new Caltrans PDF)
python -m pipeline.borders     # the states' outlines, and hexagons cut to fit them (borders.geojson, hexcuts/); only when a state is added
python -m pipeline.outlines    # the state picker's drawing (web/src/outlines.ts); already holds all 50 states
pytest tests/test_tours_ma.py  # the Massachusetts tests are tests/test_*_ma.py; CT and NY: tests/test_ct_ny.py; Delaware: tests/test_de.py; VA: tests/test_va.py; VT: tests/test_vt.py; Maine: tests/test_me.py; MD: tests/test_md.py; New Hampshire: tests/test_nh.py; Rhode Island: tests/test_ri.py; Oregon: tests/test_or.py; Colorado: tests/test_co.py; Utah: tests/test_ut.py; California: tests/test_ca.py
```

Website (from `web/`, or use `npm --prefix web ...` from the root):

```
npm run dev                    # http://localhost:5173
npm test                       # vitest (all tests are in src/logic.test.ts)
npx vitest run -t "near me"    # tests whose name matches
npm run build                  # tsc --noEmit + vite build -> web/dist (~850 MB, mostly tiles)
npm run backup                 # copy the data to the site-data branch on GitHub, after new data
npm run build:cloudflare       # the same site for Cloudflare Pages: tiles cut into parts (decision 94)
npm run deploy                 # Cloudflare build, checks, then upload (= publish the live site)
```

The data (`data/`, `web/public/data`, `web/public/tiles`) is not in git. `npm run deploy` publishes whatever is in
the local `web/public`, and `web/scripts/deploy.mjs` refuses to run if the data is missing. Publish only from a
folder whose data was rebuilt from the same code. The README shows how to copy the data from the `site-data` branch instead.

## Architecture

**Pipeline (`pipeline/`)**, run in this order by `build.py`:
1. `build.py` unzips the yearly PennDOT zips in `data/raw/` and writes one row per crash to
   `data/processed/crashes.parquet`, plus `docs/DATA_QUALITY.md` (compared with `published_totals.csv`).
   Code meanings live in `codes.py`. Codes stay numbers in the data, and `codes.json` turns them into words on the site.
2. `summaries.py` writes the site's data files: chart JSONs, hexagon totals per year in 3 sizes (`hex/r5..r7`;
   a flat-map hexagon grid from `hexgrid.py`, mirrored in `web/src/hexgrid.ts`), one crash parquet per year, and
   `places.json`, `miles.json`, `hotspots.json` and `tours.json`, built with `places.py`, `miles.py`, `hotspots.py`
   and `tours.py`. It stops the build (SystemExit) when a check fails, for example a town with no population.
3. `tiles.py` writes one PMTiles file per year for the crash dots (zoom 13–14). Each dot carries the fields its
   crash card needs, including a `stories` column.

**Site (`web/src/`)**: `look.ts` (hexagon and dot styles, legend, crash card, state borders, state picker: shared by both pages), `both.ts`
(all states), `main.ts` (one state: map, hexagons, dots, left panel, Near me) and `insights.ts` (right panel:
charts, hot spots, place report card with rates, compare, stories). Pure logic lives in `stats.ts`, `state.ts`,
`card.ts`, `rates.ts`, `near.ts` and `hotspots.ts`, so Vitest can test it. `state.ts` keeps years, filters and
hour in the URL, and `whereSql()` turns them into SQL. Unfiltered views use the precomputed hexagon JSON. Any filter
starts DuckDB-wasm (`db.ts`), which queries `data/crashes/<year>.parquet` over HTTP range requests.

Data on the site is loaded through `loadJson`/`loadOnce` in `ui.ts`. Every data, tiles and DuckDB address goes
through `fresh()`, which adds a `?v=<build tag>`. Without it, a browser can run new code on a cached old data file
after a publish. Keep using `fresh()` for any new file the site loads.

**States.** The plain address forwards to `both.html` (all states, map only, decision 84). `index.html` shows one state:
`?state=pa`, `de`, `md`, `ct`, `ma`, `va`, `vt`, `me`, `or`, `co`, `ut` or `ca`. What comes next is in `docs/NEXT_STATE_PLAN.md`.
- **Connecticut (`ct`)** counts crashes, not people (`words` in `usStates.ts`): never write "deaths" for it (decisions 91, 95).
- **Delaware (`de`)** counts crashes too, has no crash numbers (`crnHeading: ""`), streets or hot spots, and a `ruleChange` note (decisions 102, 103).
- **Virginia (`va`)**: "county" means a county or an independent city, and the names say which (`countyName()` in `card.ts`). Before 2025-07 and
  after are different reporting rules (decision 106). Published without VDOT's written yes (decision 109).
- **Vermont (`vt`)** counts crashes too, has no crash numbers and no motorcycle filter, and its hot spots go by distance (decisions 119-122).
  VTrans said the data can be used (decision 123).
- **Maine (`me`)**: only public roads count. Small townships are listed under a bigger
  Census area, "(unorganized)" (`places_me.py`).
- **Maryland (`md`)** counts crashes too. "County" means a county or Baltimore City, which isn't in Baltimore County. Its crash report changed on 2024-01-01: check
  `docs/md/DATA_NOTES.md` before using a field on both sides of that date (decisions 124-127). The State Police said yes (decision 128).
- **Oregon (`or`)** counts people. Never read its tables about vehicles and people. A crash with `UNLOCT_FLG` = 1 has a made-up point: charts only, never the map. It has four breaks between
  years (`moreRuleChanges`), and yes was -1 in 2017. ODOT said yes (decisions 133-138, 140).
- The all-states map opens on the eastern states; a button jumps to the western ones and back (decision 139).
- **Colorado (`co`)** counts people. CDOT said its data may be used (decision 147). Its columns changed in 2021: check `docs/co/DATA_NOTES.md` before using a
  field on both sides. In years with too few map points whole towns are colored instead of hexagons (`poorlyMapped()`, decision 142). Denver and Broomfield are counties, counted once.
- **Utah (`ut`)** counts people. UDOT's file stopped on August 4, 2025 (`stopped` in `usStates.ts`), and December 31 is missing in every year. UDOT said yes
  (decisions 148-154, `docs/ut/DATA_NOTES.md`). It uses Delaware's town code (`places_de.py`) and Vermont's hot spot code.
- **New York (`ny`)** is `mapOnly`: shaded towns plus dots from two other sources (decision 92, `docs/ny/DATA_NOTES.md`).
- **New Hampshire (`nh`)** is `mapOnly` and `fatalOnly`: only FARS' fatal crashes, as dots from every zoom, no hexagons. Its other crashes are
  "not published", never 0 (decision 129). `download_ny.fars()` and `build_ny.fars_sql()` are shared with New York.
- **Rhode Island (`ri`)** works like New Hampshire, with the same code (`build_nh.run()`, `build_ri.py`). RIDOT's draft layer isn't used
  (decisions 131 and 132, `docs/ri/DATA_NOTES.md`).
- **California (`ca`)** has `towns: true`: whole cities are colored, no hexagons, hot spots or before/after, because too many crashes have no map point (decisions 156, 159).
  Some police departments send in almost no crashes without injuries: keep `undercount` next to every total and comparison (decision 158). Only the Crashes files may be
  downloaded, never Parties or InjuredWitnessPassengers (`docs/ca/DATA_NOTES.md`).
- `both.html` opens on the eastern states; a button goes to the ones in `REGIONS.West` and back (decision 160).
- On `both.html`, `show=deaths` means fatal *crashes* (`fatal_crashes` in the data files), in every state (decision 93).
- How to add a state, step by step: `docs/ADD_A_STATE.md`.
- A new state needs its number in `borders.STATES` and `borders.CUTS`, or its hexagons don't load (decision 100). A state with `towns` goes in `STATES` only.
- Tile addresses go through `tileUrl()` (`tiles.ts`), so the Cloudflare build can read them in parts.
- `web/src/usStates.ts` (`US`) holds each state's config: data and tiles folders, measures, flags, severity rules,
  agency name, `hotspots`/`miles` switches, and the map box used by `inState()` (Near me). A new filter or measure
  must be added there for every state. A `SeverityRule` reads `severity` unless its `column` names another one
  (MA "Serious injury" = the `max_injury` column, decision 79).
- PA values are numeric codes. MA values are MassDOT's own words, turned into codes on the site by `wordsAsCodes()`
  (`card.ts`). Build SQL with `sqlValue`/`measureSql` instead of quoting by hand.
- MA data starts in 2002 (`build_ma.FIRST_YEAR`, decision 81), and `build_ma` stops on duplicate crash numbers. Both
  states write their per-year crash files with `summaries.write_crash_files`, which enforces the one-row-group rule.
- The `*_ma.py` pipeline mirrors the PA one: `build_ma.py` writes `data/processed/ma_crashes.parquet` (including
  `geocode_method`), then `summaries_ma.py`, `hotspots_ma.py` (decision 78: one hot spot = one "At Intersection"
  map point), `tours_ma.py`, `places_ma.py` and `tiles_ma.py` (dots carry `max_injury`). They reuse PA helpers
  (`summaries._table`/`_write`, `tiles.build_tiles`, `tours._busiest_spot`), so a change there affects both states.
- PA vs MA compare (`insights.ts`) uses only the summary files and the years both states share, and ignores filters.

## Things that must stay true

- **Facts only.** Never invent data, numbers or code meanings. Text on the site must be supported by the data, with
  the numbers shown, in a neutral tone with no blame. No personal information, and nothing that links a crash to a
  real person or news story.
- **Stories are checked against the data.** `tours.py` counts every number in a story from the data. If a story's
  claim stops being true after new data, the build stops and names the story. The rule for which crashes belong to
  a story (`tours.MATCH`, `story_ids_sql()`) is also baked into the tiles' `stories` column, so changing it needs
  `python -m pipeline.tiles`.
- **Near me privacy.** The site reads the user's location only in the browser. Each `crashes/<year>.parquet` must
  stay a single row group (`summaries.py` asserts this). Then DuckDB's HTTP range requests don't reveal which area
  is being queried.
- **Near this address** sends the typed address to the Census Bureau (`address.ts`), only on the button press. The page must keep
  saying so.
- **Rates.** "Per 10,000 people a year" divides by person-years: the sum of each year's population, 2020 count plus
  2021–2025 Census estimates. "Per 100 million miles driven" uses daily miles × days in the year (366 in leap years).
  Miles data exists for 2021–2025 only, so the site disables it for other years. Town population comes from the Census
  `sub-est2025.csv`. Towns whose Census code changed are mapped in `places.NEW_CODES`.
- **The newest year is preliminary** everywhere. Stories use the 5 newest complete years; hot spots use the newest 5
  years, preliminary included, to match what the map shows first (decision 72). Adding a year needs no code change (README: "Add a new year of data").
- **Massachusetts data.** MassDOT's own documentation for each field is in `docs/ma/` (DATA_NOTES, RAW_FACTS,
  `field_aliases.csv`): check it before using a field. MA's 2024–2026 crashes are "open" (`meta.open_years`) and
  change nightly, so MA stories use the 5 newest closed years. MA injury wording changed in 2019, and MA has no
  count of seriously injured people, only the worst injury per crash. MassDOT's vehicle and person tables are
  deliberately not downloaded (personal data).

## Git worktrees

Worktrees under `.claude/worktrees/` use Windows junctions for the big folders that aren't in git (for example
`data/raw`, `web/node_modules`, `.venv`). Remove the junctions with `cmd /c rmdir <path>` **before** running
`git worktree remove --force`. Otherwise the force remove deletes the real data they point to.
