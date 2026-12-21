# New York data notes

New York State doesn't publish where each crash happened, so New York is only on the all-states map, built from three
public sources (decision 92). Downloaded 21 Dec 2026, years 2021-2024 (the only years in the DMV file).

| Source | What it has | Used for |
|---|---|---|
| NYS DMV, [data.ny.gov e8ky-4vqe](https://data.ny.gov/d/e8ky-4vqe) | Every crash, with its town but no map point: 1,525,123 crashes, 4,208 fatal | Totals and shaded towns |
| NYPD, [NYC Open Data h9gi-nx95](https://data.cityofnewyork.us/d/h9gi-nx95) | New York City crashes, about 92% with a map point | Dots in the city |
| U.S. NHTSA, [FARS](https://www.nhtsa.gov/research-data/fatality-analysis-reporting-system-fars) | Fatal crashes, 97% with a map point | Dots for fatal crashes outside the city |

- **The sources count differently**, so the dots don't add up to the totals. The page says so.
- **Town names:** 99.5% of the crashes match a Census town. The DMV lists some villages by name. A village counts in the town
  that holds most of it (about 14,000 crashes are in villages that lie in two towns). A city and a town with the same name
  (Newburgh, Ithaca) are drawn as one, because the DMV's names don't say which one it means. Ten misspelled names are fixed by hand
  in `pipeline/build_ny.py`. The other 0.5% are in the totals but not on the map.
- **Town colors:** the crashes one hexagon would hold if the town's crashes were spread evenly over its land. So a color means the same
  number of crashes per area as in the other states. Clicking a town shows its real numbers.
- **Not downloaded:** FARS' tables about people, and the NYPD's contributing factors and house numbers.
