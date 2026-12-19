// DuckDB in the browser (decision 25): runs SQL on the per-year crash files for the filters.
// It's only started the first time someone uses a filter, so the map never waits for it.
import * as duckdb from "@duckdb/duckdb-wasm";
import workerUrl from "@duckdb/duckdb-wasm/dist/duckdb-browser-eh.worker.js?url";
import { US } from "./usStates"; // the crash files of the state this page shows
import { fresh } from "./ui";

type Db = { db: duckdb.AsyncDuckDB; conn: duckdb.AsyncDuckDBConnection };
let ready: Promise<Db> | null = null;
const registered = new Set<number>();

/** Downloads the compressed engine file (see scripts/gzip-duckdb.mjs) and unpacks it in the browser. */
async function engineUrl(): Promise<string> {
  const res = await fetch(fresh("duckdb/duckdb-eh.wasm.gz"));
  if (!res.ok) throw new Error(`Couldn't load DuckDB (${res.status})`);
  let bytes = new Uint8Array(await res.arrayBuffer());
  // Some servers unpack .gz files on the way already; gzip files always start with bytes 1f 8b.
  if (bytes[0] === 0x1f && bytes[1] === 0x8b) {
    const unpacked = new Blob([bytes]).stream().pipeThrough(new DecompressionStream("gzip"));
    bytes = new Uint8Array(await new Response(unpacked).arrayBuffer());
  }
  return URL.createObjectURL(new Blob([bytes], { type: "application/wasm" }));
}

function connect(): Promise<Db> {
  ready ??= (async () => {
    const db = new duckdb.AsyncDuckDB(new duckdb.ConsoleLogger(duckdb.LogLevel.WARNING), new Worker(workerUrl));
    await db.instantiate(await engineUrl());
    return { db, conn: await db.connect() };
  })();
  ready.catch(() => { ready = null; });
  return ready;
}

/** Runs SQL on the crash files for these years, which it can call `crashes` (with a `year` column added).
 *  Rows come back as plain objects. */
export async function query(years: number[], sql: string): Promise<Record<string, unknown>[]> {
  const { db, conn } = await connect();
  for (const year of years) {
    if (registered.has(year)) continue;
    // HTTP = DuckDB reads only the parts of the file it needs, not the whole file.
    await db.registerFileURL(`${year}.parquet`, new URL(fresh(`${US.dataDir}/crashes/${year}.parquet`), document.baseURI).href, duckdb.DuckDBDataProtocol.HTTP, false);
    registered.add(year);
  }
  const files = years.map((y) => `'${y}.parquet'`).join(", ");
  // Each file is one year, so the year comes from the file name ("2024.parquet").
  const table = await conn.query(`with crashes as (select * exclude (filename), regexp_extract(filename, '(\\d{4})', 1)::int as year
    from read_parquet([${files}], filename = true)) ${sql}`);
  return table.toArray().map((row) => row.toJSON());
}
