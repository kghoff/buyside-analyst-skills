#!/usr/bin/env node
// The GICS layer from the command line, for the Python skills: JSON on stdout, warnings on stderr.
//   lookup T [T ...]                       classification of each ticker (official / user / not_classified)
//   members <level> <code> [--include-user] the official members of a sector, industry group, industry or sub-industry
//   hierarchy                              the 163 sub-industries with all four levels
//   refresh [--force]                      fetch a new dated snapshot (normally automatic after 35 days)
//   override T "<name or code>" --source "<why>"   |   override T --remove
// Exit 0 whenever it answers (not_classified and stale answers included); 1 when there is no usable GICS data or
// on a usage error.
import { pathToFileURL } from 'node:url';
import { realpathSync } from 'node:fs';
import { marketData } from './index.mjs';
import { gicsSupplier } from './gics.mjs';

const USAGE = 'usage: gics-cli.mjs lookup T [T ...] | members <sector|industry_group|industry|sub_industry> <code> '
  + '[--include-user] | hierarchy | refresh [--force] | override T "<name or code>" --source "<why>" | override T --remove';

const isFlag = (x) => String(x).startsWith('--');
const takeFlag = (a, f) => {
  const i = a.indexOf(f);
  if (i < 0) return null;
  const v = a[i + 1];
  a.splice(i, 2);
  return v ?? '';
};

// The desk's answer plus where it came from; `fallback` only when a provider did not answer.
const withSource = (r) => ({ ...r.data, source: r.source, ...(r.fallback ? { fallback: r.fallback } : {}) });

export async function main(argv, { gics, desk } = {}) {
  const [cmd, ...a] = argv;
  const g = gics ?? gicsSupplier();
  const d = desk ?? marketData({ gics: g });
  if (cmd === 'lookup' && a.length && !a.some(isFlag)) {
    const out = {};
    for (const t of a) {
      const r = await d.classification(t);
      out[String(t).toUpperCase()] = withSource(r);
    }
    return out;
  }
  if (cmd === 'members' && a.filter((x) => !isFlag(x)).length === 2 && a.every((x) => !isFlag(x) || x === '--include-user')) {
    const pos = a.filter((x) => !isFlag(x));
    const r = await d.members(pos[0], pos[1], { include_user: a.includes('--include-user') });
    return withSource(r);
  }
  if (cmd === 'hierarchy' && !a.length) {
    return withSource(await d.hierarchy());
  }
  if (cmd === 'refresh' && a.every((x) => x === '--force')) {
    const r = await g.refresh({ force: a.includes('--force') });
    if (r.as_of === null) throw new Error(`refresh rejected and there is no earlier snapshot: ${r.rejected.join('; ')}`);
    return r;
  }
  if (cmd === 'override') {
    if (a.length === 2 && a[0] !== '--remove' && a[1] === '--remove') return g.removeOverride(a[0]);
    const hasSource = a.includes('--source');
    const source = hasSource ? takeFlag(a, '--source') : null;
    if (hasSource && (!source || isFlag(source))) throw new Error(USAGE);
    if (a.length === 2 && !a.some(isFlag)) return g.setOverride(a[0], a[1], source);
  }
  throw new Error(USAGE);
}

if (process.argv[1] && import.meta.url === pathToFileURL(realpathSync(process.argv[1])).href) {
  main(process.argv.slice(2)).then(
    (v) => process.stdout.write(`${JSON.stringify(v, null, 1)}\n`),
    (e) => { console.error(e.message); process.exit(1); },
  );
}
