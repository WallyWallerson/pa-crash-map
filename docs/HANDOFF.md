# Claude ↔ Visual Design Handoff

This file coordinates work between **Claude** (architecture, data pipelines, multi-state logic, features, git merges, testing, deployment) and **Antigravity / Gemini** (visual design, CSS design system, UI polish, cartographic styling, browser visual QA) so neither overwrites the other's work.

---

## Ownership Boundaries (Do Not Cross Without Logging Here)

| Lane | Owner | Files Owned | Rules |
|---|---|---|---|
| **Visual Design & UI Polish** | Antigravity (Gemini) | `web/src/style.css` (full ownership), plus presentation-only polish in `web/index.html`, `web/src/main.ts`, `web/src/charts.ts`, `web/src/card.ts` | **Never** rename/remove existing DOM `#id` hooks, URL params, `aria-*` contracts, DuckDB SQL, `state.ts`, `stats.ts`, `usStates.ts`, `db.ts`, or `pipeline/*`. Keep all Vitest tests green. |
| **Engineering, Data & Features** | Claude | `pipeline/*`, `tests/*`, `web/src/db.ts`, `web/src/state.ts`, `web/src/stats.ts`, `web/src/usStates.ts`, `web/src/hexgrid.ts`, `web/src/insights.ts` (data/logic), `web/scripts/*`, git merges & deploys | When adding new UI sections (e.g., from `new-features`: hot spots, stories, near me, rates), reuse the CSS tokens & classes in `web/src/style.css` (`.glass`, `.card-section`, `.kpi-grid`, `.badge`, `.chip`, etc.) and note any new UI elements here for visual polish. |

---

## Current Repo State (Snapshot: 2026-12-21)

- Everything is on `main`: Massachusetts, Stages 9-12 and the "all states" page are merged. The old backlog (merging,
  Massachusetts data, README, size check) is done. The site has since moved to Cloudflare Pages (decision 95).
- `.claude/worktrees/new-features` is an old, already merged worktree.

### California, 2026-12-22 (decisions 155-161): for the visual lane
- `?state=ca` is new. No new classes and no change to `style.css`. It colors whole towns instead of hexagons, with the same code as Colorado in 2021.
- Its totals are over a million, which didn't fit in the number cards, so `updateTotals()` in `main.ts` sets a smaller font on those (inline). A rule in `style.css` would be nicer.
- On `both.html`, California joins Oregon's "Western states" button by itself. New York's map layer is now called `towns-ny`.
- The text under California's totals is long on purpose: please keep it visible.
- `web/public/share.png` was remade: its western box shows Oregon, California, Utah and Colorado.

### Colorado, 2026-12-22 (decisions 141-147): for the visual lane
- `?state=co` is new. No change to `style.css`. New filter button: Elk.
- In 2009-2011 and 2021 Colorado's towns are colored instead of hexagons, with the hexagons' colors. The legend is longer then.
- `web/public/share.png` was remade: its box now shows Oregon and Colorado together.

### Oregon, 2026-12-22 (decisions 133-139): for the visual lane
- `?state=or` is new. No new classes and no change to `style.css`. New filter button words: "Deer or elk", "Rollover".
- `both.html` has a new button "Western states" / "Eastern states" next to the state picker (made in `both.ts`, class `about-button glass pill`; the gap is an inline style on `#state-picker`).
- `web/public/share.png` was remade: Oregon has its own box at the bottom left.

### Utah, 2026-12-22 (decisions 148-154): for the visual lane
- `?state=ut` is new. No new classes and no change to `style.css`. New filter button words: Train, Bus or rail transit, Alcohol or drugs, Wild animal.
- `web/public/share.png` was remade: Oregon, Colorado and Utah share the box at the bottom left.

### New Hampshire, 2026-12-22 (decisions 129-130): for the visual lane
- On `both.html` only. No change to `style.css`. Its dots (`dotLayer()` in `look.ts`) also show zoomed out, smaller, because it has no hexagons. **Don't make them bigger there:** on a phone
  they would melt into one orange shape and make the state look dangerous.
- The legend has one more row for those dots, and the totals say "not published" (class `.muted`) instead of a number.
- `web/public/share.png` was remade with New Hampshire.

### Maryland, 2026-12-22 (decisions 124-127): for the visual lane
- `?state=md` is new. No new classes and no change to `style.css`. New: a muted note under the "type of crash" chart
  (`typeNote`), and the search answers "Did you mean Baltimore City or Baltimore County?" in `#status`.
- `web/public/share.png` was remade with all eleven states.

### Vermont, 2026-12-21 (decisions 119-122): for the visual lane
- `?state=vt` is new. No new classes and no change to `style.css`. New filter buttons: Moose, Night.
- A hot spot's card says "fatal crashes" and "injury crashes" there, because Vermont counts crashes, not people.
- Street names on cards now write "US", "VT" and route letters in capitals ("US-7", "VT Route 2A"), in every state (`titleCase()` in `card.ts`).
- The page titles for shared links say "Virginia to Maine".

