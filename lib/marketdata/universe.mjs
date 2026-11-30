// The universe data layer (roster D-c across the group, D-e): once a month, every member of the S&P 1500 (the official
// S&P 500, 400 and 600 members, each row with its index) with its 10-year daily prices, its consensus EPS trend for this fiscal year and next (now and 7 / 30 / 60 / 90 days
// ago, revision counts, analyst count) and its valuation fields, kept as a dated snapshot in <research_dir>/_market/universe/.
// Raw only: NTM blends, revision breadth, baskets and quadrants belong to the skills that read it (model-momentum).
// Every fetch goes through the front desk, so a provider adapter answers it once one exists.
import path from 'node:path';
import { researchDir } from '../settings.mjs';
import { retry, POLICY, nyDate, dotTicker } from './util.mjs';
import * as store from './universe-store.mjs';

export const MAX_AGE_DAYS = 35;          // a read flags the snapshot stale after this; a run refreshes first
export const SCHEDULED_MIN_DAYS = 25;    // the monthly job does nothing when a snapshot is younger than this
export const LIMITS = { prices: 0.95, estimates: 0.85 };   // the sanity gate: shares of members with each
export const YEARS = 10;
export const BENCHMARKS = ['^SP500TR', 'SPY'];   // S&P 500 total return; SPY's adjusted close if Yahoo lacks it
export const MODULES = ['earningsTrend', 'price', 'defaultKeyStatistics', 'summaryDetail'];
export const BREAKER = 15;               // this many tickers in a row failing both fetches = Yahoo is blocking: stop
export const INDEXES = ['S&P 1500'];     // the only universe built
// The official lists each universe takes from the GICS layer. 'S&P 500' is how snapshots before 2026-11-30 were built;
// a refresh builds it only with the test escape allowOld (tests write that older shape, which the live store still holds).
export const PARTS = { 'S&P 1500': ['S&P 500', 'S&P 400', 'S&P 600'], 'S&P 500': ['S&P 500'] };
export const SURVIVORSHIP = "The universe is today's index members: past group returns leave out the names that "
  + 'dropped out, so they are biased up (free data has no membership history).';
const SCRIPT = 'node skills/model-momentum/scripts/refresh_universe.mjs';
// POLICY.quiet with one change: it gives up at once on "not found / No data / Invalid", and Yahoo's passing
// "Invalid Crumb" / "Invalid Cookie" login errors match "Invalid". Here those are retried like any other error;
// a real unknown ticker still fails at once.
export const FETCH_POLICY = { ...POLICY.quiet, giveUpOn: /^(?!.*Invalid (Crumb|Cookie)).*(not found|No data|Invalid)/i };
const NO_DATA = `no universe snapshot yet: run \`${SCRIPT}\``;

const num = (v) => (v == null || !Number.isFinite(Number(v)) ? null : Number(v));
const day = (d) => (d == null ? null : new Date(d).toISOString().slice(0, 10));

// One fiscal year of Yahoo's earningsTrend ('0y' = the current fiscal year, '+1y' = the next), or null.
function year(trend, period) {
  const x = trend.find((r) => r.period === period);
  const e = x?.epsTrend;
  if (num(e?.current) === null) return null;
  const r = x.epsRevisions ?? {};
  return { end: day(x.endDate), now: num(e.current), d7: num(e['7daysAgo']), d30: num(e['30daysAgo']),
    d60: num(e['60daysAgo']), d90: num(e['90daysAgo']), up7: num(r.upLast7days), up30: num(r.upLast30days),
    // Yahoo spells the 7-day down count with a capital D (downLast7Days); the lower-case spelling is accepted too
    down7: num(r.downLast7Days ?? r.downLast7days), down30: num(r.downLast30days),
    analysts: num(x.earningsEstimate?.numberOfAnalysts), currency: e.epsTrendCurrency ?? null };
}

