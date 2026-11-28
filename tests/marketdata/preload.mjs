// Loaded with --import before a fetch script.
// MD_MODE=record: real Yahoo / Nasdaq; every answer saved to MD_TAPE when the process exits.
// MD_MODE=replay: answers come from MD_TAPE; waits are instant.
// In both modes the clock ("now") is frozen at the recording's start, so a script that stamps the time after its
// fetches (model-consensus's fetched_at) writes the same value live and in the replay.
import { register } from 'node:module';
import { log, inYahoo, enc, save, loadTape, tape } from './tape.mjs';

register('./hooks.mjs', import.meta.url);
const mode = process.env.MD_MODE;
const file = process.env.MD_TAPE;

function freezeClock(startedAt) {
  const RealDate = Date;
  globalThis.Date = class extends RealDate {
    constructor(...a) { if (a.length) super(...a); else super(startedAt); }
    static now() { return startedAt; }
  };
}

if (mode === 'record') {
  const startedAt = Date.now();
  freezeClock(startedAt);
  const realFetch = globalThis.fetch;
  globalThis.fetch = async (url, opts) => {
    if (inYahoo.depth > 0) return realFetch(url, opts);
    try {
      const res = await realFetch(url, opts);
      const body = await res.text();
      log.push(enc({ method: 'fetch', args: [String(url)], result: { status: res.status, body } }));
      return new Response(body, { status: res.status });
    } catch (e) {
      log.push(enc({ method: 'fetch', args: [String(url)], error: e.message }));
      throw e;
    }
  };
  process.on('exit', () => save(file, startedAt));
} else if (mode === 'replay') {
  const { startedAt } = loadTape(file);
  freezeClock(startedAt);
  const realSetTimeout = globalThis.setTimeout;
  globalThis.setTimeout = (fn, _ms, ...a) => realSetTimeout(fn, 0, ...a);
  globalThis.fetch = async (url) => {
    const r = tape.next('fetch', [String(url)]);
    return new Response(r.body, { status: r.status });
  };
} else {
  throw new Error('MD_MODE must be record or replay');
}
