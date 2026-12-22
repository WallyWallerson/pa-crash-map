# Keystone Crash Map

A free, public, interactive map of every reportable traffic crash in Pennsylvania,
built from PennDOT's public crash data, and of every Massachusetts crash from MassDOT's. The site opens on all states
together, with Delaware, Maryland, Connecticut, Virginia, Vermont, Maine, Oregon, Colorado, Utah and California (colored by town), joined by New York (towns, and dots where a public map point exists) and by New Hampshire and Rhode Island (fatal crashes only); `?state=pa`, `?state=de`, `?state=md`, `?state=ct`, `?state=ma`, `?state=va`, `?state=vt`, `?state=me`, `?state=or`, `?state=co`, `?state=ut` and `?state=ca` open one state with its filters, charts and stories.

> Status: live at https://keystone-crash-map.pages.dev/ (Stages 0-12 done, plus Massachusetts, Connecticut, New York, Delaware, Virginia, Vermont, Maine, Maryland, Oregon, Colorado, Utah, California, and the fatal crashes of New Hampshire and Rhode Island).

## Where the data comes from (free, no account)

- Download page (PennDOT "Crash Data Download" app): https://experience.arcgis.com/experience/51809b06e7b140208a4ed6fbad964990
  (linked from PennDOT's Crash Information Tool: https://crashinfo.penndot.pa.gov/PCIT/welcome.html, "Public Crash Databases")
- Statewide zips, one per year 2006-2025: `https://gis.penndot.pa.gov/gishub/crashZip/Statewide/Statewide_<YEAR>.zip`
- Data dictionary: https://gis.penndot.pa.gov/gishub/crashZip/Crash_Data_Dictionary_2026.pdf

Put the zips in `data/raw/` and the dictionary PDF in `docs/`.

Borders and population (Stage 6) come from the U.S. Census Bureau (public domain, no account). The pipeline
downloads the 3 files (about 21 MB) into `data/raw/census/` by itself the first time:
- 2020 town and county outlines: https://www2.census.gov/geo/tiger/GENZ2020/shp/
- Population by year (2020 count, 2021-2025 estimates): https://www2.census.gov/programs-surveys/popest/datasets/2020-2025/cities/totals/sub-est2025.csv
- Miles driven by county (PennDOT Highway Statistics, "Travel by jurisdiction", one PDF per year): see `pipeline/miles.py`
DuckDB also downloads its free "spatial" add-on (for reading map shapes) once, from duckdb.org.

Massachusetts (no account): MassDOT's public crash map service,
https://gis.crashdata.dot.mass.gov/arcgis/rest/services/MassDOT/StatewideCrashesDashboard/MapServer/79 .
`python -m pipeline.download_ma` saves it to `data/raw/ma/` (see the top of `pipeline/download_ma.py`).
MassDOT's field notes are in `docs/ma/`.

## Tools you need

| Tool | Mac | Windows |
|---|---|---|
| Homebrew (Mac only) | see https://brew.sh | - |
| Python 3.12 | `brew install python@3.12` | `winget install -e --id Python.Python.3.12` |
| Node.js 20.19+ or 22.12+ | `brew install node` | `winget install -e --id OpenJS.NodeJS.LTS` |
| git | `brew install git` | `winget install -e --id Git.Git` |
| tippecanoe (Stage 4) | `brew install tippecanoe` | inside WSL Ubuntu, see below |

### tippecanoe on Windows (via WSL)

tippecanoe only runs on Mac/Linux. On Windows we use WSL, Microsoft's free built-in Linux.

```powershell
wsl --install -d Ubuntu      # in PowerShell "Run as administrator", then restart the PC
```

Ubuntu opens and asks you to make a Linux username + password (it lives only on this PC).
Then, in the Ubuntu window:

```bash
sudo apt update
sudo apt install -y build-essential libsqlite3-dev zlib1g-dev git
git clone https://github.com/felt/tippecanoe.git
cd tippecanoe && make -j && sudo make install
tippecanoe --version
```

## Set up the Python environment (once)

Mac (Terminal):
```bash
cd ~/Projects/pa-crash-map
python3.12 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

Windows (PowerShell):
```powershell
cd path\to\pa-crash-map
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```
If `py` is "not recognized" right after installing Python, your terminal still has the old
program list. Close it and open a new one, or refresh it in place:
`$env:Path = [Environment]::GetEnvironmentVariable('Path','Machine') + ';' + [Environment]::GetEnvironmentVariable('Path','User')`

If PowerShell says scripts are disabled, run once:
`Set-ExecutionPolicy -Scope CurrentUser RemoteSigned`

You know it's active when your prompt starts with `(.venv)`.

## Look at the raw data (Stage 1)

```
python -m pipeline.inspect_raw
```
Unzips everything in `data/raw/` into `data/raw/unzipped/` and prints, for every CSV: its table,
encoding, row count, columns and 3 sample rows. What we learned is in `docs/DATA_NOTES.md`.

## Build the clean data (Stage 2)

```
python -m pipeline.build
```
Rebuilds everything from the zips in `data/raw/`: `data/processed/crashes.parquet` (one row per crash)
and the report `docs/DATA_QUALITY.md` (totals per year, missing locations, duplicates, and a comparison
with PennDOT's published numbers). Code meanings live in `pipeline/codes.py`.

The same command then makes the website's data files in `web/public/data/` (Stage 3): chart summaries
(`by_year.json`, `by_county.json`, ...), hexagon totals in 3 sizes (`hex/r5`, `r6`, `r7`, one file per year; the grid is in `pipeline/hexgrid.py`)
and one crash file per year (`crashes/<year>.parquet`). To remake only these, run `python -m pipeline.summaries`.

Last, it makes the map tiles for the crash dots (Stage 4): `web/public/tiles/<year>.pmtiles`, one per year,
zoom 13–14, with every crash on the map. To remake only these, run `python -m pipeline.tiles`.
This needs **tippecanoe**, which only runs on Linux/Mac. On Windows it runs inside WSL (Ubuntu):
```
wsl --install -d Ubuntu
wsl -d Ubuntu -u root -e apt-get install -y tippecanoe
```
(Run the first one in a normal terminal window, since Windows asks for administrator permission. Then restart if asked,
and create your Linux username and password when Ubuntu opens.) On a Mac: `brew install tippecanoe`.
Without tippecanoe the build still works; it just skips the tiles and says so.

To add a year (or update the preliminary one): see "Add a new year of data" below.

## Run the website (Stage 5)

Needs the data files from `python -m pipeline.build` first. Then:
```
cd web
npm install
npm run dev
```
and open http://localhost:5173.

`npm run build` makes the finished site in `web/dist/` (about 850 MB, mostly map tiles), and `npm test` runs
the website tests.

Shortcut, to run the website without rebuilding the data: copy the finished data files from the
`site-data` branch (about 840 MB) into `web/public`. These work the same on Mac and Windows (Windows 10 and
later come with `tar`); the file in between keeps PowerShell from garbling the data on the way:
```
git fetch --depth 1 origin site-data
git archive -o site-data.tar FETCH_HEAD tiles data
mkdir web/public
tar -xf site-data.tar -C web/public
```
(If `mkdir` says the folder already exists, that's fine.) Then delete `site-data.tar`.

How it fits together:
- `web/src/look.ts`: how crashes look (colors, legend, crash card), shared by both pages; `web/src/both.ts`: the all-states page
- `web/src/tiles.ts`: where the dots' tiles are read from (whole files on your computer, parts on Cloudflare)
- `web/src/main.ts`: the map (MapLibre), hexagons, dots, the left panel, search, light/dark, time-lapse, CSV of the screen
- `web/src/insights.ts`: the right panel (Stage 6): charts, town/county report card, compare, guided tours, CSV download
- `web/src/charts.ts`: bar charts and the crash clock, each with "Show as table"
- `web/src/stats.ts`: plain math (adding up years, color steps, legend labels, CSV text), tested with Vitest
- `web/src/ui.ts`: small helpers shared by the files above
- `web/src/card.ts`: the words on a crash card
- `web/src/hotspots.ts`: intersection hot spots on the map (glow, ring) and the words on a hot spot card
- `web/src/state.ts`: years, filters and hour, kept in the address bar so a link shows the same view
- `web/src/db.ts`: DuckDB in the browser, only started when a filter is used
- `web/scripts/gzip-duckdb.mjs`: compresses DuckDB's 36 MB engine file to 8 MB, so the first filter loads faster

## Charts and extras (Stage 6)

`python -m pipeline.build` (or just `python -m pipeline.summaries`) now also makes:
- `towns.geojson`: each town's border, and population + real boxes in `places.json` (`pipeline/places.py`).
  To see how Census towns were matched to PennDOT's town codes, run `python -m pipeline.places`.
- `tours.json`: the 3 guided tours (`pipeline/tours.py`). Their numbers are counted from the data, and the build
  stops with an error if new data no longer supports a story.

## Hot spots (Stage 9)

`python -m pipeline.summaries` also makes `hotspots.json`: the intersections with the most crashes of any kind in
the newest 5 years (`pipeline/hotspots.py`; how one intersection is counted is explained at the top of that file).
To remake only this file, run `python -m pipeline.hotspots`. On the map, hot spots glow cyan when zoomed out and
get a ring when zoomed in; click one for its numbers. The **Hot spots** tab in the right panel lists them all.

## Near me (Stage 12)

The **Near me** button (Explore panel) counts crashes within 1 mile of you and names the nearest hot spot. The
location stays in the browser; the logic is in `web/src/near.ts`. Privacy depends on each crash file being one
parquet row group: `pipeline/summaries.py` checks it.

**Near this address** does the same for a typed address or street corner. The address goes to the U.S. Census Bureau's
address finder (`web/src/address.ts`, decision 85).

## Before and after a road change

In the right panel, **Compare**, then **Before/after**: pick a spot and the year of a road change to compare its crashes
in the years before and after (`web/src/change.ts`, decision 86). It can't show what caused a difference.

## Crash rates (Stage 11)

Counties and towns show crashes and deaths per 10,000 people a year; counties also per 100 million miles driven
(2021 onward). Miles driven come from PennDOT PDFs, read once into `pipeline/county_miles.csv`. When PennDOT
publishes a new year, add it to `YEARS` in `pipeline/miles.py` and run `python -m pipeline.miles`
(needs `pdftotext`: Mac `brew install poppler`; on Windows it comes with Git for Windows).

## Safety stories (Stage 10)

The **Stories** tab (the Stage 6 tours, plus snow and ice, motorcycles, after dark and intersections) walks through
patterns in the data; each step moves the map and sets the filters. All story text and checks are in
`pipeline/tours.py`. Crash cards and hot spot cards link to the stories they match. Because the map tiles carry
those links, changing which crashes a story matches needs the tiles rebuilt: `python -m pipeline.tiles`.

## Massachusetts

The state buttons at the top load another state (`?state=ma` in the address). Each
state's differences live in `web/src/usStates.ts`. To rebuild only Massachusetts:
```
python -m pipeline.download_ma
python -m pipeline.build_ma
python -m pipeline.summaries_ma
python -m pipeline.tiles_ma
```
The first command skips years you already have. To get MassDOT's newest numbers, name the years:
`python -m pipeline.download_ma 2024 2025 2026`.
`build_ma` writes `docs/ma/DATA_QUALITY.md`; read it after a rebuild. MassDOT keeps changing its "open" years
(2024-2026 now) every night, so their numbers move a little between rebuilds. Its 58 stray crashes from 2000-2001 are
left out (decision 81).
- **Serious injury** (filter): crashes whose worst injury was serious, by MassDOT's own definition (decision 79).
  MassDOT doesn't count seriously injured people, so Massachusetts maps "People injured" instead.
- **Hot spots**: one intersection = one point where MassDOT placed crashes "At Intersection" (decision 78,
  `pipeline/hotspots_ma.py`).
- **Crash rates**: per 10,000 people only, with each year's Census population. A year that isn't over counts for the part
  that had passed when it was downloaded (decision 87). No rates per mile driven: no official free table
  of miles driven by Massachusetts county was found (decision 80).

## New York, New Hampshire, Rhode Island, Connecticut, Delaware, Virginia, Vermont, Maine, Maryland, Oregon, Colorado, Utah and California

New York is only on the all-states map (`docs/ny/DATA_NOTES.md`):
```
python -m pipeline.download_ny
python -m pipeline.build_ny
```
New Hampshire is only on the all-states map too, with fatal crashes only (`docs/nh/DATA_NOTES.md`):
```
python -m pipeline.download_nh
python -m pipeline.build_nh
```
Connecticut (`docs/ct/DATA_NOTES.md`):
```
python -m pipeline.download_ct
python -m pipeline.build_ct
python -m pipeline.summaries_ct
python -m pipeline.tiles_ct
```
Delaware (`docs/de/DATA_NOTES.md`); `summaries_de` also runs `build_de`:
```
python -m pipeline.download_de
python -m pipeline.summaries_de
python -m pipeline.tiles_de
```
Virginia (`docs/va/DATA_NOTES.md`):
```
python -m pipeline.download_va
python -m pipeline.miles_va
python -m pipeline.build_va
python -m pipeline.summaries_va
python -m pipeline.tiles_va
```
Maine (`docs/me/DATA_NOTES.md`), `?state=me`:
```
python -m pipeline.download_me
python -m pipeline.build_me
python -m pipeline.summaries_me
python -m pipeline.tiles_me
```
Rhode Island (`docs/ri/DATA_NOTES.md`), fatal crashes only, on the all-states map:
```
python -m pipeline.download_ri
python -m pipeline.build_ri
```
Vermont (`docs/vt/DATA_NOTES.md`); `summaries_vt` also runs `build_vt`, and `miles_vt` is only for a new year of miles:
```
python -m pipeline.download_vt
python -m pipeline.miles_vt
python -m pipeline.summaries_vt
python -m pipeline.tiles_vt
```
Maryland: download the files by hand first (`docs/md/DATA_NOTES.md` has the steps). `summaries_md` also runs `build_md`:
```
python -m pipeline.miles_md
python -m pipeline.summaries_md
python -m pipeline.tiles_md
```
Oregon (`docs/or/DATA_NOTES.md`), `?state=or`; `summaries_or` also runs `build_or`:
```
python -m pipeline.download_or
python -m pipeline.summaries_or
python -m pipeline.tiles_or
```
Colorado (`docs/co/DATA_NOTES.md`), `?state=co`. Mac:
```
python -m pipeline.download_co
python -m pipeline.build_co
python -m pipeline.summaries_co
python -m pipeline.tiles_co
```
Windows: the same with `python -X utf8 -m`, for example `python -X utf8 -m pipeline.build_co`.
Utah (`docs/ut/DATA_NOTES.md`), `?state=ut`. `miles_ut` is only for a new year of miles:
```
python -m pipeline.download_ut
python -m pipeline.miles_ut
python -m pipeline.build_ut
python -m pipeline.summaries_ut
python -m pipeline.tiles_ut
```
California (`docs/ca/DATA_NOTES.md`), `?state=ca`. `miles_ca` is only for a new year of miles (save Caltrans' PDF first, see the file):
```
python -m pipeline.download_ca
python -m pipeline.build_ca
python -m pipeline.miles_ca
python -m pipeline.summaries_ca
python -m pipeline.tiles_ca
```
To add another state, follow `docs/ADD_A_STATE.md`.

The states' outlines, and the hexagons cut to fit inside them (once, and again when a state is added):
```
python -m pipeline.borders
```

## Polish (Stage 7)

- **About the data** (button next to the title): where the data comes from, what "reportable" means, crashes with
  no location or hour, the preliminary newest year, no personal information, no guarantee, and the build date.
  Its numbers are counted from the data files when it opens, so they stay right after a rebuild.
- **Keyboard:** Tab reaches every control. With the map focused, arrow keys move it, + and - zoom, and Enter reads
  the crashes in the middle of the screen. On/off buttons tell screen readers whether they're pressed.
- **Speed:** only the hexagon size for the current zoom is downloaded and drawn. To measure the real site:
  ```
  cd web
  npm run build
  npm run preview
  ```
  and open http://localhost:4173. A first visit downloads 17 files, 2.4 MB (it was 27 files, 4.4 MB).

## Put the site online (Stage 8)

The site is hosted for free on **Cloudflare Pages** at https://keystone-crash-map.pages.dev/ (decision 95). The code lives on the
`main` branch on GitHub. Sign in to Cloudflare once on your computer (it opens your browser):
```
npx wrangler@4.172.1 login
```
Then, to publish the current site:
```
cd web
npm run deploy
```
This builds the site (`web/dist/`), cuts the map tiles into small parts (Cloudflare can't send part of a big file; `scripts/split.mjs`),
checks that every year's files are there, and uploads what changed. To look at it first on a test address, run
`npm run build:cloudflare`, then `node scripts/deploy.mjs test`: it prints the test address and leaves the live site alone.

Limits to know (Cloudflare Pages, free): at most 20,000 files (about 5,500 now) and 25 MB per file. Visits are not limited.

The old address, https://wallywallerson.github.io/pa-crash-map/ (the `gh-pages` branch), only forwards people to the new one.
After new data, run `npm run backup` too: it copies the data to the `site-data` branch.

## Add a new year of data

PennDOT adds a new year about once a year, and keeps adding late reports to the newest one.
1. Download the year's zip from PennDOT (see "Where the data comes from") and put it in `data/raw/`.
   To update the preliminary year, just replace its zip: a changed zip is unzipped again (decision 59).
2. Add PennDOT's published totals for any finished year to `pipeline/published_totals.csv`.
3. Rebuild everything: `python -m pipeline.build` (data, website files and map tiles for both states; it takes
   a while). For new Massachusetts data, first run
   `python -m pipeline.download_ma 2024 2025 2026` (the open years, plus any new one; without years it only
   downloads the ones you don't have yet).
   Read `docs/DATA_QUALITY.md` to check the new year looks right. If a guided tour's story is no longer true,
   the build stops and says which one.
4. Run the tests: `pytest` and `npm --prefix web test`.
5. Look at it: `npm --prefix web run dev`.
6. Publish: `npm --prefix web run deploy`, then commit and push the code.

The newest year is always marked preliminary, and the tours use the 5 newest complete years, so nothing in
the code needs changing.

## Run the tests

```
pytest
npm --prefix web test
```
GitHub also runs them on every push (the **Actions** tab of the repo; `.github/workflows/tests.yml`).

## Project layout

```
data/raw/         PennDOT zips, data/raw/census, ma, ny, nh, ct, de, va and me (not in git)
data/processed/   cleaned data we build (not in git)
docs/             data dictionary PDF + our notes (docs/ma, docs/ny, docs/ct, docs/de, docs/va, docs/me, docs/nh: the other states)
pipeline/         Python data steps
tests/            pytest tests
web/              the website (Stage 5)
```
