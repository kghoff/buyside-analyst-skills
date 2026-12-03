#!/usr/bin/env node
// Take the monthly universe snapshot (lib/marketdata/universe.mjs) with this skill's own Yahoo client, or fetch extras
// (tickers outside the S&P 1500 universe that a thin group still needs). JSON on stdout, progress on stderr.
// usage: node refresh_universe.mjs [--force] [--scheduled] [--index "S&P 1500"]
//        node refresh_universe.mjs --extras T [T ...]
// --scheduled (the monthly launchd job): do nothing when the newest snapshot is under 25 days old and of the same universe.
// Exit 0 when a snapshot is usable afterwards (refreshed, or still young, or rejected with an older one kept), 1 when
// there is none, the benchmark could not be fetched, or on a usage error.
import { pathToFileURL } from 'node:url';
import { realpathSync } from 'node:fs';
import YF from 'yahoo-finance2';
import { marketData } from '../../../lib/marketdata/index.mjs';
import { universeSupplier } from '../../../lib/marketdata/universe.mjs';

// The library prints every schema failure (and an "out of date" notice) to stdout, which buried this script's JSON
// answer under ~1,500 tickers' worth of warnings on the first S&P 1500 run. A failure still throws and becomes the
// ticker's problem line in the snapshot, so nothing is lost by not logging it.
export const YF_OPTIONS = { suppressNotices: ['yahooSurvey'], validation: { logErrors: false } };

const USAGE = 'usage: refresh_universe.mjs [--force] [--scheduled] [--index "S&P 1500"] | --extras T [T ...]';

export async function main(argv, { desk, universe } = {}) {
  const d = desk ?? marketData({ yahoo: typeof YF === 'function' ? new YF(YF_OPTIONS) : YF });
  const u = universe ?? universeSupplier();
  if (argv[0] === '--extras') {
    const tickers = argv.slice(1);
    if (!tickers.length || tickers.some((t) => t.startsWith('--'))) throw new Error(USAGE);
    return u.fetchExtras(d, tickers);
  }
  const opt = { force: false, scheduled: false, index: 'S&P 1500' };
  for (let i = 0; i < argv.length; i++) {
    if (argv[i] === '--force') opt.force = true;
    else if (argv[i] === '--scheduled') opt.scheduled = true;
    else if (argv[i] === '--index' && argv[i + 1]) opt.index = argv[++i];
    else throw new Error(USAGE);
  }
  const r = await u.refresh(d, opt);
  if (r.as_of === null) throw new Error(`no usable universe snapshot: ${(r.rejected ?? []).join('; ')}`);
  return r;
}

if (process.argv[1] && import.meta.url === pathToFileURL(realpathSync(process.argv[1])).href) {
  main(process.argv.slice(2)).then(
    (v) => process.stdout.write(`${JSON.stringify(v, null, 1)}\n`),
    (e) => { console.error(e.message); process.exit(1); },
  );
}
