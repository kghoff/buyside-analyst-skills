// GICS from Wikipedia: the hierarchy page (codes for all four levels) and the S&P 500 / 400 / 600 lists (sub-industry
// names per ticker), joined by name. A name that does not join stays null: a guessed sub-industry would put the wrong
// names on a comp sheet and in a neighborhood. Pure: no network, no files.
import { tables } from './wikitext.mjs';
import { dotTicker } from './util.mjs';

export const LEVELS = { sector: 2, industry_group: 4, industry: 6, sub_industry: 8 };
export const INDEXES = [
  { index: 'S&P 500', title: 'List of S&P 500 companies', expected: 500 },
  { index: 'S&P 400', title: 'List of S&P 400 companies', expected: 400 },
  { index: 'S&P 600', title: 'List of S&P 600 companies', expected: 600 },
];
export const HIERARCHY_TITLE = 'Global Industry Classification Standard';
// The sanity gate (see "Sanity gate" in lib/marketdata/NOTES.md): a refresh below these is rejected and the previous snapshot stays current.
export const LIMITS = { indexShare: 0.9, minSubIndustries: 150, sectors: 11, maxUnmatched: 0.02 };

export const norm = (s) => String(s ?? '').toLowerCase().replace(/\s+and\s+/g, ' & ').replace(/\s+/g, ' ').trim();

// [{sector, industry_group, industry, sub_industry}], each {code, name}, one row per 8-digit sub-industry. The table
// uses rowspans, so codes are paired with the name cell that follows them and the levels come from code prefixes.
export function parseHierarchy(wikitext) {
  const t = tables(wikitext).find((x) => {
    const h = x.header.map(norm);
    return h.includes('sector') && h.includes('sub-industry');
  });
  if (!t) throw new Error('GICS page: no table with Sector and Sub-Industry headers');
  const flat = t.rows.flat();
  const names = {};
  for (let k = 0; k < flat.length - 1; k++) {
    if (/^(\d{2}|\d{4}|\d{6}|\d{8})$/.test(flat[k])) names[flat[k]] = flat[k + 1];
  }
  const lvl = (code) => ({ code, name: names[code] ?? null });
  return Object.keys(names).filter((c) => c.length === 8).sort().map((c) => ({
    sector: lvl(c.slice(0, 2)), industry_group: lvl(c.slice(0, 4)), industry: lvl(c.slice(0, 6)), sub_industry: lvl(c),
  }));
}

// {rows: [{ticker, security, index, sub_industry_name}], problems: [lines]} from one S&P list page. Columns are found
// by header name, so a new or reordered column on the page does not break it. A row with the wrong cell count, no
// symbol or no sub-industry is not used (its columns cannot be trusted) but is named in `problems`, never dropped
// silently; the gate counts it with the unmatched rows.
export function parseConstituents(wikitext, index) {
  const t = tables(wikitext).find((x) => {
    const h = x.header.map(norm);
    return h.includes('symbol') && h.includes('gics sub-industry');
  });
  if (!t) throw new Error(`${index} page: no table with Symbol and GICS Sub-Industry headers`);
  const h = t.header.map(norm);
  const [s, sec, sub] = [h.indexOf('symbol'), h.indexOf('security'), h.indexOf('gics sub-industry')];
  const rows = [];
  const problems = [];
  t.rows.forEach((r, k) => {
    const text = r.slice(0, 3).join(' | ');
    const say = (what) => problems.push(`${index} list: row ${k + 1} ${what}: "${text.length > 120 ? `${text.slice(0, 120)}...` : text}"`);
    if (r.length !== h.length) return say(`has ${r.length} cells, header has ${h.length}`);
    if (!r[s]) return say('has no symbol');
    if (!r[sub]) return say('has no GICS sub-industry');
    rows.push({ ticker: dotTicker(r[s]), security: sec >= 0 ? r[sec] : null, index, sub_industry_name: r[sub] });
  });
  return { rows, problems };
}

// Join each row's sub-industry name to the hierarchy. A ticker in two lists (an index migration) keeps the larger
// index (500 > 400 > 600) and says so in `note`. Returns {constituents, problems}.
export function join(hierarchy, rows) {
  const byName = new Map(hierarchy.map((r) => [norm(r.sub_industry.name), r.sub_industry.code]));
  const rank = Object.fromEntries(INDEXES.map((x, i) => [x.index, i]));
  const seen = new Map();
  for (const r of rows) {
    const row = { ...r, sub_industry_code: byName.get(norm(r.sub_industry_name)) ?? null };
    const prev = seen.get(r.ticker);
    if (!prev) { seen.set(r.ticker, row); continue; }
    const [keep, drop] = rank[prev.index] <= rank[row.index] ? [prev, row] : [row, prev];
    keep.note = `also listed in the ${drop.index} list; the larger index is kept`;
    seen.set(r.ticker, keep);
  }
  const constituents = [...seen.values()];
  const unmatched = {};
  for (const r of constituents) {
    if (r.sub_industry_code === null) unmatched[r.sub_industry_name] = (unmatched[r.sub_industry_name] || 0) + 1;
  }
  const problems = Object.entries(unmatched).map(([n, k]) => `unmatched sub-industry "${n}" (${k} tickers)`);
  return { constituents, problems };
}

// The reasons to reject a fresh snapshot ([] = accept). `counts` are the rows each list page gave, before
// de-duplication; `unreadable` the rows parseConstituents could not read, counted with the unmatched ones.
export function gate({ hierarchy, constituents, counts, unreadable = 0 }, limits = LIMITS,
  expected = Object.fromEntries(INDEXES.map((x) => [x.index, x.expected]))) {
  const reasons = [];
  for (const [ix, n] of Object.entries(expected)) {
    const got = counts[ix] ?? 0;
    const min = Math.ceil(limits.indexShare * n);
    if (got < min) reasons.push(`${ix} list has ${got} rows, fewer than ${min}`);
  }
  const sectors = new Set(hierarchy.map((r) => r.sector.code)).size;
  if (hierarchy.length < limits.minSubIndustries) {
    reasons.push(`GICS hierarchy has ${hierarchy.length} sub-industries, fewer than ${limits.minSubIndustries}`);
  }
  if (sectors !== limits.sectors) reasons.push(`GICS hierarchy has ${sectors} sectors, not ${limits.sectors}`);
  const un = constituents.filter((r) => r.sub_industry_code === null).length + unreadable;
  const all = constituents.length + unreadable;
  if (all && un / all > limits.maxUnmatched) {
    reasons.push(`${un} of ${all} tickers have a sub-industry name not in the GICS hierarchy`
      + `${unreadable ? ` or a row that could not be read (${unreadable})` : ''} (over ${limits.maxUnmatched * 100}%)`);
  }
  return reasons;
}