### Maine, 2026-12-21 (decisions 111-118): for the visual lane
- `?state=me` is new. No new classes and no change to `style.css`. New filter buttons: Moose and Any animal.
- The all-states map now opens a little further out, because Maine is far to the northeast.

### Rhode Island, 2026-12-22 (decisions 131-132): for the visual lane
- Only on `both.html`: orange dots for its fatal crashes at every zoom, like New Hampshire (`fatalOnly` in `usStates.ts`). No new classes, `style.css` wasn't touched.
- The totals table there now has two rows that say "(fatal crashes only)" and "not published", so it is taller. In the state picker the letters "RI" barely fit.
- `web/public/share.png` was remade with Vermont, New Hampshire and Rhode Island.

### Virginia, 2026-12-21 (decisions 104-109): for the visual lane
- `?state=va` is new. No new classes and no change to `style.css`. New filter buttons: Drowsy, No seatbelt, Urban area, Rural area, and Virginia's own
  words "Truck or bus", "Driver 15–20" and "Driver 65+" (`flagWords` in `usStates.ts`).
- The line under the totals is longer when the years include 2025 or later (`ruleChange`). The Compare button says "Counties, cities" there.

### Delaware, 2026-12-21 (decisions 102-103): for the visual lane
- Delaware (`?state=de`) uses only existing classes; `style.css` wasn't touched. New: a muted note under charts and tables that compare years (`ruleChange`).

### New York and Connecticut, 2026-12-21 (decisions 91-94): for the visual lane
- `both.html` shows New York's towns (map layer `ny`) on the hexagons' color scale, and its totals are now one small table
  (class `.compare`) instead of number cards. "Deaths" there became "Fatal crashes", which filters the dots too.
- **The state buttons are gone** (decision 99). `#state-picker` holds one button (`.state-button`) that opens a small clickable map
  (`#state-menu`, class `.state-menu`). `.state-switch` no longer exists. The states' outlines are the map layers `state-border*`.
- **The picker has region tabs** (decision 101): `#state-menu` now holds "All states together", a `.segmented` row (Northeast, South,
  Midwest, West), and the region's map and list. New rules sit in the `.state-menu` block of `style.css`. `outlines.ts` is generated: don't edit it.
- **Write only `backdrop-filter` in `style.css`, never `-webkit-backdrop-filter` after it.** The build adds the `-webkit-` line itself; with
  both written, it kept only that one, and the live site's panels had no blur.
- `web/public/share.png` was remade with all four states. The site is now at https://keystone-crash-map.pages.dev/ (decision 95).
- `style.css`: `.kpi-card` has 6px side padding and `.kpi-label` a 3px gap, so "Serious inj." fits next to a scrollbar.

### New on 2026-12-21 (decisions 84-88): for the visual lane
- **The owner chose to keep the current look** (decision 90): small polish only, no new design.
- `web/src/look.ts` now holds the hexagon and dot colors and sizes, the legend, the crash card and the state buttons for
  both pages. Change them there, not in `main.ts` or `both.ts`.
- New `#loading` pill (class `.playing`) while the first crashes load. Time-lapse and the CSV download moved into a closed
  `#more` section (class `.filters`). `#near-me` and `#near-address` now share one box.
- GitHub now runs all tests on every push. Pull `main` first, and look for the green check after pushing.
- The site opens on `both.html` ("All states"). One state is `?state=pa` or `?state=ma`.
- New parts, using existing classes: `#near-address` form, `#share-view`, `#share-status`, the "Before/after" compare
  mode, and a chip on hot spot cards. One new class in `style.css`: `.address-box`.
- The compare buttons are short on purpose ("Counties", "Towns"...): five of them must fit in one row.
- `web/public/share.png` (1200x630) is the link preview picture. Remake it when the look changes.

### Claude's audit, 2026-12-21: changes in shared visual files
- `charts.ts`, `columns()`: bar heights are now `calc(share * (100% - 18px))`. 18px is `.col-value`'s height plus
  margin in `style.css`; before, every bar above about 80% of the tallest was squeezed to the same height.
  **If you change `.col-value`'s size, change the 18px too.**
- `card.ts`, `titleCase()`: "Bearse's Way", not "Bearse'S Way".
- `main.ts`: totals show before the map has loaded; search ignores capitals and says when it finds nothing.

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
- Visual polish for the "both states" page (`web/both.html` + `web/src/both.ts`, added by Claude, 2026-12-21): a map-only page, opened by the "All states" button in `#state-switch`. It reuses the existing classes and adds none. It has no light theme yet. Its hexagon and dot colors, sizes and opacity are copied from `main.ts`, so a change there must be made in `both.ts` too.
