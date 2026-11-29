// Makes the GICS test fixtures from pinned Wikipedia revisions (run once; the outputs are committed):
//   node tests/fixtures/gics/trim.mjs <folder holding sp500.wiki sp400.wiki sp600.wiki gics.wiki>
// Each list keeps its constituents table's header and only the rows for KEEP, so the tests run on real page markup.
// The GICS page is kept whole (about 20 KB). Revisions are recorded in revisions.json.
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const KEEP = {
  sp500: ['MMM', 'AOS', 'ABT', 'DXCM', 'BRK.B', 'GOOGL', 'GOOG', 'MDT'],
  sp400: ['AA', 'AAL', 'AAON'],
  sp600: ['AAMI', 'AAP', 'AAT'],
};
const src = process.argv[2];
const out = path.dirname(fileURLToPath(import.meta.url));
for (const [name, tickers] of Object.entries(KEEP)) {
  const text = fs.readFileSync(path.join(src, `${name}.wiki`), 'utf8');
  const start = text.indexOf('{|', text.indexOf('id="constituents"') - 120);
  const end = text.indexOf('\n|}', start);
  const blocks = text.slice(start, end).split('\n|-');
  const head = blocks.slice(0, 2);   // the table line and the header row
  const rows = blocks.slice(2).filter((b) => tickers.some((t) => b.includes(`Symbol|${t}}}`)));
  if (rows.length !== tickers.length) throw new Error(`${name}: found ${rows.length} of ${tickers.length} rows`);
  fs.writeFileSync(path.join(out, `${name}.wiki`), `${[...head, ...rows].join('\n|-')}\n|}\n`);
}
fs.copyFileSync(path.join(src, 'gics.wiki'), path.join(out, 'gics.wiki'));
console.log('fixtures written to', out);
