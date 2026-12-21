// For Cloudflare Pages (`npm run build:cloudflare`): cuts every map tile file in web/dist into parts of 128 KB, which
// src/tiles.ts fetches. Why: Cloudflare's free plan has a limit of 25 MB for one file, and can't be counted on to send a piece of one.
import { mkdirSync, readFileSync, readdirSync, rmSync, statSync, writeFileSync } from "node:fs";

const PART_BYTES = 131072; // the same number is in src/tiles.ts
for (const name of readdirSync("dist/tiles", { recursive: true })) {
  const file = `dist/tiles/${name}`;
  if (!file.endsWith(".pmtiles")) continue;
  const bytes = readFileSync(file);
  rmSync(file);
  mkdirSync(file); // the parts go in a folder with the file's name
  for (let n = 0; n * PART_BYTES < bytes.length; n++) writeFileSync(`${file}/${n}`, bytes.subarray(n * PART_BYTES, (n + 1) * PART_BYTES));
}
// Addresses change with every build (fresh() in src/ui.ts), so browsers may keep what they have already loaded.
writeFileSync("dist/_headers", "/tiles/*\n  Cache-Control: public, max-age=31536000, immutable\n/data/*\n  Cache-Control: public, max-age=31536000, immutable\n");

writeFileSync("dist/404.html", "Not found"); // without it, Cloudflare answers a missing file with the home page

const files = readdirSync("dist", { recursive: true }).map((f) => ({ f, stat: statSync(`dist/${f}`) })).filter(({ stat }) => stat.isFile());
const biggest = Math.max(...files.map(({ stat }) => stat.size));
console.log(`Ready for Cloudflare: ${files.length.toLocaleString()} files (limit 20,000), biggest ${(biggest / 1e6).toFixed(1)} MB (limit 25 MB).`);
if (files.length > 20000 || biggest > 25 * 1024 * 1024) throw new Error("That is over Cloudflare Pages' free limits.");
