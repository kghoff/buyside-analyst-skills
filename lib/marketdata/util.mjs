// The single copies of the helpers every fetch script used to carry: the not-found test, Yahoo's ticker spelling,
// retry with each script's own policy, and the price CSV writer. Pure: no network, no packages.

export const NOT_FOUND = /not found|No data|Invalid/i;

// Share-class tickers: Yahoo wants BRK-B (BRK.B returns an empty object, no error). Foreign suffixes stay dotted.
// The repo's own spelling of a ticker (constituent lists, overrides): upper case, share class after a dot (BRK.B).
// The inverse of yahooSymbol: a user or provider may write BRK-B.
export const dotTicker = (t) => String(t).trim().toUpperCase().replace(/^([A-Z0-9]+)-([A-Z])$/, '$1.$2');

export const yahooSymbol = (t) => (/^[A-Z]+\.[A-Z]$/.test(t) ? t.replace('.', '-') : t);

// Each script's retry behaviour before the move, kept exactly (log wording included):
//   prices     one retry after 15 s; not-found fails at once; the final error is the raw one
//   standard   waits 5 / 15 / 45 s; not-found fails at once; errors prefixed with the label
//   consensus  waits 5 / 15 / 45 s; no not-found shortcut
//   quiet      as standard, without the retry log lines
export const POLICY = {
  prices: { waits: [15000], giveUpOn: NOT_FOUND, log: true, prefix: false },
  standard: { waits: [5000, 15000, 45000], giveUpOn: NOT_FOUND, log: true, prefix: true },
  consensus: { waits: [5000, 15000, 45000], giveUpOn: null, log: true, prefix: true },
  quiet: { waits: [5000, 15000, 45000], giveUpOn: NOT_FOUND, log: false, prefix: true },
};

const realSleep = (ms) => new Promise((r) => setTimeout(r, ms));

export async function retry(fn, label, policy = POLICY.standard, sleep = realSleep) {
  const { waits, giveUpOn, log, prefix } = policy;
  for (let i = 0; ; i++) {
    try {
      return await fn();
    } catch (e) {
      if (i >= waits.length || (giveUpOn && giveUpOn.test(e.message))) throw prefix ? new Error(`${label}: ${e.message}`) : e;
      if (log) console.error(`${label} failed (${e.message}); retrying in ${waits[i] / 1000}s`);
      await sleep(waits[i]);
    }
  }
}

// Yahoo chart quotes -> stooq-format CSV plus Adj Close.
// Close = split-adjusted traded price (P/E, price chart); Adj Close = also dividend-adjusted (total-return series).
const NY = { timeZone: 'America/New_York' };
export const nyDate = (d) => new Date(d).toLocaleDateString('en-CA', NY);

export function toCsv(quotes) {
  const byDate = new Map();   // Yahoo can repeat today's bar intraday: the last one per New York date wins
  for (const q of quotes) {
    if (q.close == null || !Number.isFinite(Number(q.close))) continue;
    const fill = (v) => (v == null ? q.close : v);
    byDate.set(nyDate(q.date), [nyDate(q.date), fill(q.open), fill(q.high), fill(q.low), q.close,
      q.adjclose ?? '', q.volume ?? 0]);
  }
  const rows = [...byDate.values()].sort((a, b) => (a[0] < b[0] ? -1 : 1));
  return ['Date,Open,High,Low,Close,Adj Close,Volume', ...rows.map((r) => r.join(','))].join('\n') + '\n';
}
