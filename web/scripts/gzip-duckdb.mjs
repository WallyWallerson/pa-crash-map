// DuckDB's engine file is 36 MB. We ship a gzip-compressed copy (8 MB, a much faster first filter; it was also
// needed for Cloudflare's 25 MiB-per-file limit before we moved to GitHub Pages, decision 61) that the browser unpacks itself (see src/db.ts). Runs before `dev` and `build`.
import { createReadStream, createWriteStream, existsSync, mkdirSync, statSync } from "node:fs";
import { pipeline } from "node:stream/promises";
import { createGzip } from "node:zlib";

const from = "node_modules/@duckdb/duckdb-wasm/dist/duckdb-eh.wasm";
const to = "public/duckdb/duckdb-eh.wasm.gz";
if (existsSync(to) && statSync(to).mtimeMs > statSync(from).mtimeMs) process.exit(0); // already up to date
mkdirSync("public/duckdb", { recursive: true });
await pipeline(createReadStream(from), createGzip({ level: 9 }), createWriteStream(to));
console.log(`Compressed DuckDB: ${(statSync(to).size / 1e6).toFixed(1)} MB`);
