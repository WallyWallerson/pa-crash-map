// Copies the website's data (web/public/data and web/public/tiles, not in git) to the "site-data" branch on GitHub, so another
// computer can run the site without rebuilding it (README, "Run the website"). Run it with `npm run backup` after new data.
// The branch only ever holds the newest copy: each run replaces it, so old copies don't pile up.
import { execFileSync } from "node:child_process";
import { existsSync, rmSync } from "node:fs";

const git = (...args) => execFileSync("git", args, { cwd: "public", stdio: ["ignore", "pipe", "inherit"] }).toString().trim();
if (!existsSync("public/data/meta.json") || !existsSync("public/tiles/ma")) throw new Error("The data is missing in web/public. Stopped; nothing was uploaded.");
const origin = git("remote", "get-url", "origin");
try {
  git("init", "-q", "-b", "site-data"); // a small repo of its own inside web/public, removed at the end
  git("add", "data", "tiles");
  git("commit", "-q", "-m", `Website data ${new Date().toISOString().slice(0, 10)}`);
  git("push", "--force", origin, "site-data");
} finally {
  rmSync("public/.git", { recursive: true, force: true });
}
console.log("Done: the data is in the site-data branch.");
