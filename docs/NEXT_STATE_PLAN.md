# Plan: the third state, and Cloudflare

Checked on 2026-12-21. Nothing here is built yet.

## Which state: Connecticut

Four states could fill the gap between Pennsylvania and Massachusetts. Only one publishes every crash with a map location.

| State | Public statewide crash data | Map location? |
|---|---|---|
| **Connecticut** | 1,233,468 crashes, 2015-2026, no account (CTDOT and UConn) | **Yes**, a point for each crash |
| New York | 4 years (2021-2024) from the DMV at data.ny.gov | No. The columns are county, town and a road marker. Only New York City publishes points |
| New Jersey | Crash tables from 2001 | No. A Rutgers report from 2024 says they have no coordinates, and that 2021 was the newest year |
| Rhode Island | Not checked | - |

Connecticut touches Massachusetts. New York would join the two states on the map, so it's worth checking again each
year, but today its crashes could only be counted by county or town, not drawn as dots.

Source: `https://gis.cti.uconn.edu/arcgis/rest/services/Crash_Dashboards/ConnecticutCrash/FeatureServer`, layer 0
("Crash"). It's the same kind of service as MassDOT's, so `pipeline/download_ma.py` is a good starting point.

## What we already know about the data

- About 100,000 to 116,000 crashes a year (83,791 in 2020).
- Words, not number codes, like Massachusetts.
- It has: date, hour, town, road, crossing road, worst injury, weather, light, road surface, kind of collision, kind of
  intersection, school bus, work zone.
- It has no county (each town's county can come from the Census) and no count of people killed or hurt per crash.
- 2026 is not usable yet: 8,179 crashes in July, but 2,308 in August and 778 in December. Reports arrive months late.
- Worst injury: 3,238 fatal crashes, 14,739 with a suspected serious injury, 2,374 blank.

## Problems to settle first

1. **Deaths.** The crash layer says a crash was fatal, not how many people died. The "Person" layer could give a count, but
   it also holds age and gender for each person. We don't download personal data (see `docs/ma/DATA_NOTES.md`). Two choices: show
   "fatal crashes" for Connecticut, or ask the server only for a count of deaths per crash, with no personal columns.
2. **Terms.** The page has a disclaimer (informational use, no guarantee) but no clear license. Ask the UConn contact by
   email before publishing.
3. **What counts as a crash** in Connecticut, for the "About the data" window. Find CTDOT's own words.

## Steps

1. `download_ct.py`: every crash by year, checked against the server's own count. Write `docs/ct/DATA_NOTES.md`.
2. `build_ct.py`: clean table, list of accepted words, quality report. The build stops on a new word or a repeated crash number.
3. `places_ct.py`: 169 towns and yearly population from the Census file we already have. Connecticut replaced its counties
   with planning regions in the Census, so check which areas the population file uses.
4. `summaries_ct.py` and `tiles_ct.py`, with the shared helpers.
5. `usStates.ts`: add `ct`. The all-states page picks it up by itself, but its title and the words "both states" need
   changing, and code that asks "is it Pennsylvania?" must be checked. "PA vs MA" becomes "pick two states".
6. Hot spots (two street names, like Pennsylvania) and stories come after the map works.
7. Test, look at it, publish.

Leave 2026 out until its reports have arrived.

## Will it fit?

Today's data is about 700 MB of GitHub Pages' 1,000 MB: about 150 bytes per crash in Pennsylvania and 100 in Massachusetts.
Connecticut (2015-2025, 1.17 million crashes) should therefore take about 120-180 MB, for a total near 820-880 MB. **So the third state
fits without moving.** A fourth state, or a few more years of data, would not.

## Moving to Cloudflare

Everything on the site can work on Cloudflare, but not by copying it to Cloudflare Pages alone:

- Cloudflare Pages always sends a whole file when the browser asks for a part of it (its docs still say so in December
  2026). The dots need parts of files, so they would not show. This is decision 61.
- Cloudflare R2 (file storage) does send parts. So: page code on Pages, `tiles/` and `data/` on R2.
- R2 is free up to 10 GB stored and 10 million reads a month. Turning it on goes through a checkout, so the owner has to do that step.
- R2's built-in `r2.dev` address is meant for testing, so a public site also needs its own domain name.

What changes in the code: `fresh()` in `ui.ts` gets the R2 address in front of `data/` and `tiles/`, the R2 bucket must
allow requests from our page (CORS), `deploy.mjs` uploads to two places, and the link-preview addresses in `index.html`
and `both.html` change. Old GitHub links should keep working, so leave a page there that forwards people.

**Advice: stay on GitHub Pages for Connecticut, and move when a fourth state is wanted.**
