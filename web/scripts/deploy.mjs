// Publishes the finished site to Cloudflare Pages: https://keystone-crash-map.pages.dev/ (decision 95).
// Run it with `npm run deploy` (from web/), which builds the site first (tiles cut into parts: split.mjs).
// You need to be signed in once on this computer: npx wrangler@4.172.1 login
import { execSync } from "node:child_process";
import { existsSync, readFileSync } from "node:fs";

if (!existsSync("dist/_headers")) throw new Error("No Cloudflare build in web/dist: run `npm run build:cloudflare` first.");
// The deploy REPLACES the live site, and the data isn't in git: a computer without it would publish a site with
// no map data. Stop instead (README, "Run the website", shows how to get the data).
const check = (need) => {
  if (!existsSync(need)) throw new Error(`${need} is missing, so this would publish a site with missing data. Stopped; nothing was uploaded.`);
};
for (const need of ["towns.geojson", "by_year.json", "labels.json"]) check(`dist/data/ny/${need}`); // New York: only on the all-states map
for (const us of ["nh", "ri"]) for (const need of ["by_year.json", "labels.json"]) check(`dist/data/${us}/${need}`); // these two as well, fatal crashes only
check("dist/data/borders.geojson");
check("dist/data/ca/by_town.json"); // California has no hexagons: its towns are colored
for (const dir of ["hexcuts", "de/hexcuts", "ct/hexcuts", "ma/hexcuts", "va/hexcuts", "vt/hexcuts", "me/hexcuts", "md/hexcuts", "or/hexcuts", "hexcuts_all"]) for (const res of [5, 6, 7]) check(`dist/data/${dir}/r${res}.json`);
// The other files of a state with its own page, and the states that don't have one (usStates.ts: `hotspots`, `miles`)
const FILES = { "by_year.json": [], "by_county.json": [], "by_hour_day.json": [], "by_month.json": [], "by_conditions.json": [], "places.json": [],
  "towns.geojson": [], "tours.json": [], "hotspots.json": ["de/", "ct/", "ca/"], "miles.json": ["ct/", "ma/", "me/", "or/"] };
for (const us of ["", "de/", "ny/", "ct/", "ma/", "va/", "vt/", "me/", "md/", "nh/", "ri/", "or/", "ca/"]) {
  check(`dist/data/${us}meta.json`);
  if (!["ny/", "nh/", "ri/"].includes(us)) {
    check(`dist/data/${us}${us ? "labels" : "codes"}.json`);
    for (const [file, without] of Object.entries(FILES)) if (!without.includes(us)) check(`dist/data/${us}${file}`);
  }
  for (const year of JSON.parse(readFileSync(`dist/data/${us}meta.json`, "utf8")).years) { // every year the site offers
    check(`dist/tiles/${us}${year}.pmtiles/0`);
    if (["ny/", "nh/", "ri/"].includes(us)) continue; // no page of their own
    for (const need of [`crashes/${year}.parquet`, ...(us === "ca/" ? [] : [5, 6, 7].map((r) => `hex/r${r}/${year}.json`))]) check(`dist/data/${us}${need}`);
  }
}
// A fixed version, because newer ones need a newer Node than this computer has. `main` = the live site, not a test copy.
// "--commit-dirty": the site is built from this folder, which may hold changes that aren't in git yet.
const project = "keystone-crash-map", branch = process.argv[2] ?? "main";
execSync(`npx --yes wrangler@4.172.1 pages deploy dist --project-name ${project} --branch ${branch} --commit-dirty=true`, { stdio: "inherit" });
