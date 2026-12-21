// Stage 8: publishes the finished site (web/dist) to the "gh-pages" branch of this project's GitHub repo,
// which GitHub Pages serves at https://wallywallerson.github.io/pa-crash-map/.
// Run it with `npm run deploy` (from web/), which builds the site first.
//
// The branch only ever holds the newest site: each run replaces it (a "force push"), so old copies of the
// 700 MB of map data don't pile up in the repo. The code itself lives on "main" and is never touched here.
import { execFileSync } from "node:child_process";
import { existsSync, readFileSync, readdirSync, rmSync, statSync, writeFileSync } from "node:fs";

const run = (cmd, args, cwd = ".") => execFileSync(cmd, args, { cwd, stdio: ["ignore", "pipe", "inherit"] }).toString().trim();

if (!existsSync("dist/index.html")) throw new Error("No web/dist yet: run `npm run build` first.");
// The deploy REPLACES the live site, and the data isn't in git: a computer without it would publish a site with
// no map data. Stop instead (README, "Run the website", shows how to get the data).
const check = (need) => {
  if (!existsSync(need)) throw new Error(`${need} is missing, so this would publish a site with missing data. Stopped; nothing was uploaded.`);
};
// vite.config.ts leaves Connecticut out until its data owner agrees (decision 91)
if (existsSync("dist/data/ct") || existsSync("dist/tiles/ct")) throw new Error("Connecticut's data is in web/dist, but it isn't allowed online yet. Stopped.");
check("dist/data/ny/towns.geojson"); // New York is only on the all-states map: shaded towns and dots
for (const year of JSON.parse(readFileSync("dist/data/ny/meta.json", "utf8")).years) check(`dist/tiles/ny/${year}.pmtiles`);
for (const us of ["", "ma/"]) { // Pennsylvania, then Massachusetts
  check(`dist/data/${us}meta.json`);
  for (const year of JSON.parse(readFileSync(`dist/data/${us}meta.json`, "utf8")).years) { // every year the site offers
    for (const need of [`tiles/${us}${year}.pmtiles`, `data/${us}crashes/${year}.parquet`,
      ...[5, 6, 7].map((r) => `data/${us}hex/r${r}/${year}.json`)]) check(`dist/${need}`);
  }
}
// GitHub Pages' limits: 1 GB for the whole site, 100 MB for one file (README, "Put the site online").
const files = readdirSync("dist", { recursive: true }).map((f) => ({ f, stat: statSync(`dist/${f}`) })).filter(({ stat }) => stat.isFile());
const size = files.reduce((sum, { stat }) => sum + stat.size, 0);
console.log(`The site is ${(size / 1e6).toFixed(0)} MB (GitHub Pages allows 1,000 MB).`);
if (size > 1e9) throw new Error("The site is too big for GitHub Pages. Stopped; nothing was uploaded.");
const big = files.find(({ stat }) => stat.size > 100e6);
if (big) throw new Error(`${big.f} is over 100 MB, which GitHub refuses. Stopped; nothing was uploaded.`);
const origin = run("git", ["remote", "get-url", "origin"]); // the GitHub repo this folder is linked to

rmSync("dist/.git", { recursive: true, force: true }); // start clean if an earlier run stopped halfway
writeFileSync("dist/.nojekyll", ""); // tells GitHub Pages to serve the files as they are (no Jekyll step)
run("git", ["init", "-q", "-b", "gh-pages"], "dist");
run("git", ["add", "-A"], "dist");
run("git", ["commit", "-q", "-m", `Publish site ${new Date().toISOString().slice(0, 10)}`], "dist");
console.log(`Uploading the site to ${origin} (gh-pages branch)… this can take a few minutes the first time.`);
execFileSync("git", ["push", "--force", origin, "gh-pages"], { cwd: "dist", stdio: "inherit" });
rmSync("dist/.git", { recursive: true, force: true }); // dist is a build folder, not a repo of its own
console.log("Done. GitHub Pages updates the live site within a few minutes.");