export function estimatesFrom(q) {
  const trend = q?.earningsTrend?.trend ?? [];
  const fy1 = year(trend, '0y');
  const fy2 = year(trend, '+1y');
  return fy1 || fy2 ? { fy1, fy2 } : null;
}

export function valuationFrom(q) {
  const price = num(q?.price?.regularMarketPrice);
  if (price === null) return null;
  const k = q.defaultKeyStatistics ?? {};
  const s = q.summaryDetail ?? {};
  return { price, currency: q.price.currency ?? null, shares: num(k.sharesOutstanding), market_cap: num(q.price.marketCap),
    trailing_eps: num(k.trailingEps), forward_eps: num(k.forwardEps), trailing_pe: num(s.trailingPE),
    forward_pe: num(s.forwardPE),
    dividend_yield: q.summaryDetail ? (num(s.dividendYield) ?? 0) : null };
}

// Yahoo chart -> {dates, close, adjclose}: one bar per New York date (the last wins: Yahoo can repeat today's bar),
// ascending, bars without a close dropped. close = split-adjusted traded price (P/E); adjclose = also dividend-adjusted
// (returns). adjclose is rebased on every dividend, which is why each refresh refetches the whole series.
export function seriesFrom(chart) {
  const by = new Map();
  for (const q of chart?.quotes ?? []) {
    const c = num(q.close);
    if (c === null) continue;
    by.set(nyDate(q.date), [c, num(q.adjclose) ?? c]);
  }
  const dates = [...by.keys()].sort();
  return { dates, close: dates.map((d) => by.get(d)[0]), adjclose: dates.map((d) => by.get(d)[1]) };
}

export function gate(counts, members, limits = LIMITS) {
  if (!members) return ['the index has no members in the GICS snapshot'];
  const out = [];
  for (const k of ['prices', 'estimates']) {
    if (counts[k] / members < limits[k]) {
      out.push(`${k} for ${counts[k]} of ${members} members (${(100 * counts[k] / members).toFixed(1)}%, the gate is `
        + `${Math.round(limits[k] * 100)}%)`);
    }
  }
  return out;
}

// Today's official members of a universe, from the GICS layer (the 11 sectors' member lists): {tickers, index: {ticker:
// its index}}. A ticker in two lists is one member: the GICS layer already keeps the larger index; failing that, the
// first list seen is kept.
export async function membersOf(desk, universe) {
  const h = (await desk.hierarchy()).data;
  const parts = PARTS[universe];
  const seen = new Map();
  for (const code of [...new Set(h.rows.map((r) => r.sector.code))]) {
    for (const m of (await desk.members('sector', code)).data.members) {
      if (m.status === 'official' && parts.includes(m.index) && !seen.has(m.ticker)) seen.set(m.ticker, m.index);
    }
  }
  const tickers = [...seen.keys()].sort();
  return { tickers, index: Object.fromEntries(tickers.map((t) => [t, seen.get(t)])), gics_as_of: h.as_of,
    gics_stale: Boolean(h.stale) };
}

