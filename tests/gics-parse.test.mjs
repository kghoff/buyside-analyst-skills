// Parsing and joining the GICS pages, and the sanity gate. A guessed or mis-joined sub-industry puts the wrong names
// on a comp sheet and in a neighborhood ranking; a half-fetched page must never replace a good snapshot. No network.
import test from 'node:test';
import assert from 'node:assert/strict';
import { parseHierarchy, parseConstituents, join, gate, LIMITS } from '../lib/marketdata/gics-parse.mjs';
import { wiki } from './gics-helpers.mjs';

test('the hierarchy has every level with codes, built from the rowspan table', () => {
  const h = parseHierarchy(wiki('gics'));
  assert.equal(h.length, 163);
  assert.equal(new Set(h.map((r) => r.sector.code)).size, 11);
  assert.equal(new Set(h.map((r) => r.industry_group.code)).size, 25);
  assert.equal(new Set(h.map((r) => r.industry.code)).size, 74);
  assert.deepEqual(h.find((r) => r.sub_industry.code === '35101010'), {
    sector: { code: '35', name: 'Health Care' },
    industry_group: { code: '3510', name: 'Health Care Equipment & Services' },
    industry: { code: '351010', name: 'Health Care Equipment & Supplies' },
    sub_industry: { code: '35101010', name: 'Health Care Equipment' },
  });
});

test('each S&P list parses whatever its header markup (500 one-line, 400 attributed, 600 anchored)', () => {
  const { rows: t500, problems } = parseConstituents(wiki('sp500'), 'S&P 500');
  assert.deepEqual(problems, []);
  assert.equal(t500.length, 8);
  assert.deepEqual(t500.find((r) => r.ticker === 'DXCM'),
    { ticker: 'DXCM', security: 'Dexcom', index: 'S&P 500', sub_industry_name: 'Health Care Equipment' });
  assert.ok(t500.some((r) => r.ticker === 'BRK.B'), 'share classes keep the dot spelling the repo uses');
  assert.deepEqual(parseConstituents(wiki('sp400'), 'S&P 400').rows.map((r) => r.ticker), ['AA', 'AAL', 'AAON']);
  assert.deepEqual(parseConstituents(wiki('sp600'), 'S&P 600').rows.map((r) => r.ticker), ['AAMI', 'AAP', 'AAT']);
});

test('a dash-spelled share class parses to the dot spelling', () => {
  // Lookups and overrides spell BRK-B / BF-B as BRK.B / BF.B; a list row left dashed could never match one.
  const wt = '{| class="wikitable"\n|-\n! Symbol\n! Security\n! GICS Sub-Industry\n|-\n| BF-B\n| Brown-Forman\n| Distillers & Vintners\n|}';
  assert.deepEqual(parseConstituents(wt, 'S&P 500').rows.map((r) => r.ticker), ['BF.B']);
});

test('a page without the constituents table is a plain error naming the page', () => {
  assert.throws(() => parseConstituents('{| class="wikitable"\n|}', 'S&P 500'), /S&P 500 page: no table with Symbol and GICS Sub-Industry/);
  assert.throws(() => parseHierarchy('no tables here'), /GICS page: no table/);
});

test('join: a case or "and" variant still joins; an unknown name stays null and is listed, never guessed', () => {
  const h = parseHierarchy(wiki('gics'));
  const { constituents, problems } = join(h, [
    { ticker: 'X', index: 'S&P 500', sub_industry_name: 'health care  EQUIPMENT' },
    { ticker: 'Y', index: 'S&P 500', sub_industry_name: 'Oil and Gas Drilling' },
    { ticker: 'Z', index: 'S&P 500', sub_industry_name: 'Health Care Gadgets' },
  ]);
  assert.deepEqual(constituents.map((r) => r.sub_industry_code), ['35101010', '10101010', null]);
  assert.deepEqual(problems, ['unmatched sub-industry "Health Care Gadgets" (1 tickers)']);
});

