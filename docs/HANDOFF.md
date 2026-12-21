# Claude ↔ Visual Design Handoff

This file coordinates work between **Claude** (architecture, data pipelines, multi-state logic, features, git merges, testing, deployment) and **Antigravity / Gemini** (visual design, CSS design system, UI polish, cartographic styling, browser visual QA) so neither overwrites the other's work.

---

## Ownership Boundaries (Do Not Cross Without Logging Here)

| Lane | Owner | Files Owned | Rules |
|---|---|---|---|
| **Visual Design & UI Polish** | Antigravity (Gemini) | `web/src/style.css` (full ownership), plus presentation-only polish in `web/index.html`, `web/src/main.ts`, `web/src/charts.ts`, `web/src/card.ts` | **Never** rename/remove existing DOM `#id` hooks, URL params, `aria-*` contracts, DuckDB SQL, `state.ts`, `stats.ts`, `usStates.ts`, `db.ts`, or `pipeline/*`. Keep all Vitest tests green. |
| **Engineering, Data & Features** | Claude | `pipeline/*`, `tests/*`, `web/src/db.ts`, `web/src/state.ts`, `web/src/stats.ts`, `web/src/usStates.ts`, `web/src/hexgrid.ts`, `web/src/insights.ts` (data/logic), `web/scripts/*`, git merges & deploys | When adding new UI sections (e.g., from `new-features`: hot spots, stories, near me, rates), reuse the CSS tokens & classes in `web/src/style.css` (`.glass`, `.card-section`, `.kpi-grid`, `.badge`, `.chip`, etc.) and note any new UI elements here for visual polish. |

---

## Current Repo State (Snapshot: 2026-12-18)

- **Active branch in `C:\Users\walte\Projects\pa-crash-map`**: `add-massachusetts` (uncommitted MA pipeline + `usStates.ts` + PA/MA switcher).
- **Separate worktree `.claude/worktrees/new-features`**: `new-features` branch (Stages 9–12: intersection hot spots, safety stories, VMT crash rates, "Near me").
- **Remote `origin/main`**: Ahead of both local branches with the hexagon cross-fade commit (`Hexagons never vanish while zooming, fade between sizes; audit fixes`).

---

## Backlog for Claude (Non-Visual Tasks)

Everything below is outside visual design and queued for Claude:

1. **Git Branch Reconciliation & Merging**
   - Rebase or merge `origin/main` (hexagon `0.35s` cross-fade, `loadOnce` hex caching, deploy guard) into `add-massachusetts` and `new-features`.
   - Combine `add-massachusetts` (`usStates.ts` multi-state architecture) with `new-features` (Stages 9–12: hot spots, stories, VMT rates, Near Me) cleanly into `main`.
