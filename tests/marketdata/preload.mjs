// Loaded with --import before a fetch script.
// MD_MODE=record: real Yahoo / Nasdaq; every answer saved to MD_TAPE when the process exits.
// MD_MODE=replay: answers come from MD_TAPE; waits are instant; answers the script never asked for are reported on
// stderr when it exits ("replay: N unused calls"), so a script that skips a call fails the comparison.
// In both modes the clock ("now") is frozen at the recording's start, so a script that stamps the time after its
// fetches (model-consensus's fetched_at) writes the same value live and in the replay.
// Limits: only the global setTimeout is sped up (not timers/promises, setInterval or setImmediate), and Date() called
// without `new` (which returns a string) is not frozen: no fetch script uses either.
// A non-Yahoo fetch is matched on its URL, method and headers (model-consensus sends Nasdaq a browser User-Agent and
// Accept header; dropping them would change what Nasdaq answers).
import fs from 'node:fs';
import * as nodeModule from 'node:module';
import { resolve } from './hooks.mjs';
import { log, inYahoo, enc, save, loadTape, tape, errorEntry } from './tape.mjs';

// registerHooks where Node has it: Node 26 deprecates register(), and its warning would land in every case's stderr
if (nodeModule.registerHooks) nodeModule.registerHooks({ resolve });
else nodeModule.register('./hooks.mjs', import.meta.url);
const mode = process.env.MD_MODE;
const file = process.env.MD_TAPE;

function freezeClock(startedAt) {
  const RealDate = Date;
  globalThis.Date = class extends RealDate {
    constructor(...a) { if (a.length) super(...a); else super(startedAt); }
    static now() { return startedAt; }
  };
}

const plainHeaders = (h) => (h == null ? null
  : h instanceof Headers || Array.isArray(h) ? Object.fromEntries(h instanceof Headers ? h.entries() : h) : { ...h });
const fetchArgs = (url, opts) => [String(url), { method: opts?.method ?? null, headers: plainHeaders(opts?.headers) }];

if (mode === 'record') {
  const startedAt = Date.now();
  freezeClock(startedAt);
  const realFetch = globalThis.fetch;
  globalThis.fetch = async (url, opts) => {
    if (inYahoo.depth > 0) return realFetch(url, opts);
    const args = fetchArgs(url, opts);
    try {
      const res = await realFetch(url, opts);
      const body = await res.text();
      log.push(enc({ method: 'fetch', args, result: { status: res.status, body } }));
      return new Response(body, { status: res.status });
    } catch (e) {
      log.push(enc({ method: 'fetch', args, ...errorEntry(e) }));
      throw e;
    }
  };
  process.on('exit', () => save(file, startedAt));
} else if (mode === 'replay') {
  const { startedAt } = loadTape(file);
  freezeClock(startedAt);
  const realSetTimeout = globalThis.setTimeout;
  globalThis.setTimeout = (fn, _ms, ...a) => realSetTimeout(fn, 0, ...a);
  globalThis.fetch = async (url, opts) => {
    const r = tape.next('fetch', fetchArgs(url, opts));
    return new Response(r.body, { status: r.status });
  };
  process.on('exit', () => {
    const n = tape.unused();
    if (n) fs.writeSync(2, `replay: ${n} unused calls\n`);   // sync: an async write can be lost at exit
  });
} else {
  throw new Error('MD_MODE must be record or replay');
}
