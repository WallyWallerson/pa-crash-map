# Plan: what comes next

Updated on 2026-12-21, after Connecticut went online and the site moved to Cloudflare Pages (decision 95).

1. **Connecticut:** hot spots (two street names, like Pennsylvania).
2. **Virginia** is online (decisions 104-109). No written yes from VDOT about its license text is on file (`docs/va/DATA_NOTES.md`).
3. **Vermont** is built on the branch `add-vermont` and VTrans said its data can be used (decision 123, `docs/vt/DATA_NOTES.md`). Not published yet.
4. **Maine** is online (decisions 111-118). Maybe later: rates per mile, if the owner downloads the "VMT by County" files by hand.
5. **New Hampshire** shows fatal crashes only (decision 124). Finished on the branch `add-nh`, not merged or published: `main` also holds Vermont, whose publishing waits for the owner's OK. If NHDOT sends its crash file: `docs/nh/DATA_NOTES.md`, "When the state sends its data".
   **Rhode Island** too. When RIDOT publishes its data: `docs/ri/DATA_NOTES.md`, last part.
6. **More states**, with `docs/ADD_A_STATE.md`. Size is no longer a problem: Cloudflare Pages' limits are 20,000 files (about 8,360 with Vermont and Maine) and 25 MB per file.

| State | Public statewide crash data | Map location? |
|---|---|---|
| New Jersey | Crash tables from 2001 | No. A Rutgers report from 2024 says they have no coordinates, and that 2021 was the newest year |
| Rhode Island | Not yet. Only its fatal crashes are on the site (`docs/ri/DATA_NOTES.md`). RIDOT said it would publish data, and a draft viewer exists | Yes in the draft, but crashes seem to be missing |

New Jersey could be shaded by town, like New York. Check its terms and newest year first.