2. **Massachusetts (`add-massachusetts`) Data & Logic Completion**
   - Verify MassDOT data dictionary for serious-injury classification (currently `usStates.ts` omits `serious_injuries` for MA).
   - Run full MA pipeline (`pipeline/download_ma.py`, `build_ma.py`, `places_ma.py`, `summaries_ma.py`, `tiles_ma.py`, `tours_ma.py`) and verify `tests/test_*_ma.py` + `docs/ma/DATA_QUALITY.md`.
   - Ensure `hotspots.ts`, `near.ts`, and `rates.ts` from `new-features` respect `usStates.ts` bounds/agency/measures when merged (right now `near.ts` hardcodes Pennsylvania's bounding box).
3. **Data Pipeline & Quality Maintenance**
   - Update `README.md` status line (still says `Stage 0 (setup)`) and document Massachusetts + Stages 9–12.
   - Keep `docs/DECISIONS.md` synced when merging `new-features` (decisions 70–76, renumbered because main took 68–69) and `add-massachusetts`.
   - Check GitHub Pages 1 GB size budget once both PA and MA tiles + parquet files are built (~350 MB for PA alone).
4. **Testing, Performance & Deployment**
   - Run full `pytest` and `npm --prefix web test` after branch merges.
   - Run `npm --prefix web run preview -- --base /pa-crash-map/` and verify range requests / PMTiles / DuckDB-WASM lazy loading.
   - Deploy finished build to `gh-pages` via `npm --prefix web run deploy`.

---

## Visual Design Work Log (Antigravity / Gemini)

> Updated after every visual design pass so Claude knows exactly what changed.

### Pass 1 — Completed & Published to `main` + `gh-pages` (2026-12-18)
Applied cleanly on top of `origin/main` (`f08a45d`, preserving the hexagon cross-fade and keeping `add-massachusetts` untouched locally), pushed to `origin/main`, and published to GitHub Pages (`gh-pages`). Verified with `npm test` (16/16 passing on `main`, 21/21 on `add-massachusetts`), `tsc --noEmit` (0 errors), `npm run build`, and live browser visual QA (dark mode, light mode, expanded panels, Philadelphia zoom + crash popup, hex hover tooltip, 0 console/network errors).

**Files modified (presentation-only; all existing DOM `#id` hooks, URL params, SQL, and state logic untouched):**
- `web/src/style.css` — Full visual design system upgrade:
  - Denser Flight Deck–inspired frosted glass (`--glass: rgba(14,15,19,0.86)` dark / `rgba(255,255,255,0.90)` light, `blur(20px) saturate(160%)`, `--glass-elevated`, `--surface-card`) to eliminate map-label and hex bleed-through.
  - Custom thin translucent scrollbars (`.panel`, `.about`), custom `<select>` styling with inline SVG chevron, and custom SVG chevrons on `.panel > summary` and `.filters > summary`.
  - Unified `.brand-pill` glass lockup, single-row segmented control (widened `.panel` to `316px` so `"Serious injuries"` never wraps), `white-space: nowrap` on `.about-button`.
  - New styling classes: `.kpi-grid`, `.kpi-card`, `.kpi-value`, `.kpi-label`, `.kpi-dot`, `.kpi-note`, `.legend-bar`, `.legend-seg`, `.legend-ticks`, `.legend-hint`, `.hex-tip`, `.card-badge`, `.card-badge-dot`, `.card-when`, `.chart-head`, `.chart-readout`, `.clock-scale`, `.swatch-mini`.
  - Responsive fixes: mid-width breakpoint (`641px–1040px`) and `max-height: calc(100% - 108px)` on `.panel.side` so bottom-right MapLibre attribution stays clear.
- `web/index.html` — Wrapped `#brand` in `.brand-pill.glass.pill` with inline Keystone SVG mark, added inline magnifying glass SVG inside `.search`, changed `#totals` from `<p>` to `<div>` for KPI grid, added `#hex-tip` container.
- `web/src/main.ts` — Presentation-only updates:
  - Replaced `◐` theme toggle with crisp Sun/Moon inline SVGs and adapted dot `circle-stroke-color` (`#fff` in light mode, `#000` in dark mode).
  - Rendered `#totals` as a 3-column `.kpi-grid` with Okabe-Ito severity indicator dots + `.kpi-note`.
  - Upgraded `#legend` to a compact horizontal stepped color bar for hexagons, dynamically updated `#show-label` when zoomed into dots, and added live hexagon hover readout (`#hex-tip`).
  - Enhanced crash card popup (`showCards`) with a severity-colored dot inside a year badge pill and auto-dismiss when zooming back out below `DOT_ZOOM`.
- `web/src/charts.ts` — Added live `.chart-readout` hover feedback in `columns()` and `clock()` headers, plus a `Fewer → More` color ramp legend beneath the Crash Clock.

**Future Visual Pass Ideas (Optional):**
- Custom glass autocomplete dropdown replacing native `<datalist>` for search (fuzzy prefix match + `County`/`Town` badges + Enter-to-jump).
- Floating bottom-center time-lapse playback scrubber (play/pause, draggable progress bar, 1×/2× speed).
- Visual polish for `new-features` UI (`hotspots.ts`, `near.ts`, `rates.ts`) once Claude merges that worktree.
- Visual polish for the "both states" page (`web/both.html` + `web/src/both.ts`, added by Claude, 2026-12-21): a map-only page, opened by the new "Both" button in `#state-switch`. It reuses the existing classes and adds none. It has no light theme yet. Its hexagon and dot colors, sizes and opacity are copied from `main.ts`, so a change there must be made in `both.ts` too.
