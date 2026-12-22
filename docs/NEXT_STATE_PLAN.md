# Plan: what comes next

Updated on 2026-12-21, after Connecticut went online and the site moved to Cloudflare Pages (decision 95).

1. **Connecticut:** hot spots (two street names, like Pennsylvania).
2. **Virginia** is online (decisions 104-109). No written yes from VDOT about its license text is on file (`docs/va/DATA_NOTES.md`).
3. **Maine** is finished on the branch `add-maine`, not merged and not online. It waits for MaineDOT's written yes (decision 111, `docs/me/DATA_NOTES.md`).
   After a yes: merge main into the branch, run `python -m pipeline.summaries_me` and `python -m pipeline.borders` again, run all tests, then merge, back up and publish.
   Maybe later: rates per mile, if the owner downloads the "VMT by County" files by hand.
4. **More states**, with `docs/ADD_A_STATE.md`. Size is no longer a problem: Cloudflare Pages' limits are 20,000 files (about 8,100 with Maine) and 25 MB per file.

| State | Public statewide crash data | Map location? |
|---|---|---|
| New Jersey | Crash tables from 2001 | No. A Rutgers report from 2024 says they have no coordinates, and that 2021 was the newest year |
| Rhode Island | Not checked | - |

New Jersey could be shaded by town, like New York. Check its terms and newest year first.
