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
    // the 10-year US Treasury yield: Yahoo's ^TNX (the CBOE index, quoted in percent: 4.1 = 4.1%); the series name the
    // front desk passes ('US10Y') is for providers, Yahoo needs its own symbol
    treasury10y: (_series, from) => yf.chart('^TNX', { period1: from, interval: '1d' }),
    // headlines only (Yahoo search's news list: title, link, publisher, providerPublishTime); no quote matches
    news: (t, n = 20) => yf.search(yahooSymbol(t), { newsCount: n, quotesCount: 0 }),
  };
}
