# Plan: what comes next

Updated on 2026-12-21, after New York (online) and Connecticut (built, offline) were added.

## 1. Connecticut goes online

Waiting for the University of Connecticut's answer. If it's yes, the steps are at the top of `docs/ct/DATA_NOTES.md`. It adds about
105 MB. After that: hot spots (two street names, like Pennsylvania) and stories.

## 2. Moving to Cloudflare Pages (only when needed)

GitHub Pages allows 1,000 MB. The site is about 745 MB with New York, and about 850 MB with Connecticut too. Another big state wouldn't fit.
Cloudflare Pages has no limit for the whole site, but 20,000 files and 25 MB per file. The code is ready (decision 94):

1. The owner makes a free Cloudflare account and signs in once: `npx wrangler login`. No card is needed for Pages.
2. From `web/`: `npm run build:cloudflare`, then `npx wrangler pages deploy dist`.
3. Test the new address, dots and filters included, while GitHub's keeps working.
4. Change the web addresses in the top part of `both.html` and `index.html`.
5. Leave a page on GitHub that forwards to the new address, so old links keep working.

## 3. More states

| State | Public statewide crash data | Map location? |
|---|---|---|
| New Jersey | Crash tables from 2001 | No. A Rutgers report from 2024 says they have no coordinates, and that 2021 was the newest year |
| Rhode Island | Not checked | - |

New Jersey could be shaded by town, like New York. Check its terms and newest year first.
