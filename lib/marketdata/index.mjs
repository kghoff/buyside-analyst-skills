// The front desk: every market-data question a skill asks. A provider (market_data_provider setting) answers first;
// if it can't, the free source answers and the result says so. Each answer is { data, source, fallback }.
// Shapes are Yahoo's (a provider adapter answers in the same shapes). Free sources: Yahoo (the skill's own
// yahoo-finance2 client, passed in), Nasdaq, and Wikipedia for GICS (gics.mjs; shapes in lib/marketdata/NOTES.md). The user's GICS
// overrides are laid over every classification / members answer, whoever gave it.
import { yahooSupplier } from './yahoo.mjs';
import { nasdaqSupplier } from './nasdaq.mjs';
import { loadProvider } from './provider.mjs';
import { gicsSupplier } from './gics.mjs';
import { loadSettings } from '../settings.mjs';

const FREE = { dailyPrices: 'yahoo', bars: 'yahoo', quote: 'yahoo', optionExpiries: 'yahoo', optionChain: 'yahoo',
  splits: 'yahoo', treasury10y: 'yahoo', news: 'yahoo', nasdaqAnalyst: 'nasdaq',
  classification: 'wikipedia', members: 'wikipedia', hierarchy: 'wikipedia' };
const FREE_SOURCES = new Set(Object.values(FREE));

export function marketData({ yahoo, fetchImpl, provider, providers, gics, log = (m) => console.error(m) } = {}) {
  const free = { yahoo: yahoo ? yahooSupplier(yahoo) : null, nasdaq: nasdaqSupplier(fetchImpl),
    wikipedia: gics ?? gicsSupplier({ fetchImpl, log }) };
  // members(level, code, {include_user}): the front desk passes (t = level, ...args = [code, opts]).
  const POST = {
    classification: (data, args, t) => free.wikipedia.overlayClassification(data, t),
    members: (data, args) => (args[1]?.include_user ? free.wikipedia.overlayMembers(data) : data),
  };
  const p = provider !== undefined ? provider : loadProvider(loadSettings().market_data_provider, providers);
  const desk = { provider: p ? p.name : 'free' };
  for (const [fn, src] of Object.entries(FREE)) {
    const ask = async (t, ...args) => {
      let fallback = null;
      if (p) {
        let ans;
        try {
          ans = p[fn] ? await p[fn](t, ...args) : { cannot: 'unsupported', detail: `no ${fn}` };
        } catch (e) {
          ans = { cannot: 'unavailable', detail: e.message };
        }
        if (ans && !ans.cannot && fn === 'quote') {
          const missing = args[0].filter((m) => ans.data?.[m] == null);
          if (missing.length) ans = { cannot: 'unavailable', detail: `missing modules: ${missing.join(', ')}` };
        }
        if (ans && !ans.cannot) return { data: ans.data, source: p.name, fallback: null };
        fallback = { provider: p.name, reason: ans?.cannot || 'unavailable' };
        log(`FALLBACK ${[t, fn].filter((x) => x !== undefined).join(' ')}: ${p.name} ${fallback.reason} (${ans?.detail ?? ''}); used ${src}`);
      }
      if (!free[src]) throw new Error(`marketData: no ${src} client was given`);
      return { data: await free[src][fn](t, ...args), source: src, fallback };
    };
    desk[fn] = async (t, ...args) => {
      const r = await ask(t, ...args);
      return POST[fn] ? { ...r, data: POST[fn](r.data, args, t) } : r;
    };
  }
  return desk;
}

// A script's source text ('Yahoo Finance quoteSummary (...)'): unchanged when the free sources answered; the
// provider's name in place of 'Yahoo Finance' when it answered; '(provider fallback: <reason>)' per fallback.
export function stampSource(text, ...results) {
  let s = text;
  const prov = results.find((r) => r && !FREE_SOURCES.has(r.source));
  if (prov) s = s.replace('Yahoo Finance', prov.source);
  const notes = new Set(results.filter((r) => r?.fallback).map((r) => ` (provider fallback: ${r.fallback.reason})`));
  for (const n of notes) s += n;   // the same reason on several calls is said once
  return s;
}