export function universeSupplier({ dir, now = () => new Date(), sleep = (ms) => new Promise((r) => setTimeout(r, ms)),
  log = (m) => console.error(m), limits = LIMITS, gap = 200 } = {}) {
  let dirPath = dir;
  const D = () => (dirPath ??= path.join(researchDir(), '_market', 'universe'));
  const from = () => {
    const d = new Date(now());
    d.setUTCFullYear(d.getUTCFullYear() - YEARS);
    return d.toISOString().slice(0, 10);
  };

  // One ticker: prices and the quote, each with the standard retries; a failure is a problem line, never a guess.
  // prices = the last date fetched this run (null = not fetched: the price file may hold an older run's series);
  // quote = whether the quote arrived (an answer with no EPS trend is data, not a failure).
  async function fetchOne(desk, t) {
    const row = { estimates: null, valuation: null, prices: null, quote: false, problems: [] };
    try {
      const c = await retry(() => desk.bars(t, from()), `${t} prices`, FETCH_POLICY, sleep);
      const s = seriesFrom(c.data);
      if (s.dates.length) {
        store.writePrices(D(), t, s);
        row.prices = s.dates.at(-1);
      } else row.problems.push(`${t}: no price bars`);
    } catch (e) {
      row.problems.push(`${t}: prices not fetched (${e.message})`);
    }
    try {
      const q = (await retry(() => desk.quote(t, MODULES), `${t} quote`, FETCH_POLICY, sleep)).data;
      row.quote = true;
      row.estimates = estimatesFrom(q);
      row.valuation = valuationFrom(q);
      if (!row.estimates) row.problems.push(`${t}: no EPS trend (no analyst estimates on Yahoo)`);
      if (!row.valuation) row.problems.push(`${t}: no price in the quote`);
    } catch (e) {
      row.problems.push(`${t}: quote not fetched (${e.message})`);
    }
    return row;
  }

  async function benchmark(desk) {
    const tried = [];
    for (const b of BENCHMARKS) {
      try {
        const s = seriesFrom((await retry(() => desk.bars(b, from()), `${b} prices`, FETCH_POLICY, sleep)).data);
        if (s.dates.length) {
          store.writePrices(D(), b, s);
          return { symbol: b, tried };
        }
        tried.push(`${b}: no bars`);
      } catch (e) {
        tried.push(`${b}: ${e.message}`);
      }
    }
    throw new Error(`no S&P 500 benchmark series (${tried.join('; ')}); nothing was written`);
  }

  // {refreshed, as_of, ...}. Skips when the newest snapshot is young enough (25 days for the scheduled job, 35 for
  // any other run) or today's run was already rejected, unless force. A snapshot of another universe (the S&P 500
  // ones before 2026-11-30) is never young: the switch runs at once. allowOld is a test-only escape that builds an
  // S&P 500 snapshot, the older shape the live store still holds.
  async function refresh(desk, { index = 'S&P 1500', force = false, scheduled = false, allowOld = false } = {}) {
    // every read serves the snapshot as "the universe", so another index must not land in the same store
    if (!INDEXES.includes(index) && !(allowOld && index === 'S&P 500')) {
      throw new Error(`the universe is the S&P 1500 only; "${index}" is not built. Nothing was fetched or written.`);
    }
    const today = nyDate(now());
    const cur = store.newestOnOrBefore(D());
    const age = cur ? store.ageDays(cur.as_of, now()) : null;
    const young = cur && cur.source.universe === index
      && (scheduled ? age < SCHEDULED_MIN_DAYS : age <= MAX_AGE_DAYS);
    if (!force && young) return { refreshed: false, as_of: cur.as_of, reason: `the ${cur.as_of} snapshot is ${age} days old` };
    if (!force && store.rejectedDays(D()).includes(today)) {
      return { refreshed: false, as_of: cur?.as_of ?? null, rejected: [`today's snapshot was rejected (see `
        + `${path.join(D(), `${today}.rejected`)}; rerun with --force to try again)`] };
    }
    const started = now().toISOString();
    const { tickers, index: indexOf, gics_as_of, gics_stale } = await membersOf(desk, index);
    const bench = await benchmark(desk);
    store.clearOldPartials(D(), today);
    // only a row with both its prices and its quote counts as done; a failed one is fetched again on resume
    const done = store.partialRows(D(), today);
    const ok = (r) => Boolean(r?.prices) && r.quote === true;
    const resumed = tickers.filter((t) => ok(done[t])).length;
    if (resumed) log(`universe: resuming today's run (${resumed} of ${tickers.length} done)`);
    let inRow = 0;
    for (const [i, t] of tickers.entries()) {
      if (ok(done[t])) continue;
      done[t] = await fetchOne(desk, t);
      store.writePartialRow(D(), today, t, done[t]);
      inRow = !done[t].prices && !done[t].quote ? inRow + 1 : 0;
      if (inRow >= BREAKER) {
        throw new Error(`universe: ${BREAKER} tickers in a row failed both their price and quote fetches (last: `
          + `${done[t].problems.join('; ')}). Yahoo looks to be blocking; no snapshot was written. Rerun later with `
          + `\`${SCRIPT} --force\`: the partial in ${store.partialDir(D(), today)} resumes the same day.`);
      }
      if ((i + 1) % 50 === 0) log(`universe: ${i + 1} of ${tickers.length}`);
      await sleep(gap);
    }
    const estimates = {};
    const valuation = {};
    const perTicker = {};
    const problems = [...bench.tried.map((x) => `benchmark ${x}`)];
    const counts = { prices: 0, estimates: 0, valuation: 0 };
    for (const t of tickers) {
      const r = done[t];
      estimates[t] = r.estimates;
      valuation[t] = r.valuation;
      perTicker[t] = { index: indexOf[t], last_price: r.prices || null, problems: r.problems };
      problems.push(...r.problems);
      counts.prices += r.prices ? 1 : 0;
      counts.estimates += r.estimates ? 1 : 0;
      counts.valuation += r.valuation ? 1 : 0;
    }
    const reasons = gate(counts, tickers.length, limits);
    const source = { universe: index, members: tickers.length, gics_as_of, gics_stale, benchmark: bench.symbol,
      years: YEARS, started_at: started, finished_at: now().toISOString(), counts, problems,
      ...(reasons.length ? { rejected: reasons } : {}) };
    store.finish(D(), today, { estimates, valuation, source, tickers: perTicker }, { rejected: reasons.length > 0 });
    if (reasons.length) {
      log(`universe: snapshot rejected (${reasons.join('; ')}); kept the ${cur?.as_of ?? 'no'} snapshot; `
        + `\`${SCRIPT} --force\` today refetches only the failed tickers`);
      return { refreshed: false, as_of: cur?.as_of ?? null, rejected: reasons, counts, problems };
    }
    return { refreshed: true, as_of: today, members: tickers.length, benchmark: bench.symbol, counts, problems };
  }

  // Tickers outside the universe, fetched on demand (a thin group's neighbours). Not gated: each row says what it lacks.
  async function fetchExtras(desk, tickers) {
    const today = nyDate(now());
    const rows = {};
    for (const raw of tickers) {
      const t = dotTicker(raw);
      rows[t] = await fetchOne(desk, t);
      await sleep(gap);
    }
    store.writeExtras(D(), today, rows);
    return { as_of: today, rows };
  }

  const trim = (s, lo, hi) => {
    const i = s.dates.findIndex((d) => d >= lo);
    let j = s.dates.length;
    while (j > 0 && s.dates[j - 1] > hi) j--;
    const a = i < 0 ? s.dates.length : i;
    return { dates: s.dates.slice(a, j), close: s.close.slice(a, j), adjclose: s.adjclose.slice(a, j) };
  };

  // Rejected days after `after` (and on or before `upTo`), with the gate's reasons: [{day, reasons}].
  const rejectedAfter = (after, upTo = null) => store.rejectedDays(D())
    .filter((d) => (after === null || d > after) && (upTo === null || d <= upTo))
    .map((d) => ({ day: d, reasons: store.rejectedReasons(D(), d) }));

  // Why the answer may not be current: too old, or a newer run was rejected. null when neither.
  const staleReason = (asOf, age, rejected, ref) => {
    const out = [];
    if (age > MAX_AGE_DAYS) out.push(`the ${asOf} snapshot is ${age} days old${ref ? ` on ${ref}` : ''}; run \`${SCRIPT}\``);
    for (const r of rejected) {
      out.push(`the ${r.day} snapshot was rejected (${r.reasons.join('; ')}), so the ${asOf} one is served; `
        + `rerun \`${SCRIPT} --force\` to try again`);
    }
    return out.length ? out.join('; ') : null;
  };
  const noData = (rejected) => (rejected.length
    ? `${NO_DATA}; ${rejected.map((r) => `the ${r.day} snapshot was rejected (${r.reasons.join('; ')})`).join('; ')}: `
      + `rerun \`${SCRIPT} --force\``
    : NO_DATA);

  // The snapshot nearest on or before as_of, with rows for the tickers asked (default: every member). A ticker that is
  // not a member comes from extras, labelled extra with its own date and age, or null. Prices trimmed to [since,
  // as_of]; a member whose price fetch failed in that snapshot gets prices null (the price file still holds an older
  // run's series, which would read as current). Age and stale are measured from as_of when given (a historical read
  // asks "was this current then?"), from today otherwise. Never touches the network.
  function read({ as_of = null, tickers = null, since = '0000-00-00', prices = true } = {}) {
    const snap = store.newestOnOrBefore(D(), as_of);
    if (!snap) {
      const first = store.days(D())[0];
      if (first) throw new Error(`no snapshot on or before ${as_of}; the first is ${first}`);
      throw new Error(noData(rejectedAfter(null, as_of)));
    }
    const today = nyDate(now());
    const ref = as_of && as_of < today ? as_of : null;
    const refDate = ref ? new Date(`${ref}T12:00:00Z`) : now();
    const age = store.ageDays(snap.as_of, refDate);
    const extras = store.readExtras(D(), as_of);
    const want = tickers ? tickers.map(dotTicker) : Object.keys(snap.estimates);
    const rows = {};
    const series = (t, hi) => {
      const s = prices ? store.readPrices(D(), t) : null;
      return s ? trim(s, since, hi) : null;
    };
    for (const t of want) {
      if (t in snap.estimates) {
        const k = snap.tickers[t];
        rows[t] = { extra: false, as_of: snap.as_of, index: k.index ?? null, estimates: snap.estimates[t],
          valuation: snap.valuation[t], last_price: k.last_price, prices: k.last_price ? series(t, snap.as_of) : null,
          problems: k.problems };
      } else if (extras[t]) {
        const { as_of: d, row } = extras[t];
        const a = store.ageDays(d, refDate);
        rows[t] = { extra: true, as_of: d, index: null, age_days: a, stale: a > MAX_AGE_DAYS, estimates: row.estimates,
          valuation: row.valuation, last_price: row.prices || null, prices: row.prices ? series(t, d) : null,
          problems: row.problems };
      } else rows[t] = null;
    }
    const src = snap.source;
    const rejected = rejectedAfter(snap.as_of, as_of);
    return { as_of: snap.as_of, age_days: age, stale: age > MAX_AGE_DAYS,
      stale_reason: staleReason(snap.as_of, age, rejected, ref), rejected,
      universe: src.universe, members: src.members, gics_as_of: src.gics_as_of, benchmark: src.benchmark,
      survivorship: SURVIVORSHIP, problems: src.problems, benchmark_prices: series(src.benchmark, snap.as_of), rows };
  }

  function status() {
    const all = store.days(D());
    const snap = all.length ? store.readSnapshot(D(), all.at(-1)) : null;
    if (!snap) {
      const rejected = rejectedAfter(null);
      return { as_of: null, snapshots: 0, rejected, reason: noData(rejected) };
    }
    const age = store.ageDays(snap.as_of, now());
    const rejected = rejectedAfter(snap.as_of);
    return { as_of: snap.as_of, age_days: age, stale: age > MAX_AGE_DAYS,
      stale_reason: staleReason(snap.as_of, age, rejected, null), snapshots: all.length, rejected,
      universe: snap.source.universe, members: snap.source.members, counts: snap.source.counts,
      benchmark: snap.source.benchmark, problems: snap.source.problems.length };
  }

  return { name: 'universe', refresh, fetchExtras, read, status, dir: D };
}
