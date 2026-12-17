import { defineConfig } from "vite";

// base "./" makes every link in the built site relative, so it works at the top of a web address
// (localhost:5173/) and in a sub-folder (wallywallerson.github.io/pa-crash-map/), which is where GitHub Pages puts it.
export default defineConfig({ base: "./" });
