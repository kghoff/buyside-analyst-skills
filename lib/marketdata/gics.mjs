// The free GICS supplier: Wikipedia's S&P 500 / 400 / 600 lists joined to its GICS hierarchy page, kept as dated
// snapshots in <research_dir>/_market/gics/ and refreshed when the newest is over MAX_AGE_DAYS old. A ticker outside the
// S&P 1500 is not_classified (decided 2026-11-29: never guessed). The user's overrides are applied by the front desk
// (overlayClassification / overlayMembers), so they sit on top of a provider's answer too.
import fs from 'node:fs';
import path from 'node:path';
import { researchDir } from '../settings.mjs';
import { retry, POLICY, dotTicker } from './util.mjs';
import { INDEXES, HIERARCHY_TITLE, LEVELS, LIMITS, parseHierarchy, parseConstituents, join, gate, norm } from './gics-parse.mjs';
import * as store from './gics-store.mjs';

export const MAX_AGE_DAYS = 35;
const UA = 'buyside-analyst-skills (GICS classification reader)';   // generic: no name or email (house rule)
const NO_DATA = 'no GICS data yet: run `node lib/marketdata/gics-cli.mjs refresh` when Wikipedia is reachable';
// The page's raw wikitext; with a revision id, that revision (so the revision the snapshot cites is the one parsed).
export const rawUrl = (title, revid = null) => `https://en.wikipedia.org/w/index.php?title=${encodeURIComponent(title.replace(/ /g, '_'))}`
  + `${revid ? `&oldid=${revid}` : ''}&action=raw`;
export const revUrl = (titles) => `https://en.wikipedia.org/w/api.php?action=query&prop=revisions&rvprop=ids&format=json&titles=${encodeURIComponent(titles.join('|'))}`;

