// A stand-in yahoo-finance2 client: every answer comes from the tape, in order; an unexpected call throws.
import { tape } from './tape.mjs';

export default class ReplayYahoo {
  async quoteSummary(...a) { return tape.next('quoteSummary', a); }
  async chart(...a) { return tape.next('chart', a); }
  async options(...a) { return tape.next('options', a); }
}
