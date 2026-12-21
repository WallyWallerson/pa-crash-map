# Connecticut data notes

**Not on the public site yet.** The University of Connecticut (UConn) hasn't said yet whether this site may show the data
(decision 91). It works in `npm run dev`. To put it online after a yes: remove `offline: true` in `web/src/usStates.ts`, the
`leaveOut` plugin in `web/vite.config.ts` and the Connecticut check in `web/scripts/deploy.mjs`, and add `"ct/"` to the states checked there.

- **Source:** `https://gis.cti.uconn.edu/arcgis/rest/services/Crash_Dashboards/ConnecticutCrash/FeatureServer`, layer 0
  ("Crash"), by CTDOT, UConn and the Connecticut Transportation Safety Research Center. No account.
- **Downloaded:** 21 Dec 2026, 2015-2025, 1,165,446 crashes. Every year matches the server's own count, and no crash number repeats.
  2026 is left out: its reports arrive months late (8,179 crashes in July, 778 in December).
- **Not downloaded:** the "Person" layer (age and gender of each person) and the police columns.
- **No number of people killed or hurt**, only the worst injury in the crash. So the site says "fatal crashes" and "injury
  crashes". `fatal_count` and `nonfatal_injury_count` are 1 or 0 per crash. 2,367 crashes have no worst injury ("Not recorded").
- **Pedestrian, bicycle, deer, rollover** come from the *first* harmful event only, so they can miss some crashes.
- **Counties:** the data has none. They come from the Census' 2020 borders (8 counties). Newer Census files use "planning regions".
- **Mashantucket** (100 crashes) is a reservation, not a Census town. It is counted in Ledyard, where 99 of its 100 crashes are.
- **Words:** `pipeline/ct_values.csv` lists every word we accept. The build stops on a new one.
- **2025 is marked preliminary** to be careful: UConn doesn't say when a year is finished.
