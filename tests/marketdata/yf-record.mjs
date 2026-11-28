// The real yahoo-finance2 client, with every quoteSummary / chart / options answer (or error) logged to the tape.
// The arguments are copied before the call: yahoo-finance2 rewrites them in place (period1 '1970-01-01' becomes a
// Date), and the replay must match what the script passed. The library's one-time survey notice is switched off: it
// is the library's own output, which the replay client can't produce, so leaving it on would make every live run
// differ from its replay.
import { log, inYahoo, enc, dec } from './tape.mjs';

const Real = (await import(new URL(import.meta.url).searchParams.get('real'))).default;

class RecordingYahoo extends Real {
  constructor(opts) { super({ ...opts, suppressNotices: [...(opts?.suppressNotices || []), 'yahooSurvey'] }); }
}
for (const m of ['quoteSummary', 'chart', 'options']) {
  RecordingYahoo.prototype[m] = async function (...args) {
    const passed = dec(enc(args));
    inYahoo.depth++;
    try {
      const result = await Real.prototype[m].apply(this, args);
      log.push(enc({ method: m, args: passed, result }));
      return result;
    } catch (e) {
      log.push(enc({ method: m, args: passed, error: e.message }));
      throw e;
    } finally {
      inYahoo.depth--;
    }
  };
}
export default RecordingYahoo;
