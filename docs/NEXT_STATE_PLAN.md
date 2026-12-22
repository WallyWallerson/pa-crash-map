# Plan: what comes next

Updated on 2026-12-21, after Connecticut went online and the site moved to Cloudflare Pages (decision 95).

1. **Connecticut:** hot spots (two street names, like Pennsylvania).
2. **Virginia** is online (decisions 104-109). No written yes from VDOT about its license text is on file (`docs/va/DATA_NOTES.md`).
3. **Vermont** is online: VTrans said its data can be used (decision 123, `docs/vt/DATA_NOTES.md`).
4. **Maine** is online (decisions 111-118). Maybe later: rates per mile, if the owner downloads the "VMT by County" files by hand.
5. **Maryland** is online (decisions 124-127): the State Police said yes (decision 128, `docs/md/DATA_NOTES.md`).
   2015-2018 is possible later, if the open data portal's crash table is downloaded by hand.
6. **New Hampshire** shows fatal crashes only (decision 129). If NHDOT sends its crash file: `docs/nh/DATA_NOTES.md`, "When the state sends its data".
   **Rhode Island** too. When RIDOT publishes its data: `docs/ri/DATA_NOTES.md`, last part.
7. **Oregon** is done: ODOT said yes (decision 140, `docs/or/DATA_NOTES.md`).
8. **Colorado** is online (decisions 141-146): CDOT said yes (decision 147, `docs/co/DATA_NOTES.md`). Maybe later: rates per mile, if CDOT has a table
   of the miles driven on all roads in each county.
9. **Utah** is online: UDOT said yes (decisions 148-154, `docs/ut/DATA_NOTES.md`). Its file ends in August 2025, so ask UDOT about newer crashes.
10. **California** is online (decisions 155-161). Later: check if Los Angeles, San Francisco, San Diego and Sacramento send map
   points; with over 80% everywhere it could get hexagons and hot spots.
11. **More states**, with `docs/ADD_A_STATE.md`. Size is no longer a problem: Cloudflare Pages' limits are 20,000 files (13,865 with all fifteen states) and 25 MB per file.

| State | Public statewide crash data | Map location? |
|---|---|---|
| New Jersey | Crash tables from 2001 | No. A Rutgers report from 2024 says they have no coordinates, and that 2021 was the newest year |
| Rhode Island | Not yet. Only its fatal crashes are on the site (`docs/ri/DATA_NOTES.md`). RIDOT said it would publish data, and a draft viewer exists | Yes in the draft, but crashes seem to be missing |

New Jersey could be shaded by town, like New York. Check its terms and newest year first.
