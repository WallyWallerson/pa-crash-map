// Copies the website's data (web/public/data and web/public/tiles, not in git) to the "site-data" branch on GitHub, so another
// computer can run the site without rebuilding it (README, "Run the website"). Run it with `npm run backup` after new data.
// The branch only ever holds the newest copy: each run replaces it, so old copies don't pile up.
import { execFileSync } from "node:child_process";
import { existsSync, rmSync } from "node:fs";
import { resolve } from "node:path";

const REPO = resolve("node_modules/.cache/site-data.git"); // not inside public/, or a build at the same time would copy it into the website
const run = (args) => execFileSync("git", args, { cwd: "public", stdio: ["ignore", "pipe", "inherit"] }).toString().trim();
const git = (...args) => run([`--git-dir=${REPO}`, "--work-tree=.", ...args]);
if (!existsSync("public/data/meta.json") || !existsSync("public/tiles/ma")) throw new Error("The data is missing in web/public. Stopped; nothing was uploaded.");
const origin = run(["remote", "get-url", "origin"]);
rmSync(REPO, { recursive: true, force: true }); // start clean if an earlier run stopped halfway
try {
  run(["init", "-q", "--bare", "-b", "site-data", REPO]); // a small repo of its own, removed at the end
  git("add", "data", "tiles", ":!data/va", ":!tiles/va"); // not Virginia: the branch is public too, and VDOT's license is undecided (decision 109)
  git("commit", "-q", "-m", `Website data ${new Date().toISOString().slice(0, 10)}`);
  git("push", "--force", origin, "site-data");
} finally {
  rmSync(REPO, { recursive: true, force: true });
}
console.log("Done: the data is in the site-data branch.");