test('a ticker in two lists keeps the larger index and says so (Wikipedia lags an index migration)', () => {
  const h = parseHierarchy(wiki('gics'));
  const { constituents } = join(h, [
    { ticker: 'CORT', index: 'S&P 600', sub_industry_name: 'Pharmaceuticals' },
    { ticker: 'CORT', index: 'S&P 400', sub_industry_name: 'Pharmaceuticals' },
  ]);
  assert.equal(constituents.length, 1);
  assert.equal(constituents[0].index, 'S&P 400');
  assert.match(constituents[0].note, /also listed in the S&P 600 list/);
});

test('the gate rejects a short list, a short hierarchy, a wrong sector count and too many unmatched names', () => {
  const h = parseHierarchy(wiki('gics'));
  const ok = { hierarchy: h, constituents: [{ sub_industry_code: '35101010' }],
    counts: { 'S&P 500': 500, 'S&P 400': 400, 'S&P 600': 600 } };
  assert.deepEqual(gate(ok), []);
  assert.match(gate({ ...ok, counts: { ...ok.counts, 'S&P 600': 300 } }).join(), /S&P 600 list has 300 rows, fewer than 540/);
  assert.match(gate({ ...ok, hierarchy: h.slice(0, 100) }).join(), /100 sub-industries, fewer than 150/);
  assert.match(gate({ ...ok, hierarchy: h.filter((r) => r.sector.code !== '10') }).join(), /10 sectors, not 11/);
  const many = Array.from({ length: 100 }, (_, i) => ({ sub_industry_code: i < 3 ? null : '35101010' }));
  assert.match(gate({ ...ok, constituents: many }).join(), /3 of 100 tickers have a sub-industry name not in the GICS hierarchy/);
  assert.equal(LIMITS.maxUnmatched, 0.02);
});

const page = (rows) => `{| class="wikitable"\n|-\n! Symbol !! Security !! GICS Sub-Industry\n${rows.map((r) => `|-\n| ${r}`).join('\n')}\n|}`;

test('a row that cannot be read is reported with its page and row number, never dropped silently', () => {
  const { rows, problems } = parseConstituents(page(['AAA || Alpha || Gold', 'BBB || Beta', ' || Gamma || Gold', 'DDD || Delta || ']), 'S&P 500');
  assert.deepEqual(rows.map((r) => r.ticker), ['AAA']);
  assert.deepEqual(problems, [
    'S&P 500 list: row 2 has 2 cells, header has 3: "BBB | Beta"',
    'S&P 500 list: row 3 has no symbol: " | Gamma | Gold"',
    'S&P 500 list: row 4 has no GICS sub-industry: "DDD | Delta | "',
  ]);
});

test('the gate counts unreadable rows with the unmatched ones: a page that half-parses must not pass', () => {
  const h = parseHierarchy(wiki('gics'));
  const ok = { hierarchy: h, counts: { 'S&P 500': 500, 'S&P 400': 400, 'S&P 600': 600 } };
  const hundred = (bad, n = 100) => Array.from({ length: n }, (_, i) => ({ sub_industry_code: i < bad ? null : '35101010' }));
  assert.deepEqual(gate({ ...ok, constituents: hundred(2) }), [], 'exactly 2% unmatched passes (the limit is "more than 2%")');
  assert.match(gate({ ...ok, constituents: hundred(2, 99) }).join(), /2 of 99 tickers/, 'just over 2% rejects');
  assert.match(gate({ ...ok, constituents: hundred(2), unreadable: 1 }).join(),
    /3 of 101 tickers have a sub-industry name not in the GICS hierarchy or a row that could not be read/);
});

test('a problem line quotes at most ~120 characters of the row, so one bad row cannot flood the warnings', () => {
  const { problems } = parseConstituents(page([`AAA || ${'x'.repeat(500)}`]), 'S&P 500');
  assert.equal(problems.length, 1);
  assert.ok(problems[0].length < 200, problems[0]);
  assert.match(problems[0], /^S&P 500 list: row 1 has 2 cells, header has 3: "AAA \| x+\.\.\."$/);
});
