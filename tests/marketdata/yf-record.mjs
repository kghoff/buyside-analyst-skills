// The real yahoo-finance2 client, with every quoteSummary / chart / options answer (or error) logged to the tape.
import { log, inYahoo, enc } from './tape.mjs';

const Real = (await import(new URL(import.meta.url).searchParams.get('real'))).default;

class RecordingYahoo extends Real {}
for (const m of ['quoteSummary', 'chart', 'options']) {
  RecordingYahoo.prototype[m] = async function (...args) {
    inYahoo.depth++;
    try {
      const result = await Real.prototype[m].apply(this, args);
      log.push(enc({ method: m, args, result }));
      return result;
    } catch (e) {
      log.push(enc({ method: m, args, error: e.message }));
      throw e;
    } finally {
      inYahoo.depth--;
    }
  };
}
export default RecordingYahoo;
