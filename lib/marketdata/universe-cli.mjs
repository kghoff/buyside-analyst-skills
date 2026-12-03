#!/usr/bin/env node
// The universe snapshot from the command line, for the Python skills: JSON on stdout, warnings on stderr.
//   status                                        the newest snapshot: date, age, stale, counts, rejected days
//   read [--as-of D] [--since D] [--no-prices] [T ...]   rows for those tickers (default: every member), extras included
// No refresh here: fetching needs a Yahoo client, which lives in a skill
// (`node skills/model-momentum/scripts/refresh_universe.mjs`). Exit 0 whenever it answers (stale included); 1 when
// there is no snapshot at all or on a usage error.
import { pathToFileURL } from 'node:url';
import { realpathSync } from 'node:fs';
import { universeSupplier } from './universe.mjs';

const USAGE = 'usage: universe-cli.mjs status | read [--as-of YYYY-MM-DD] [--since YYYY-MM-DD] [--no-prices] [T ...]';
const DAY = /^\d{4}-\d{2}-\d{2}$/;

export async function main(argv, { universe } = {}) {
  const u = universe ?? universeSupplier();
  const [cmd, ...a] = argv;
  if (cmd === 'status' && !a.length) {
    const s = u.status();
    if (s.as_of === null) throw new Error(s.reason);
    return s;
  }
  if (cmd === 'read') {
    const opt = { prices: true };
    const tickers = [];
    for (let i = 0; i < a.length; i++) {
      if (a[i] === '--no-prices') opt.prices = false;
      else if (a[i] === '--as-of' || a[i] === '--since') {
        if (!DAY.test(a[i + 1] ?? '')) throw new Error(USAGE);
        opt[a[i] === '--as-of' ? 'as_of' : 'since'] = a[++i];
      } else if (a[i].startsWith('--')) throw new Error(USAGE);
      else tickers.push(a[i]);
    }
    return u.read({ ...opt, tickers: tickers.length ? tickers : null });
  }
  throw new Error(USAGE);
}

if (process.argv[1] && import.meta.url === pathToFileURL(realpathSync(process.argv[1])).href) {
  main(process.argv.slice(2)).then(
    (v) => process.stdout.write(`${JSON.stringify(v)}\n`),
    (e) => { console.error(e.message); process.exit(1); },
  );
}
