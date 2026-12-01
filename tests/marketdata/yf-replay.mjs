// A stand-in yahoo-finance2 client: every answer comes from the tape, in order; an unexpected call throws. The options
// the script builds the client with must match the recording's too.
import { tape } from './tape.mjs';

export default class ReplayYahoo {
  constructor(opts) { tape.next('new', [opts ?? null]); }
  async quoteSummary(...a) { return tape.next('quoteSummary', a); }
  async chart(...a) { return tape.next('chart', a); }
  async options(...a) { return tape.next('options', a); }
  async search(...a) { return tape.next('search', a); }
}
