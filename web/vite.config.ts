import { rmSync } from "node:fs";
import { defineConfig } from "vite";

// Connecticut stays off the published site until its data owner agrees (decision 91; `offline` in src/usStates.ts).
const leaveOut = { name: "leave-out-connecticut", apply: "build" as const,
  closeBundle: () => { for (const f of ["dist/data/ct", "dist/tiles/ct"]) rmSync(f, { recursive: true, force: true }); } };

// base "./" makes every link in the built site relative, so it works at the top of a web address
// (localhost:5173/) and in a sub-folder (wallywallerson.github.io/pa-crash-map/), which is where GitHub Pages puts it.
// __BUILD__: a new tag for every build. Data addresses carry it (fresh() in src/ui.ts), so after a publish no
// browser mixes the new code with an old cached data file.
// Two pages: index.html (one state) and both.html (all states on one map).
export default defineConfig({
  base: "./",
  plugins: [leaveOut],
  define: { __BUILD__: JSON.stringify(Date.now().toString(36)) },
  build: { rolldownOptions: { input: { main: "index.html", both: "both.html" } } },
});
