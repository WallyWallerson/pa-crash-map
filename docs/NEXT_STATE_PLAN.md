# Plan: what comes next

Updated on 2026-12-21, after Connecticut went online and the site moved to Cloudflare Pages (decision 95).

1. **Connecticut:** hot spots (two street names, like Pennsylvania).
2. **Virginia** is online (decisions 104-109). No written yes from VDOT about its license text is on file (`docs/va/DATA_NOTES.md`).
3. **Vermont** is built on the branch `add-vermont` and VTrans said its data can be used (decision 123, `docs/vt/DATA_NOTES.md`). Not published yet.
4. **Maine** is online (decisions 111-118). Maybe later: rates per mile, if the owner downloads the "VMT by County" files by hand.
5. **Maryland** is built on the branch `add-maryland` (decisions 124-127). Before merging: the owner decides about permission (`docs/md/DATA_NOTES.md`).
   2015-2018 is possible later, if the open data portal's crash table is downloaded by hand.
6. **More states**, with `docs/ADD_A_STATE.md`. Size is no longer a problem: Cloudflare Pages' limits are 20,000 files (about 8,860 with Vermont, Maine and Maryland) and 25 MB per file.

| State | Public statewide crash data | Map location? |
|---|---|---|
| New Jersey | Crash tables from 2001 | No. A Rutgers report from 2024 says they have no coordinates, and that 2021 was the newest year |
| Rhode Island | Not checked | - |

New Jersey could be shaded by town, like New York. Check its terms and newest year first.
