# New Hampshire data notes

New Hampshire is only on the all-states map, with **fatal crashes only** (decision 119). A web search on 22 Dec 2026 found no public file with every
crash. The owner asked the state's transportation department (NHDOT) for one. If an answer comes, "When the state sends its data" below says what to replace.

**Source:** U.S. NHTSA, [FARS](https://www.nhtsa.gov/research-data/fatality-analysis-reporting-system-fars) (Fatality Analysis Reporting System), the
national file of fatal crashes, state number 33. Downloaded 22 Dec 2026 from `static.nhtsa.gov`, no account. The same file gives New York's fatal dots.

**Reuse:** FARS is made by a U.S. government agency and was already accepted for New York (decision 92). NHTSA's website refuses automated reading, so its Terms of Use could
not be copied here word for word. A person can read them at https://www.nhtsa.gov/about-nhtsa/terms-use, under "Ownership".

## What the files hold

| Year | Fatal crashes | People killed | With a map point | Hour 0 |
|---|---|---|---|---|
| 2021 | 106 | 118 | 106 (100%) | 9 |
| 2022 | 137 | 146 | 136 (99.3%) | 4 |
| 2023 | 119 | 127 | 118 (99.2%) | 2 |
| 2024 (preliminary) | 120 | 133 | 120 (100%) | 4 |

- **Checked against other counts.** New Hampshire's Office of Highway Safety gives 118, 146 and 127 people killed for 2021-2023, as reported by a web search (its pages were
  not opened one by one). The insurance institute IIHS prints 133 for 2024, also counted from FARS. NHTSA's own state tables could not be opened, for the reason above. The state's
  first report for 2023 said 122 fatal crashes and 130 killed; that was an early count.
- **Years:** 2021-2024, the years the all-states map opens on. NHTSA had no 2025 file at the usual address yet (404). Other years show "–".
- **The newest year is preliminary:** NHTSA calls a year's first file its "Annual Report File" and finishes it when the next year comes out.
- **Hour:** 0 is midnight. An unknown hour is 99, and there are none in these years.
- **No location:** 77.7777, 88.8888 and 99.9999 mean there is none. That is 1 crash in 2022 and 1 in 2023: they count in the totals but have no dot.
- **Every dot is in the right county:** all 480 points lie inside the county the file names (Census 2020 outlines).
- **Crash numbers** (330001, ...) are FARS' own, not the police's, and start again every year. So a crash is a year and a number together.
- **Streets:** `MU-` and `TS-` before a name mark who a road belongs to, and are taken off. There are no house numbers in the data.
- **Words:** `pipeline/nh_values.csv` lists every county, light, weather and collision word seen. A new one stops the build.
- **Not downloaded:** FARS' tables about people and vehicles. From the crash table, only the columns in `download_ny.FARS_COLUMNS` are kept: no day of the month.

## What this data can't support

No total of all crashes (the site says "not published", never 0), so no hexagons, charts, filters, hot spots, stories, report cards, rates or page of its own. About 120
crashes a year are too few to compare places fairly. The dots show from far out, because without them the state would look empty, and pale hexagons would make it look safe.

## When the state sends its data

1. Check that the answer allows showing it on a public website. Save its exact words here.
2. Follow `docs/ADD_A_STATE.md`: new `download_nh.py` and `build_nh.py` (`data/processed/nh_crashes.parquet` keeps its name), then summaries, tiles and the rest.
3. In `usStates.ts`, take `mapOnly` and `fatalOnly` out of `nh`. In `borders.py`, add "33" to `CUTS`. Take the New Hampshire sentences out of `both.ts` and `both.html`,
   and the exception out of `deploy.mjs`. Search the code for `fatalOnly` and "New Hampshire" to find every place.
