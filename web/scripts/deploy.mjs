// Stage 8: publishes the finished site (web/dist) to the "gh-pages" branch of this project's GitHub repo,
// which GitHub Pages serves at https://wallywallerson.github.io/pa-crash-map/.
// Run it with `npm run deploy` (from web/), which builds the site first.
//
// The branch only ever holds the newest site: each run replaces it (a "force push"), so old copies of the
// 350 MB of map data don't pile up in the repo. The code itself lives on "main" and is never touched here.
import { execFileSync } from "node:child_process";
import { existsSync, rmSync, writeFileSync } from "node:fs";

const run = (cmd, args, cwd = ".") => execFileSync(cmd, args, { cwd, stdio: ["ignore", "pipe", "inherit"] }).toString().trim();

if (!existsSync("dist/index.html")) throw new Error("No web/dist yet: run `npm run build` first.");
// The deploy REPLACES the live site, and the data isn't in git: a computer without it would publish a site with
// no map data. Stop instead (README, "Run the website", shows how to get the data).
for (const need of ["dist/data/meta.json", "dist/data/hex", "dist/data/crashes", "dist/tiles",
  "dist/data/ma/meta.json", "dist/data/ma/hex", "dist/data/ma/crashes", "dist/tiles/ma"]) { // ?state=ma too
  if (!existsSync(need)) throw new Error(`${need} is missing, so this would publish a site with no data. Stopped; nothing was uploaded.`);
}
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
