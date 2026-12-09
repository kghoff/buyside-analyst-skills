import { describe, it, expect } from 'vitest';
import { fileURLToPath } from 'node:url';
import { readFileSync } from 'node:fs';
import { spawnSync } from 'node:child_process';

const GATHER = fileURLToPath(new URL('../scripts/gather.mjs', import.meta.url));
const run = (...args) => spawnSync('node', [GATHER, ...args], { encoding: 'utf8' });

describe('gather.mjs --base', () => {
  it('is named in the usage line', () => {
    const r = run();
    expect(r.status).toBe(1);
    expect(r.stderr).toMatch(/--base/);
  });
  // --only is another skill asking for a few documents; --base is the whole lean set. Both at once has no meaning.
  it('refuses to be combined with --only', () => {
    const r = run('DXCM', '--base', '--only', '10-K');
    expect(r.status).toBe(1);
    expect(r.stderr).toMatch(/--base cannot be combined/);
  });
  // The giveaway ships without render.mjs (Chrome) and transcripts.mjs (Alpha Vantage). A top-level import of
  // either would stop gather.mjs loading there at all.
  it('loads Chrome and transcript code only when a full run needs it', () => {
    // any static import, on one line or many (the `from` of a multi-line import starts with `}`); import('./x') is allowed
    const STATIC = /\bfrom\s*['"]\.\/(render|transcripts)\.mjs['"]/;
    expect("import {\n  renderHtmlToPdf,\n} from './render.mjs';").toMatch(STATIC);
    expect("import { loadAvKeys } from './transcripts.mjs';").toMatch(STATIC);
    expect("const render = await import('./render.mjs');").not.toMatch(STATIC);
    expect(readFileSync(GATHER, 'utf8')).not.toMatch(STATIC);
  });
});
