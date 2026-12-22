# Decisions (from our interview, 2026-12-16)

Everything we agreed on before building. If we change our mind, update this file.
Look and feel details are in [DESIGN_BRIEF.md](DESIGN_BRIEF.md).

## How we work
1. Stop after each stage; explain; wait for an OK before the next one.
2. Claude runs the commands and shows the output, plus the commands to repeat them.
3. Explanations: lots of detail (new files line by line, and the ideas behind them).
4. Just for fun / learning. No deadline.
5. Everything stays on this Windows PC, in this folder. No GitHub copy until Stage 8.
   If work moves to the Mac too, set up a *private* GitHub backup then.
6. Package versions are locked to exactly what we tested (`requirements.txt`, and later `package-lock.json`).

## Data
7. Claude downloads the files from PennDOT (free, no account): the dictionary and 2024 first.
8. Build and test everything with 2024, then add all years 2006–2025 (about 500 MB of zips).
9. 2025 is included and labeled **preliminary** everywhere.
10. Claude looks up PennDOT's official yearly totals for the data quality report (with sources).
11. County and municipality boundaries come from PennDOT/PASDA open data (terms checked first).
12. Population for "per 10,000 residents": **2020 Census** counts, the same number for every year, labeled.
13. If older years didn't record a detail, those crashes show as **"Not recorded"** (with a note), never quietly dropped.

## Map
14. Background map: **OpenFreeMap** (no key, no account). Terms checked in Stage 5.
15. Zoomed out: hexagons, toggle between crashes / deaths / serious injuries.
16. Dots appear at about "one town's streets" zoom (fine-tuned in Stage 4).
17. Fatal crash dots drawn on top and a bit bigger, then serious injury, then the rest.
18. By default the map shows **all** reportable crashes, including no-injury ones.
19. Clicking a spot with several crashes: "3 crashes here" with ← → arrows.
20. Crash card: day of week, month, year + hour (e.g. "A Sunday in March 2024, around 5 PM"), no names, no blame language.
    (Changed in Stage 1: PennDOT's data has no day-of-month column, so a full date isn't possible.)