export function gicsSupplier({ fetchImpl = (...a) => globalThis.fetch(...a), dir,
  now = () => new Date(), sleep, log = (m) => console.error(m), limits = LIMITS, expected } = {}) {
  // The folder is resolved on first use, so building the front desk reads no settings for GICS.
  let dirPath = dir;
  const D = () => (dirPath ??= path.join(researchDir(), '_market', 'gics'));
  const get = (url) => retry(async () => {
    const r = await fetchImpl(url, { headers: { 'User-Agent': UA } });
    if (!r.ok) throw new Error(`HTTP ${r.status} for ${url}`);
    return r.text();
  }, 'Wikipedia', POLICY.standard, sleep);   // standard: each retry prints a line, so an outage's wait is visible
  // A page's text; a failure names the page, so the stale warning says which one even for a network error.
  const page = (title, url) => get(url).catch((e) => { throw new Error(`Wikipedia page "${title}" not fetched (${e.message})`); });

  async function fetchSnapshot() {
    const titles = [...INDEXES.map((x) => x.title), HIERARCHY_TITLE];
    const revs = {};
    try {
      const j = JSON.parse(await get(revUrl(titles)));
      for (const p of Object.values(j.query?.pages ?? {})) revs[p.title] = p.revisions?.[0]?.revid ?? null;
    } catch (e) {
      log(`GICS: Wikipedia revision ids not fetched (${e.message}); the snapshot is dated by fetch time only`);
    }
    const fetched_at = now().toISOString();
    const hUrl = rawUrl(HIERARCHY_TITLE, revs[HIERARCHY_TITLE]);
    const hierarchy = parseHierarchy(await page(HIERARCHY_TITLE, hUrl));
    const pages = [{ title: HIERARCHY_TITLE, url: hUrl, revid: revs[HIERARCHY_TITLE] ?? null, rows: hierarchy.length, fetched_at }];
    const rows = [];
    const unread = [];
    const counts = {};
    for (const x of INDEXES) {
      const url = rawUrl(x.title, revs[x.title]);
      const r = parseConstituents(await page(x.title, url), x.index);
      counts[x.index] = r.rows.length;
      rows.push(...r.rows);
      unread.push(...r.problems);
      pages.push({ title: x.title, url, revid: revs[x.title] ?? null, rows: r.rows.length, fetched_at });
    }
    const { constituents, problems } = join(hierarchy, rows);
    return { day: store.isoDay(now()), hierarchy, constituents, counts, unreadable: unread.length,
      source: { fetched_at, pages, problems: [...unread, ...problems] } };
  }

  // The newest snapshot, read once per supplier and re-read only after this supplier writes a new one.
  let cached = null;
  const snapshot = () => (cached ??= store.newest(D()));

  // {refreshed, as_of, counts?, problems?, rejected?}. Fetches only when the newest snapshot is too old (or force).
  // Without force, a refresh the gate already rejected today counts as today's attempt: the pages have not changed
  // enough in hours to be worth five more fetches per lookup.
  async function refresh({ force = false } = {}) {
    const cur = snapshot();
    if (cur && !force && store.ageDays(cur.as_of, now()) <= MAX_AGE_DAYS) return { refreshed: false, as_of: cur.as_of };
    const rejectedToday = path.join(D(), `${store.isoDay(now())}.rejected`);
    if (!force && fs.existsSync(rejectedToday)) {
      let reasons = [];
      try {
        reasons = JSON.parse(fs.readFileSync(path.join(rejectedToday, 'source.json'), 'utf8')).rejected ?? [];
      } catch { /* the folder is still named below; the reasons are a convenience */ }
      return { refreshed: false, as_of: cur?.as_of ?? null, rejected: [`today's refresh was rejected (see ${rejectedToday}; `
        + `\`refresh --force\` to try again)${reasons.length ? `: ${reasons.join('; ')}` : ''}`] };
    }
    let snap;
    try {
      snap = await fetchSnapshot();
    } catch (e) {
      // Nothing to answer from: the caller must hear it. An earlier snapshot still answers; say so, don't throw.
      if (!cur) throw e;
      log(`GICS: refresh failed (${e.message}); kept the ${cur.as_of} snapshot`);
      return { refreshed: false, failed: e.message, as_of: cur.as_of };
    }
    const reasons = gate(snap, limits, expected);
    if (reasons.length) {
      store.write(D(), snap.day, { ...snap, source: { ...snap.source, rejected: reasons } }, { rejected: true });
      log(`GICS: refresh rejected (${reasons.join('; ')}); kept the ${cur?.as_of ?? 'no'} snapshot`);
      return { refreshed: false, rejected: reasons, as_of: cur?.as_of ?? null };
    }
    store.write(D(), snap.day, snap);
    cached = null;
    return { refreshed: true, as_of: snap.day, counts: snap.counts, problems: snap.source.problems };
  }

  // One automatic refresh attempt per supplier, shared by every lookup (parallel or later), success or failure:
  // without it each lookup on an old snapshot refetched all five pages, and with Wikipedia down each waited out the
  // retries. Resolves to why the answers are stale (null when the refresh worked or was not needed).
  let auto = null;
  const autoRefresh = () => (auto ??= refresh().then(
    (r) => (r.rejected ? `refresh rejected: ${r.rejected.join('; ')}` : r.failed ? `refresh failed: ${r.failed}` : null),
    (e) => `refresh failed: ${e.message}`,
  ));

  // The snapshot to answer from: refreshed first when too old; the old one, flagged stale, when that fails.
  let warned = false;   // the stale warning once per supplier, not once per ticker
  async function current() {
    const why = await autoRefresh();
    const snap = snapshot();
    if (!snap) throw new Error(why ? `${NO_DATA} (${why})` : NO_DATA);
    const stale = Boolean(why) && store.ageDays(snap.as_of, now()) > MAX_AGE_DAYS;
    if (stale && !warned) log(`GICS: answering from the ${snap.as_of} snapshot (${why})`);
    warned ||= stale;
    return { snap, stale, stale_reason: stale ? why : null };
  }

  const levelsOf = (hier, code) => {
    const row = hier.find((r) => r.sub_industry.code === code);
    if (row) return { sector: row.sector, industry_group: row.industry_group, industry: row.industry, sub_industry: row.sub_industry };
    return { sector: null, industry_group: null, industry: null, sub_industry: { code, name: null } };
  };
  const sourceNote = (snap, index) => {
    const title = INDEXES.find((x) => x.index === index)?.title;
    const p = snap.source.pages?.find((x) => x.title === title);
    return `Wikipedia ${title}${p?.revid ? `, rev ${p.revid}` : ''}`;
  };

  async function classification(ticker) {
    const { snap, stale, stale_reason } = await current();
    const t = dotTicker(ticker);
    const row = snap.constituents.find((r) => r.ticker === t);
    const base = { ticker: t, as_of: snap.as_of, stale, stale_reason };
    if (!row) return { status: 'not_classified', ...base, reason: `not in the S&P 500/400/600 as of ${snap.as_of}` };
    const out = { status: 'official', ...base, index: row.index, security: row.security, ...levelsOf(snap.hierarchy, row.sub_industry_code),
      source_note: sourceNote(snap, row.index) };
    if (row.sub_industry_code === null) {
      out.sub_industry = { code: null, name: row.sub_industry_name };
      out.problem = `sub-industry "${row.sub_industry_name}" is not in the GICS hierarchy of ${snap.as_of}`;
    }
    if (row.note) out.note = row.note;
    return out;
  }

  async function members(level, code) {
    if (!Object.hasOwn(LEVELS, level)) throw new Error(`level must be one of ${Object.keys(LEVELS).join(', ')}`);
    const c = String(code);
    if (!new RegExp(`^\\d{${LEVELS[level]}}$`).test(c)) throw new Error(`a ${level} code has ${LEVELS[level]} digits, not "${c}"`);
    const { snap, stale, stale_reason } = await current();
    const row = snap.hierarchy.find((r) => r[level].code === c);
    if (!row) throw new Error(`${level} ${c} is not in the GICS hierarchy of ${snap.as_of}`);
    const list = snap.constituents.filter((r) => r.sub_industry_code?.startsWith(c))
      .map((r) => ({ ticker: r.ticker, security: r.security, index: r.index, status: 'official' }));
    return { level, code: c, name: row[level].name, as_of: snap.as_of, stale, stale_reason, members: list };
  }

  async function hierarchy() {
    const { snap, stale, stale_reason } = await current();
    return { as_of: snap.as_of, stale, stale_reason, rows: snap.hierarchy };
  }

  // Overrides: local only, expanded with the newest local hierarchy.
  const localHierarchy = () => snapshot()?.hierarchy ?? [];

  function resolve(nameOrCode) {
    const hier = localHierarchy();
    if (!hier.length) throw new Error(NO_DATA);
    const q = String(nameOrCode ?? '').trim();
    const hit = hier.find((r) => r.sub_industry.code === q || norm(r.sub_industry.name) === norm(q));
    if (hit) return hit.sub_industry.code;
    const words = new Set(norm(q).split(/[^a-z0-9&]+/).filter(Boolean));
    const near = hier.map((r) => [r.sub_industry.name, norm(r.sub_industry.name).split(/[^a-z0-9&]+/).filter((w) => words.has(w)).length])
      .filter(([, s]) => s > 0).sort((a, b) => b[1] - a[1]).slice(0, 3).map(([n]) => n);
    throw new Error(`"${q}" is not a GICS sub-industry${near.length ? `; closest: ${near.join(', ')}` : ''}`);
  }

  function setOverride(ticker, nameOrCode, source) {
    if (!source || !String(source).trim()) throw new Error('an override needs --source "<why this sub-industry>"');
    const t = dotTicker(ticker);
    const o = store.readOverrides(D());
    o[t] = { sub_industry_code: resolve(nameOrCode), source: String(source).trim(), date: store.isoDay(now()) };
    store.writeOverrides(D(), o);
    return { ticker: t, ...o[t] };
  }

  function removeOverride(ticker) {
    const t = dotTicker(ticker);
    const o = store.readOverrides(D());
    const removed = t in o;
    if (removed) {
      delete o[t];
      store.writeOverrides(D(), o);
    }
    return { ticker: t, removed };
  }

  // An override wins over any answer and says what it replaced.
  function overlayClassification(data, ticker = data.ticker) {
    const ov = store.readOverrides(D())[dotTicker(ticker)];
    if (!ov) return data;
    const { status, index, sector, industry_group, industry, sub_industry, source_note, problem, note, reason, ...rest } = data;
    return { status: 'user', ...rest, ticker: dotTicker(ticker), ...levelsOf(localHierarchy(), ov.sub_industry_code),
      note: `user-supplied ${ov.date}: ${ov.source}`, replaced: status === 'not_classified' ? null : data };
  }

  // Members with the user's overrides: an overridden ticker leaves its official group and joins its override's.
  function overlayMembers(data) {
    const ovs = Object.entries(store.readOverrides(D()));
    const moved = new Set(ovs.map(([t]) => t));
    const users = ovs.filter(([, o]) => o.sub_industry_code.startsWith(data.code))
      .map(([t, o]) => ({ ticker: t, security: null, index: null, status: 'user', note: `user-supplied ${o.date}: ${o.source}` }));
    return { ...data, members: [...data.members.filter((m) => !moved.has(m.ticker)), ...users] };
  }

  return { name: 'wikipedia', classification, members, hierarchy, refresh, setOverride, removeOverride,
    overlayClassification, overlayMembers, dir: D };
}
