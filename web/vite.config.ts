import { defineConfig } from "vite";

// base "./" makes every link in the built site relative, so it works at the top of a web address
// (localhost:5173/) and in a sub-folder (wallywallerson.github.io/pa-crash-map/), which is where GitHub Pages puts it.
// __BUILD__: a new tag for every build. Data addresses carry it (fresh() in src/ui.ts), so after a publish no
// browser mixes the new code with an old cached data file.
// Two pages: index.html (one state) and both.html (both states on one map).
export default defineConfig({
  base: "./",
  define: { __BUILD__: JSON.stringify(Date.now().toString(36)) },
  build: { rolldownOptions: { input: { main: "index.html", both: "both.html" } } },
});