21. Severity in plain words with the official term, e.g. "Someone was killed (Fatal)".
22. Street name on the card and CSV, *if* the ROADWAY table has it (checked in Stage 1).
23. Search: counties and towns only (no street-address search, which needs an outside service).
24. "Near me" button (MapLibre's built-in one; location never leaves the phone).

## Filters, charts, extras
25. Filters work on everything (dots, hexagons, charts, CSV) using **DuckDB-WASM** and one small data file per year.
26. First visit loads **2021–2025**; older years load when the slider is widened.
27. Leaderboard and report cards show totals **and** per-10,000-resident rates.
28. All Stage 6 extras: crash clock + charts, town report card, guided tours, compare + time-lapse.
29. Compare mode: two counties, two towns, or two years.
30. Every chart has a "Show as table" button (for screen readers and number lovers).
31. CSV download: plain-word labels + CRN, up to 100,000 crashes at a time.
32. Guided tour stories are chosen after Stage 3, from real numbers.

## Look
33. Style inspired by Flight Deck's map (borrow the style, not its code or images).
34. Dark by default, with a light-mode button.
35. Accent color: **Mono** (white on dark, near-black on light; picked in Stage 6 from Mono, Mint, Iris); severity colors stay color-blind-safe.
36. Name: **Keystone Crash Map** (chosen at launch; replaced the placeholder "Fender Bender Finder"). Address stays /pa-crash-map/.
37. Audience: anyone. English only for now.
38. Current Chrome, Edge, Firefox, Safari (incl. iPhone) from about the last 2 years.
39. No analytics, no tracking, no cookies.

## Tools, testing, launch
40. Tests: pytest for data steps; a few Vitest tests for the trickiest website logic (like URL filters).
41. WSL + tippecanoe installed at the start of Stage 4.
42. Hosting: **Cloudflare Pages** (chosen at Stage 4; replaced by 61). Site is ~345 MB in ~130 files (Stage 5: tiles now carry the crash card details), biggest 12.6 MB (limit 25 MiB per file, 20,000 files); no traffic cap like GitHub Pages' 100 GB/month; the finished folder is uploaded directly, so data files stay out of git. Nothing signed up or uploaded until Stage 8, with OK. Check range requests (needed by PMTiles) before launch.
    Code will be public with an MIT license under the name **WallyWallerson**. Nothing goes online without an OK for each step.

## Added in Stage 5
43. Each dot in the map tiles carries what its crash card shows, so cards appear instantly with no database.
44. DuckDB only downloads (8 MB, compressed) the first time a filter is used. A first visit is about 2 MB.
45. Light mode flips the hexagon colors so darker always means more crashes on a light map.
46. ~~Search uses a box around each place's crashes~~ Replaced in Stage 6: search zooms to each place's real border.

## Added in Stage 6
47. Borders and population come from the **U.S. Census Bureau** (public domain), not PennDOT's PASDA files, because
    PASDA's terms make every user promise to defend the state against lawsuits. Census towns are matched to PennDOT's
    town codes by county + name; every town that has a crash matched (2,575 of 2,584 codes).
48. Accent color: Mono (see 35).
49. "Outside PA" keeps the rectangle: checked against the real outline, only 21 of 2.4 million located crashes are
    more than 1 km outside Pennsylvania.
50. Per-person numbers use the 2020 Census count, and say that people who crash in a place may live elsewhere.
51. Guided tours use the 5 newest complete years; each story's main claim is checked when the data is built.
52. CSV downloads stop at 100,000 crashes (zoom in, pick fewer years or add a filter); codes become words, and
    values that look like spreadsheet formulas get a ' in front so they can't run.
53. Hour of day is a filter (and in the link), so the hour time-lapse is just the filter stepping 0 to 23.

## Added in Stage 7
54. Hexagons fade as you zoom in: 80% strength at zoom 6, gone at zoom 13 where the dots start. The legend shows
    the 80% colors.
55. Only the hexagon size for the current zoom is downloaded and built; other sizes wait until you zoom to them.
    First visit: 27 files / 4.4 MB / one 166 ms freeze before, 17 files / 2.4 MB / no freeze after.
56. "About the data" is a pop-up window (a <dialog>), not a second page, so a link to a view keeps working and there's
    nothing extra to host. Its numbers come from the data files, never typed in by hand.
57. Accessibility: on/off buttons use aria-pressed (not radio/tab roles, which promise arrow-key moves we don't
    have); the smallest chart text is 11 px; the map takes Enter to open the crash cards in the middle; the dot colors
    and charts were already color-blind-safe (Okabe-Ito, magma, one-hue blues) and every chart has "Show as table".
58. Opening a report card on a middle-sized screen (when the place wouldn't fit between the two panels) folds the
    Explore panel away; one click opens it again.
59. A zip is unzipped again whenever it changed (size or time differs from when it was last unzipped), so a
    fresh download of the preliminary year is never silently ignored. The old folder is deleted first.
60. Files the website never reads are not built: by_municipality.json and by_flag.json were removed (1 MB).
61. Hosting moved from Cloudflare Pages to **GitHub Pages** (replaces 42). Checked at launch: Cloudflare Pages (and
    Workers static assets) always send the whole file for a range request, and the PMTiles map library refuses
    that ("Check that your storage backend supports HTTP Byte Serving"), so no crash dots would show. GitHub
    Pages answers range requests (tested: 206 Partial Content). Cloudflare R2 would work but may ask for a credit
    card. Free GitHub Pages needs a public repo, so pa-crash-map is public (MIT license, see 42).
62. All file paths are relative to the page (Vite base "./"), because GitHub Pages serves the site in a
    sub-folder (/pa-crash-map/). Tested with `npm run preview -- --base /pa-crash-map/`.
63. `npm run deploy` force-pushes the built site to the gh-pages branch, so the repo holds only the newest copy of
    the ~350 MB of data instead of a new copy every year.
64. Phones (640px or narrower): the top bar uses two lines (name + About, then search), the panels start below it,
    and only one panel is open at a time, so nothing covers anything else. Checked at 375x812 and 375x667.
65. The About window links to the GitHub repo for code and feedback (issues).
66. Hexagons use our own grid laid out on the flat web map (`pipeline/hexgrid.py`, drawn by `web/src/hexgrid.ts`)
    instead of H3. H3 hexagons are made for a round Earth, so on the flat map they looked tilted and uneven; ours
    are straight, pointy side up, in neat rows. Same 3 sizes (about 250, 36 and 5 km² on the ground in PA).
67. No empty zoom between hexagons and dots: hexagons fade from 80% (zoom 6) to 35% at zoom 13, where the dots
    start, then fade to 0 by zoom 13.5 underneath the dots. Before, they were nearly invisible from about zoom 12.
68. Hexagons never disappear while zooming. Each size used to hide itself at a fixed zoom (8 and 10.5) while the
    next size was still downloading and being built, so the map went blank for a moment, and again after every
    change to years or filters. Now a size only takes over once its data is ready (`showOnly` in `web/src/main.ts`);
    until then the old size stays on screen, and the size on screen is never emptied. Decision 55's download
    savings stay. The legend describes the size on screen.
    If the new data can't be downloaded (say, a phone lost signal), the old size is hidden instead of showing old
    numbers under the new legend, and the map says something went wrong.
69. Hexagon sizes cross-fade: when a new size is ready, it fades in while the old one fades out over 0.35 seconds
    (`showOnly` in `web/src/main.ts`), instead of a hard swap. Visitors whose device asks for less motion
    (prefers-reduced-motion) get the instant swap.
70. Intersection hot spots (Stage 9). PennDOT has no intersection ID, so one intersection = crashes PennDOT marked
    "at an intersection" (INTERSECTION flag), with the same two street names (either order) from ROADWAY, mapped
    within 150 m (~500 ft) of each other (the same two streets can cross twice, like Fifth Av and Penn Av in
    Pittsburgh). Crashes with one street name or no location are left out (2.5% of mapped intersection crashes).
    Ranked by all crashes in the newest 5 years (the map's opening years); the 20-year total is on the card.
    At most 50 are shown: enough to show where the busiest corners cluster, few enough that the zoomed-out map
    stays clean and the list stays short (number 48 now has 39 crashes in 5 years). A tie at the cut-off is
    left out rather than picked by chance (48 shown now).
    The list doesn't follow the year and filter settings, and says so.
71. Hot spot look: a soft cyan glow when zoomed out (cyan isn't in the magma hexagon colors or the dot colors),
    fading into a cyan ring with a dark edge from zoom 12 to 13, where the crash dots start. Clicking a crash dot
    inside a ring still opens that crash; clicking elsewhere in the ring opens the hot spot card.
72. Safety stories (Stage 10) extend the Stage 6 tours instead of a second system: same file (tours.json), same
    panel tab, renamed "Stories". Four new ones, each picked because the pattern is strong in 2020-2024 and its
    columns are in the data dictionary: snow and ice (SNOW_SLUSH_ROAD, ICY_ROAD, SV_RUN_OFF_RD), motorcycles
    (MOTORCYCLE), after dark (ILLUMINATION codes 2, 3, 6), intersections (INTERSECTION, COLLISION_TYPE 4 = angle,
    RUNNING_RED_LT, RUNNING_STOP_SIGN). Each main claim is checked when the data is built (the build stops if a
    new year no longer supports it), and every number in the text is counted from the data.
73. Story links: each story has a rule for which crashes it's about (pipeline/tours.py MATCH). The map tiles carry
    each crash's matching story ids ("stories"), so a crash card links to them with nothing extra to load. A hot
    spot links to a story when more than half of its crashes in 2021-2025 match it (so every hot spot links to
    Intersections). The 2020 story is about a year, not a kind of crash, so nothing links to it.
74. New filters "Dark" (ILLUMINATION 2, 3, 6: not a PennDOT yes/no flag, so state.ts has its SQL) and "Snowy road"
    (SNOW_SLUSH_ROAD), so the stories can set them and anyone can use them.
75. Crash rates (Stage 11) replace the mixed per-1,000 / per-100,000 numbers with two units: per 10,000 people a
    year, and per 100 million miles driven (the usual road-safety unit). Rates are the default on the top-10
    counties chart; a switch shows plain numbers. Population: Census, each year's own number (the April 2020
    count, then July estimates 2021-2025; earlier years use the 2020 count). Miles: PennDOT Highway Statistics
    "Travel by jurisdiction", daily miles on all public roads in each county, times the days in the year; 2021-2025
    only, so per-mile rates are off for earlier years. PennDOT has no town miles, so towns get per-person rates only.
    The PDFs are read once by pipeline/miles.py into pipeline/county_miles.csv (in git), checked row by row and
    against PennDOT's statewide total. Every place card says small places can swing a lot by chance. No top-10
    towns list: tiny towns would fill it by chance.
76. "Near me" (Stage 12) is a button in the Explore panel, separate from the map's location button (decision 24).
    It asks the browser for the location once, then on this device: draws a dashed 1-mile circle, counts the
    crashes inside it (DuckDB, same years and filters as the map) and finds the nearest of the hot spots. Nothing
    about the location is sent or saved: no request contains it, and every crash file is ONE parquet row group
    (pipeline/summaries.py checks this), so the browser downloads the same parts of the files wherever you are.
    Outside Pennsylvania's box nothing is looked up. The circle disappears when its card closes.
77. Merging Massachusetts with Stages 9-12 (Dec 2026). Pennsylvania keeps exactly what Stages 9-12 built.
    Massachusetts keeps its own words and files, and gets the parts of Stages 9-12 its data supports. Each state in
    web/src/usStates.ts says whether it has hot spots and miles driven (`hotspots`, `miles`). places.json differs by
    state (PA: population by year; MA: the 2020 count and each town's county), so its columns are read by name, and
    rates per 10,000 people use the 2020 count for every Massachusetts year (web/src/rates.ts, placePeople).
78. Massachusetts hot spots (pipeline/hotspots_ma.py) use MassDOT's map placement instead of street names. MassDOT
    records how each crash was put on the map (GEOCODING_METHOD_NAME); "At Intersection" puts it on the
    intersection's own point, so one intersection = one point (rounded to about 1 m). In 2022-2026, 175,130 such
    crashes sit on 44,729 points. Only those crashes count, so a hot spot's real number can be higher: the card says
    so. Pennsylvania's way (two street names within 150 m) fits poorly: only about 70% of MA intersection crashes
    list two streets, and one street is often spelled two ways ("MAIN STREET", "MAIN ST Rte"). Names drop an empty
    route (" Rte" with no number); route numbers stay. Same top 50 and tie rule as Pennsylvania.
79. Massachusetts "Serious injury" filter: crashes whose worst injury (MAX_INJR_SVRTY_CL) is "Suspected Serious
    Injury (A)" or "Non-fatal injury - Incapacitating", the two wordings MassDOT's IMPACT definitions count as
    serious (the wording changed in 2019; 2018 has 2,198 such crashes, 2019 has 2,315). It counts crashes, not
    people: MassDOT has no count of seriously injured people, so the "People injured" measure stays. A severity
    button can now name its own column (usStates.ts `column`), and the dots use the same rule, so these crashes are
    orange like Pennsylvania's serious ones. Massachusetts also gets the "Snowy road" filter (its data has it).
80. Near me works in either state: it looks things up only inside the shown state's box (usStates.ts `inState`)
    and names that state's agency. Massachusetts has no rates per mile driven: no official free table of miles
    driven by Massachusetts county was found yet (see README).
81. Massachusetts starts in 2002. MassDOT's 2000 and 2001 hold only 58 stray records (3 and 55 crashes; its real
    coverage starts in 2002, docs/ma/DATA_NOTES.md). As years they made the charts start near zero and the "still
    being updated" note read "2000–2026". build_ma.py keeps them in the quality report but leaves them out of
    ma_crashes.parquet (`FIRST_YEAR`). It also stops if a crash number appears twice, instead of counting that crash
    twice. Both states now write their per-year crash files with one shared function (summaries.write_crash_files),
    which stops the build if a file has more than one row group (Near me privacy, decision 76). Massachusetts' files
    had two row groups in most years before this.
82. Massachusetts streets: MassDOT often ends a street with "Rte" and no route number ("MAIN ST Rte"), and writes the
    same street without it too. 365,000 crashes had it, so one street counted as two in "Streets with the most
    crashes" (Falmouth Rd in Barnstable, 2022-2026: 596 + 167 instead of 763). build_ma.py now drops an empty "Rte"
    (EMPTY_ROUTE, the rule hot spots already used, decision 78); real routes ("Rte 90 E") stay. Different spellings
    ("MAIN ST", "MAIN STREET") are NOT merged: that would be a guess. Massachusetts population now comes from the
    same Census file as Pennsylvania's (sub-est2025.csv); the old one was no longer downloaded, so a new computer
    couldn't build Massachusetts.
83. If the background map's server (OpenFreeMap) is down, both pages switch to a plain dark background and still show
    the crashes (ui.ts, plainMapIfDown). Before, the page stayed empty with no message.
84. The site opens on all states at once (both.html), by the owner's wish. index.html without any settings or map
    position forwards there; one state is always `?state=pa` or `?state=ma`. A link with settings but no state is an old
    Pennsylvania link and still opens Pennsylvania. Each state's totals stay apart (decision 77).
85. "Near this address" sends the typed address to the U.S. Census Bureau's address finder, only when the button is
    pressed, and says so next to the box. Compared on 8 public buildings and corners (Dec 2026): the Census found 7 of the 8
    (it mistook Boston's City Hall Square for City Hall Avenue), both street corners included. Photon (OpenStreetMap) gave a
    different address, without saying so, for 4. The Census server doesn't allow normal requests from web pages, so the
    answer comes as a script
    (JSONP), the way its documentation describes. The card shows the address it found, so a wrong match can be seen.
86. "Before/after" (Compare tab, and a button on hot spot cards): crashes mapped within 250 feet of a spot, the same number
    of complete years (at most 5) on each side of a year the visitor names. That year and unfinished years are left out.
    The whole state's change is shown next to it. The text says it can't prove a cause: the site knows nothing about road work
    or traffic, and spots picked for many crashes often have fewer later by chance.
87. Massachusetts rates use each year's own Census population, like Pennsylvania's (replaces the 2020-count part of
    decision 77). A newest year that wasn't over when it was downloaded counts for the share that had passed
    (`newest_year_share` in meta.json: 0.962 for 2026). Late reports can still make that year a little low, and the site says so.
88. GitHub runs both test suites and the website build on every push (.github/workflows/tests.yml).
89. The next state is Connecticut, and it fits on GitHub Pages (docs/NEXT_STATE_PLAN.md).
90. The owner looked at four new designs and kept the current look. Both pages now share one file for how crashes look
    (web/src/look.ts), so they can't drift apart. Time-lapse and the CSV download sit in a closed "More" section.
91. Connecticut is built but offline (`offline` in web/src/usStates.ts): the data has no clear license, so it waits for the
    University of Connecticut's answer. The site and its data leave it out of every published build. Connecticut counts fatal
    crashes and injury crashes, not people, because the number of people is only in a table with personal details (docs/ct/DATA_NOTES.md).
92. New York connects the states on the all-states map only. The state publishes each crash's town, not its place, so towns are
    shaded on the hexagons' color scale (same color = same number of crashes per area). Dots: New York City (NYPD), and fatal
    crashes elsewhere (U.S. NHTSA). No page of its own, because the three sources can't be mixed in charts (docs/ny/DATA_NOTES.md).
93. The all-states map has one filter, "Fatal crashes", for hexagons, towns and dots: the only one that means the same in every
    state. It replaces "Deaths" there. It opens on the years every state has (2021-2024 now), so a color doesn't mean "fewer years of
    data"; other years can be picked, and the page says which state has fewer.
94. The site can run on Cloudflare Pages for free: `npm run build:cloudflare` cuts the tile files into 128 KB parts, because Cloudflare
    doesn't send part of a file (decision 61). Tested here on a server that never sends parts of files, not on Cloudflare itself. The live
    site stays on GitHub Pages until the owner decides to move.
95. The University of Connecticut said yes (told to us by the owner, 21 Dec 2026), so Connecticut goes online (ends the waiting in
    decision 91; it still counts crashes, not people). The site moves to Cloudflare Pages, https://keystone-crash-map.pages.dev/: free,
    no card, no limit on visits or total size, only 20,000 files and 25 MB per file. Cloudflare suggests its newer "Workers" for new
    sites, but a free Workers address contains the account's name, and Pages' doesn't. The old GitHub address forwards to the new one and keeps
    the rest of the link. The site's data is backed up in the `site-data` branch (`npm run backup`).
96. Other states' hexagons are cut at New York's border (hexcuts.json, pipeline/build_ny.py), so see-through colors never mix.
    A cut hexagon keeps its whole count: it's the same hexagon, only drawn smaller.
    One or two hexagons per size lie completely in New York (a few wrongly placed or border crashes). They aren't drawn, but
    their crashes stay in the totals and on each state's own page.
97. Connecticut has five stories (pipeline/tours_ct.py): deer, after dark, on foot, snowy roads, and 2020. They say "fatal crashes",
    never "deaths" (decision 91), and use the 5 newest years before the preliminary one. Connecticut also gets the "Dark" filter.
    Its crash cards don't link to the stories: that would need the map tiles rebuilt with a `stories` column.
98. The states' outlines are drawn over the hexagons (pipeline/borders.py, Census shapes): all of them on the all-states map, only
    its own on a state's page. The background map's own borders were tried first, but they also cover Canada and every other state.
99. The row of state buttons became one button next to the site's name, which opens a small clickable map with the names under it
    (`statePicker()` in look.ts). A new state needs its outline in `outlines.ts` and its number in pipeline/borders.py.
100. Hexagons never stick out past the states' outlines, over a neighbor or the water (pipeline/borders.py, `hexcuts/`). On a state's
    own page they are cut at that state's outline. On the all-states map they stay whole between two states that both have hexagons,
    and are cut everywhere else: at the coast, at New York, and at states the site doesn't have. This replaces decision 96's file; its
    rule stays: a cut hexagon keeps its whole count, and the few that lie completely outside (12 of Pennsylvania's 20,171 smallest
    ones, with 19 crashes in 20 years) aren't drawn but still count in the totals. The cuts come from the outlines alone, so new
    crash data doesn't change them. An empty hexagon inside the outline has no recorded crashes: it is not filled in.
101. The state picker shows one region of the country at a time: Northeast, South, Midwest or West, the Census Bureau's own four
    (Delaware, Maryland and Washington, D.C. are in its South). It opens on the region of the state on screen. States without data
    are drawn as empty outlines and can't be clicked. All 50 outlines are made once by pipeline/outlines.py, so a new state only
    needs its entry in usStates.ts to appear (replaces decision 99's hand-made outlines).
102. Delaware is added, 2010-2025 (docs/de/DATA_NOTES.md). It counts crashes, not people, like Connecticut. Its "Non-Reportable" crashes are
    left out, and About says how many. 2009 and 2026 are left out because they are incomplete. No seat belt filter (the field misses nearly
    all fatal crashes), no speeding or distraction filter (main cause only), no hot spots, no street names and no crash numbers. Crashes
    outside every town are a place of their own in each county ("Outside a town").
103. When a state changes which crashes it counts, the site says so next to everything that compares years across that date (`ruleChange` in
    usStates.ts). Delaware's damage limit went from $1,500 to $2,000 on September 30, 2021.
104. Virginia (`va`) joins VDOT's two crash services, because neither has every year: 2009-2016 from the old one and 2017-2026 from the
    new one (docs/va/DATA_NOTES.md). 2026 ends on September 30 and is shown as preliminary, with rates for the part of the year it covers.
105. Virginia's 38 independent cities stand next to its 95 counties, because they aren't inside one. Towns are inside a county. So counties and
    cities add up to the state, and no crash counts twice. Names say what they are ("Fairfax County", "Fairfax City").
106. Virginia's reporting rule changed on July 1, 2025 ($1,500 to $3,000 of damage). Totals that include 2025 or later say so, and the
    stories use 2020-2024, the 5 newest complete years under one rule. The Hampton Roads story uses the hot spots' years, because it describes that list.
107. A Virginia hot spot is one VDOT "node", its own number for an intersection, with the intersection crashes within 250 feet.
108. House numbers are taken out of Virginia's street names, like Massachusetts'. Police type that field by hand, so a number only stays when it's
    a route, exit or mile marker, or the crash's own route number in VDOT's list.
109. Virginia goes on the live site. The owner decided this on December 21, 2026, knowing VDOT's license text (docs/va/DATA_NOTES.md) and
    with no written yes from VDOT on file here. The site names VDOT as the source and shows its warning. If VDOT objects, take Virginia off.
110. Hexagons fade evenly while zooming in: 80% strength at zoom 6, 25% at zoom 13 where the dots start, 0 at zoom 14 (replaces the numbers in
    decision 67, where nearly all of the last fading happened in half a zoom level). The all-states map now swaps hexagon sizes the
    same way as a state's own page: the old size stays until the new one can be drawn, then they cross-fade (decisions 68 and 69,
    now `hexSwapper()` in web/src/look.ts). MapLibre does the animation, because setting the strength every frame made the fade late.
111. Maine (`me`) is finished on the branch `add-maine`, but not merged or published: its license text doesn't say whether the data may be published
    again (docs/me/DATA_NOTES.md has the exact words). It goes online when MaineDOT says yes in writing.
112. Maine's crash points come from MaineDOT's dataset on ArcGIS Online, 2016-2026, so the federal FARS backup isn't needed. It opens nothing new on the
    all-states map: the opening years stay 2021-2024, and Maine shows "–" before 2016.
113. Maine's small townships have no population of their own, so their crashes count for the Census' bigger "unorganized" area they lie in, by the
    crash points. Two crashes whose county and point disagree count for no town.
114. A Maine hot spot is one of MaineDOT's primary nodes, so a whole traffic circle is one place. No distance of our own.
115. Maine's stories use the 5 newest complete years. The damage limit changed in October 2023, so the build also checks that each claim was true in 2018-2022.
116. Maine has the filters "Moose" and "Any animal". It has none for alcohol, drugs, distraction or seat belts, because the public data has no such fields. No rates
    per mile: no official table could be downloaded.
117. An address that already ends in the shown state's own letters ("Augusta, ME") is sent as typed. Before, only PA, MA and CT were recognized.
118. MaineDOT said yes (told to us by the owner, 22 Dec 2026), so Maine is merged and goes online (ends the waiting in decision 111).
119. Vermont (`vt`) is built, 2010-2026, from the public map layer behind VTrans' query tool (docs/vt/DATA_NOTES.md). It counts crashes, not people, like
    Connecticut. No license was found, only "All rights reserved" at the bottom of VTrans' website, so it stays on its branch until the owner decides.
120. Vermont leaves out rows without a crash type (24,396, nearly all marked "non-reportable") and counts a report that is in the data twice once. No motorcycle filter:
    the data has none from August 2020 to April 2022. "Night" is a filter of its own next to "Dark", because VTrans goes by the clock, not by the light. Years
    before and after 2020 carry a warning (`ruleChange`): VTrans says fewer crashes without injuries are reported since the pandemic.
121. A Vermont hot spot is a point with the intersection crashes within 250 feet, because streets are written in too many ways to match by name and
    intersections have no number. At most 25 places, each with at least 20 crashes in 5 years: Vermont is small, and further down chance decides the order.
122. Vermont has four stories (pipeline/tours_vt.py): snow and ice, moose and deer, ski season weekends, and after dark. Moose crashes are rare, so that story uses
    every complete year, and says so. Essex Junction is counted with Essex, with both populations, because the data rarely names it.
123. Vermont may be merged and published: VTrans said the data can be used, as the owner reported on December 22, 2026 (replaces the wait in 119).
    The reply itself is not on file here. The site names VTrans as the source.
124. Maryland (`md`) is built, 2019-2026, from the State Police's own dashboards, downloaded by hand (docs/md/DATA_NOTES.md). It counts crashes, not
    people, because the numbers of people are in tables about persons, which we don't download. Police report numbers are left out. No page clearly
    allows reuse, so it isn't merged or published until the owner decides.
125. Maryland's police got a new crash report on January 1, 2024. A field is only a filter when its numbers run on smoothly across that date. The type of
    crash changed its list, so the site shows it with a note (`typeNote` in usStates.ts) and never as a trend. Weather, alcohol, seat belts,
    motorcycles and trucks exist on one side of the date only, so they aren't offered.
126. A Maryland hot spot is every crash marked "Intersection or Related" within 250 feet of the corner's middle, from 2024 on. Matching street names
    alone missed up to half of a corner's crashes. "Baltimore" alone in the search now asks: Baltimore City or Baltimore County? The same goes for
    every name that is both a city and a county, like Virginia's Fairfax.
127. Maryland's five stories (pipeline/tours_md.py) use 2021-2025 and only fields that run on smoothly across 2024. An I-95 story was dropped, because
    ramps became their own road type in 2024.
128. The Maryland State Police said yes (told to us by the owner, 22 Dec 2026), so Maryland may be merged and published (ends the waiting in decision 124).
    The answer itself isn't on file here. The site names the State Police as the source and shows their warning.
129. New Hampshire (`nh`) is on the all-states map only, with fatal crashes only, from the federal FARS file New York's dots also use (docs/nh/DATA_NOTES.md). No public file with
    all its crashes was found; the owner asked the state for one. The totals say "not published" for all crashes, never 0. It has no hexagons, because a few pale ones would make it
    look like a safe state. Its dots show from far out instead, very small there, so they don't cover the whole state either. No page, rates, hot spots or stories: too few crashes.
130. New Hampshire shows 2021-2024, the years the all-states map opens on, and "–" in other years. 2024 is marked preliminary: NHTSA finishes a year when the next one comes out.
131. Rhode Island (`ri`) is on the all-states map with its fatal crashes only, 2021-2024, from the national FARS file, like New Hampshire and with the same
    code (`build_nh.run()`). The state has no official public crash data page yet (checked 22 Dec 2026). Its other crashes are shown as "not published", never as 0.
    227 fatal crashes, 224 with a map point. No hexagons, hot spots, stories, rates or page of its own.
132. A public draft layer of Rhode Island's crashes, 2021-2025, isn't used (docs/ri/DATA_NOTES.md). It belongs to a consulting company's account, its own viewer says the
    text "needs review and approval", it has no license, and crashes seem to be missing from it. When RIDOT publishes it, Rhode Island can become a state like Virginia.
133. Oregon (`or`) is built, 2007-2025, but waits on the branch `add-oregon`. ODOT's documents don't clearly say that its crash data may be published again (their words are in
    docs/or/DATA_NOTES.md), so the owner asks ODOT first.
134. Oregon counts people killed and seriously injured. "Serious Injury" as a kind of crash is ours: an injury crash with at least one seriously injured person. Crashes ODOT couldn't place
    (`UNLOCT_FLG`, 19,561) are in the charts but nowhere on the map, because their points are made up.
135. A state can have more than one break between years: `moreRuleChanges` in usStates.ts. Oregon has 2011, 2016, 2018 and 2021. From 2021 on ODOT counts far more people as seriously injured
    and doesn't say why, so the site warns about it and no story uses it.
136. Oregon has no filters for motorcycles, trucks, ages, distraction or seat belts, because those are only in tables about vehicles and people, which are never read. Hit and run only
    counts crashes where someone was hurt. No rates per mile: ODOT's miles by county are for state highways only.
137. Oregon's hot spots use Pennsylvania's rule (two street names, 150 m). 17% of the intersection crashes have only one name and can't be counted; the site says so.
138. Oregon's six stories (pipeline/tours_or.py) use 2020-2024, so none crosses 2011, 2016 or 2018: deer and elk, rain in the Willamette Valley, ice on I-84, the coast highway in summer,
    Portland by the hour, and 2020.
139. The all-states map still opens on the eastern states. A small button jumps to the western states and back (`EAST` and `REGIONS.West` in both.ts), and new western states join it by
    themselves. The share picture shows Oregon in its own box.
140. ODOT said Oregon's data can be used (told to us by the owner, 22 Dec 2026), so Oregon may be merged and published (ends the waiting in decision 133).
    The answer itself isn't on file here. The site names ODOT as the source and shows its disclaimer.
141. Colorado (`co`) is built, 2007-2026, from CDOT's yearly crash listings (docs/co/DATA_NOTES.md). It counts people killed and seriously injured, like Pennsylvania. No page clearly allows
    using the data again, so it stays on the branch `add-colorado`, not merged or published, until CDOT says yes.
142. In years when under 80% of Colorado's crashes have a map point (2009-2011 and 2021, and longer choices that fall under it), whole towns are colored instead of hexagons, on both pages. The missing
    points aren't spread evenly, so hexagons would make some cities look safe. The colors work like New York's (decision 92). Dots stay: they are always real points. The rule is counted from the data
    (`poorlyMapped()` in stats.ts).
143. Colorado's columns and words changed in 2021. A field is only a filter when its yearly numbers run on smoothly across that year. The weather and the type of crash don't, so they carry a note. Stories use 2021 and later,
    except the one that compares 2019 with 2020.
144. Six Colorado police agencies wrote times without AM or PM for part of 2021-2024. Those crashes have no hour, instead of a guess. A crash at 0:00 before 2021 has none either: half of them were in daylight.
145. Colorado's hot spots use 2024 and later, with Maryland's method and code: before that, too many crashes at intersections have no map point. An interchange is named after its highway, not after one of its ramps.
146. Denver and Broomfield, each a city and a county at once, are in the list of counties and count once. Colorado shows no crash numbers, because 2007-2020 have none, and no rates per mile, because no official
    table for all roads was found.
147. CDOT said yes (told to us by the owner, 22 Dec 2026), so Colorado may be merged and published (ends the waiting in decision 141). The answer itself isn't on file here. The site
    names CDOT as the source and shows its note about the data.
148. Utah (`ut`) is built, 2018-2025, from UDOT's public map service (docs/ut/DATA_NOTES.md). UDOT's words neither allow nor forbid reuse, so it stays on its branch
    until UDOT says yes.
149. UDOT's file stopped on August 4, 2025, though it says it is updated every night. Utah therefore says "2025 is not complete" (`stopped` in usStates.ts), never "still
    being updated". December 31 is missing in every year, and the About text says so.
150. Utah has no filters for hit and run, work zone, improper restraint and commercial vehicle: their yearly numbers jump without an explanation. "Alcohol or drugs" is one filter,
    because UDOT has one field for both.
151. A Utah hot spot is made Vermont's way (decision 121), with the 50-place list of the bigger states. Crashes at exactly midnight count as "no recorded hour". A point more than about
    1 mile outside the crash's county isn't on the map, and towns come from the Census Bureau's 2024 borders.
152. The all-states map opens on the newest years that every eastern state has, as before. A western state without some of them, like Utah, shows "–" there.
153. Utah has five stories (pipeline/tours_ut.py), 2020-2024: wild animals, snow in the canyons, I-15, teenage drivers, and roads near the national parks. The first one says "wild animal"
    and not "deer or elk", because the data doesn't name the animal.
154. UDOT said yes (told to us by the owner, 22 Dec 2026), so Utah may be merged and published (ends the waiting in decision 148).
    The answer itself isn't on file here. The site names UDOT as the source.
155. California (`ca`) is built, 2016-2026, from the Highway Patrol's CCRS crash files on data.ca.gov (docs/ca/DATA_NOTES.md). The page says "Other (Public Domain)" and "No restrictions on
    public use", so it may be published. Only the Crashes files were downloaded, never the ones about people, and report numbers are thrown away before anything is saved.
156. California has no hexagons: 53% to 78% of a year's crashes have a map point, and in San Francisco about a third. Its cities, and the rest of each county, are colored instead, like New York
    (decision 92), also on its own page (`towns` in usStates.ts). The colors work like Colorado's (decision 142). It isn't in `borders.CUTS`, because it has no hexagons to cut.
157. California counts people killed and injured. Crashes on private property are left out, because then the totals match the Highway Patrol's own booklet. 0:00 counts as an unknown
    hour. 2025 and 2026 are both unfinished: thousands of crashes don't say yet how many people were hurt.
158. Some California police departments send in almost no crashes without injuries. The site says so next to every total and comparison (`undercount`), and that Los Angeles' numbers halved in 2021 (`ruleChange`).
159. California has no hot spots and no before/after tool. Both need map points, and the biggest cities miss 4 to 7 of every 10. A ranking would leave out Los Angeles' and San Francisco's corners.
160. On the all-states map California joins the western states behind the button (decision 139). A state without data for the chosen years says "no data" there
    (it was "–", decisions 130 and 152).
161. California's five stories (pipeline/tours_ca.py) use 2020-2024: valley fog, Los Angeles freeways by the hour, drunk or drugged driving, hit and run, and April 2020. No motorcycle story: the file
    doesn't say which vehicles were in a crash. No "first rain" story: it would need the exact dates, which aren't kept.
