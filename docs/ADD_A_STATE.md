# How to add a state

Written on 2026-12-21 from how Connecticut and Virginia were added. `xx` stands for the state's two letters. Copy the
files of the state that is most like the new one:

| The new state's data | Copy |
|---|---|
| counts people killed and seriously hurt | Virginia (`*_va.py`) or Pennsylvania |
| only says how bad the worst injury was | Connecticut (`*_ct.py`) |
| isn't public, or may not be used | Rhode Island (`build_ri.py`): fatal crashes from the national FARS file, map only |
| has no map location for each crash | New York (`build_ny.py`), map only |
| isn't public at all: only the federal file of fatal crashes | New Hampshire (`build_nh.py`), map only |

**Stop and ask the owner** when: the terms of use are unclear, the data has personal details that can't be left out, a
number can't be explained, or something is about to be published. Work in a git worktree if another session is busy in
the main folder (CLAUDE.md, "Git worktrees").

## Stage 1: Check the source
- Find who publishes it, its terms of use, and its data dictionary. Quote them in `docs/xx/DATA_NOTES.md`.
- Count the crashes per year on the server. Is a year missing or half empty? Did a rule change in between?
- List the fields. Leave out everything about a person (ages, genders, names) and police case numbers.
- Check that codes and yes/no fields mean the same in every year: a sudden jump is a warning.
- Check how midnight and unknown times are written, and how many crashes have no location.

## Stage 2: Download and build
- `pipeline/download_xx.py`: one file per year in `data/raw/xx/`, checked against the server's own count. Reuse
  `download_ct.download_year` for ArcGIS services.
- `pipeline/build_xx.py`: writes `data/processed/xx_crashes.parquet` with the same column names as the other states.
  It must stop on a word or code it doesn't know, and on a crash number that appears twice.
- `pipeline/places_xx.py`: match every county and town to the Census (outline and population). Nothing may stay unmatched
  without a reason written in the notes. A crash belongs to one county, so counties add up to the state.

## Stage 3: Summaries, hot spots, rates, tiles
- `pipeline/summaries_xx.py` writes `web/public/data/xx/`. Per-year crash files go through `write_crash_files`.
- `pipeline/hotspots_xx.py`: use the state's own intersection number if it has one. Explain it in its own words.
- Miles driven, only if the state publishes them by county (`miles.json`).
- `pipeline/tiles_xx.py`. Build the biggest year first and look at its size.
- `pipeline/borders.py`: add the state to `STATES` and `CUTS`, then run it. (Under 80% of crashes with a map point: color whole towns instead, like California. Then `STATES` only, `towns: true` in `usStates.ts`, and copy the `*_ca.py` files.) Look at the hexagons on borders with states we have.

## Stage 4: The website
- `web/src/usStates.ts`: one entry. New filters also need a label in `state.ts`.
- A break between years goes in `ruleChange`, further ones in `moreRuleChanges` (Oregon). A western state joins the "Western states" button by itself.
- `card.ts` (`PLAIN`): plain words for each severity. `index.html`: the `data-us="xx"` parts of the About window, with the
  state's own warnings. `both.html` and `index.html`: the state's name in the descriptions.
- `web/scripts/deploy.mjs`: add the state's folder to the checks.

## Stage 5: Stories
- `pipeline/tours_xx.py`: every number is counted from the data, and every claim has an `assert`. If the data doesn't
  support an idea, drop the idea.

## Stage 6: Check
- Tests: `tests/test_xx.py` (small made-up files) and `logic.test.ts`. Run both full suites.
- `python -X utf8 -m pipeline.build_xx` again gives the same number of crashes.
- In the browser: the state's page, a filter, a crash card, a report card, hot spots, a story, About, a phone size, and the
  all-states map. No errors in the console.

## Stage 7: Write it down
- `docs/xx/DATA_NOTES.md`, new numbers at the end of `docs/DECISIONS.md`, `docs/HANDOFF.md`, `CLAUDE.md`, `README.md`.
- Commit. Publishing (`npm run deploy`, `npm run backup`) only after the owner says yes.
