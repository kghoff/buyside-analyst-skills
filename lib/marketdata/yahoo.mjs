// The Yahoo supplier: the calls the fetch scripts made, with the same arguments. Takes the skill's own
// yahoo-finance2 client (a file in lib/ can't see a skill's node_modules). Returns Yahoo's answers unchanged.
import { yahooSymbol } from './util.mjs';

export function yahooSupplier(yf) {
  return {
    dailyPrices: (t) => yf.chart(yahooSymbol(t), { period1: '1970-01-01', interval: '1d', events: 'div|split' }),
    bars: (t, from) => yf.chart(yahooSymbol(t), { period1: from, interval: '1d' }),
    quote: (t, modules) => yf.quoteSummary(yahooSymbol(t), { modules }),
    optionExpiries: (t) => yf.options(yahooSymbol(t)),
    optionChain: (t, expiry) => yf.options(yahooSymbol(t), { date: expiry }),
    splits: (t, from) => yf.chart(yahooSymbol(t), { period1: from, interval: '1mo', events: 'split' }),
  };
}
