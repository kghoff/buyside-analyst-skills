import { describe, it, expect } from 'vitest';
import {
  rowsFromColumns, parseFiscalTags, selectFilings, looksLikeEarningsRelease, selectProxies, parseExhibitIndex, classifyExhibit, filingUrl, newsLabel,
} from '../scripts/sec.mjs';

// A December-year-end company filing on a normal cadence, 2013–2025.
function decemberCompany() {
  const f = [];
  let n = 0;
  const add = (form, reportDate, filingDate, items = '') =>
    f.push({ accn: `0000000000-00-${String(++n).padStart(6, '0')}`, form, reportDate, filingDate, primaryDocument: 'doc.htm', items });
  for (let y = 2013; y <= 2025; y++) {
    add('10-Q', `${y}-03-31`, `${y}-05-05`);
    add('10-Q', `${y}-06-30`, `${y}-08-05`);
    add('10-Q', `${y}-09-30`, `${y}-11-05`);
    add('10-K', `${y}-12-31`, `${y + 1}-02-10`);
    add('8-K', '', `${y}-04-25`, '2.02,9.01');
    add('8-K', '', `${y}-07-25`, '2.02,9.01');
    add('8-K', '', `${y}-10-25`, '2.02,9.01');
    add('8-K', '', `${y + 1}-01-28`, '2.02,9.01');
  }
  add('10-K/A', '2024-12-31', '2025-04-30');
  add('8-K', '', '2024-06-13', '7.01,9.01');
  add('8-K', '', '2020-06-13', '7.01,9.01');
  return f;
}

describe('selectFilings', () => {
  const sel = selectFilings({ filings: decemberCompany(), fiscalTags: new Map(), fiscalYearEnd: '1231' });

  it('takes exactly the 10 most recent 10-Ks (10 years of annuals)', () => {
    expect(sel.tenKs.map((f) => f.fy)).toEqual([2025, 2024, 2023, 2022, 2021, 2020, 2019, 2018, 2017, 2016]);
  });
  it('takes 10-Qs for the same 10 fiscal years as the 10-Ks (model-historicals builds 10 years of quarters)', () => {
    // Q4 lives in the 10-K, so 10 years of quarters = Q1-Q3 10-Qs for every 10-K year.
    expect(sel.tenQs).toHaveLength(30);
    for (const k of sel.tenKs) {
      expect(sel.tenQs.filter((q) => q.fy === k.fy).map((q) => q.fq).sort()).toEqual([1, 2, 3]);
    }
    expect(Math.min(...sel.tenQs.map((f) => f.fy))).toBe(2016);
    expect(sel.window[0]).toEqual({ fy: 2025, fq: 4 });
    expect(sel.window[11]).toEqual({ fy: 2023, fq: 1 });
  });
  it('takes earnings releases for the same fiscal years as the 10-Ks, not just the 12-quarter window', () => {
    // /model-kpis needs every year's reconciliations and /model-price-history every quarter's release date
    // (house default); transcripts and decks still use the 12-quarter window.
    expect(sel.releaseWindow).toHaveLength(40);
    expect(sel.releaseWindow.at(-1)).toEqual({ fy: 2016, fq: 1 });
    expect(new Set(sel.releases.map((r) => r.fy))).toEqual(new Set(sel.tenKs.map((k) => k.fy)));
    expect(sel.releases.find((r) => r.filingDate === '2026-01-28')).toMatchObject({ fy: 2025, fq: 4 });
    expect(sel.window).toHaveLength(12);
  });
  it('skips amendments instead of letting them replace the original', () => {
    expect(sel.skipped.map((f) => f.form)).toEqual(['10-K/A']);
    expect(sel.tenKs.find((f) => f.fy === 2024).form).toBe('10-K');
  });
  it('keeps Reg FD 8-Ks from the last 3 years only', () => {
    expect(sel.regFd.map((f) => f.filingDate)).toEqual(['2024-06-13']);
  });
});

describe('selectFilings: the company\'s other news (every 8-K but earnings)', () => {
  // Being informed on a name means every release: a payer or FDA decision (8.01), a management change (5.02, often
  // with no press release attached), a deal (1.01), a Reg FD release (7.01). Only collecting the earnings 8-Ks
  // (2.02) would let the weekly monitor miss the one release that moves the thesis.
  const filings = [
    ...decemberCompany(),
    { accn: 'n801', form: '8-K', reportDate: '', filingDate: '2025-11-19', primaryDocument: 'n.htm', items: '8.01,9.01' },
    { accn: 'n502', form: '8-K', reportDate: '', filingDate: '2025-08-04', primaryDocument: 'm.htm', items: '5.02' },
    { accn: 'n101', form: '8-K', reportDate: '', filingDate: '2025-03-03', primaryDocument: 'd.htm', items: '1.01,7.01,9.01' },
    { accn: 'old', form: '8-K', reportDate: '', filingDate: '2021-03-03', primaryDocument: 'o.htm', items: '8.01' },
  ];
  const sel = selectFilings({ filings, fiscalTags: new Map(), fiscalYearEnd: '1231' });
  it('takes every non-earnings 8-K of the last 3 years, newest first, the Reg FD ones included', () => {
    const regFd2024 = sel.regFd.find((f) => f.filingDate === '2024-06-13').accn;
    expect(sel.news.map((f) => f.accn)).toEqual(['n801', 'n502', 'n101', regFd2024]);
  });
  it('never takes an earnings 8-K: those are the Press Releases, which the print logic counts', () => {
    expect(sel.news.some((f) => /\b2\.02\b/.test(f.items))).toBe(false);
  });
  it('dates each one to the fiscal quarter it follows, so a targeted run can ask for the last quarters', () => {
    expect(sel.news[0]).toMatchObject({ fy: 2025, fq: 3 });
  });
});

describe('newsLabel', () => {
  const f = { filingDate: '2026-11-19', items: '8.01,9.01' };
  it('names the date, the ticker and the 8-K items (9.01 is only the exhibit list)', () => {
    expect(newsLabel(f, 'DXCM', { type: 'EX-99.1' })).toBe('2026-11-19 DXCM 8-K 8.01 EX-99.1');
  });
  it('names an 8-K saved whole (no press release attached) by its items alone', () => {
    expect(newsLabel({ filingDate: '2026-08-04', items: '5.02' }, 'DXCM', null)).toBe('2026-08-04 DXCM 8-K 5.02');
  });
  it('never reads like an earnings release, so the print counter and model-update never mistake it', () => {
    expect(newsLabel(f, 'DXCM', { type: 'EX-99.1' })).not.toMatch(/\bQ[1-4]\b|release/);
  });
});

describe('selectFilings when earnings are out but the 10-Q is not', () => {
  const filings = [
    ...decemberCompany(),
    { accn: 'new', form: '8-K', reportDate: '', filingDate: '2026-04-24', primaryDocument: 'd.htm', items: '2.02,9.01' },
  ];
  const sel = selectFilings({ filings, fiscalTags: new Map(), fiscalYearEnd: '1231' });
  it('anchors the window on the newest release quarter', () => {
    expect(sel.window[0]).toEqual({ fy: 2026, fq: 1 });
    expect(sel.window[11]).toEqual({ fy: 2023, fq: 2 });
    expect(sel.releases.find((r) => r.accn === 'new')).toMatchObject({ fy: 2026, fq: 1 });
  });
  it("keeps the current year's 10-Qs alongside the 10 years of 10-K quarters", () => {
    const withQ1 = selectFilings({
      filings: [...filings, { accn: 'q1', form: '10-Q', reportDate: '2026-03-31', filingDate: '2026-05-05', primaryDocument: 'q.htm', items: '' }],
      fiscalTags: new Map(), fiscalYearEnd: '1231',
    });
    expect(withQ1.tenQs).toHaveLength(31);
    expect(withQ1.tenQs[0]).toMatchObject({ fy: 2026, fq: 1 });
  });
});

describe('selectFilings dedupe and transition reports', () => {
  const mk = (accn, form, reportDate, filingDate) => ({ accn, form, reportDate, filingDate, primaryDocument: 'd.htm', items: '' });
  it('keeps two 10-Ks with distinct period ends even if XBRL fy tags collide', () => {
    const filings = [mk('k1', '10-K', '2024-12-31', '2025-02-10'), mk('k2', '10-K', '2023-12-31', '2024-02-10')];
    const fiscalTags = new Map([['k1', { fy: 2024, fq: 4 }], ['k2', { fy: 2024, fq: 4 }]]);
    const sel = selectFilings({ filings, fiscalTags, fiscalYearEnd: '1231' });
    expect(sel.tenKs.map((f) => f.accn)).toEqual(['k1', 'k2']);
  });
  it('reports transition filings within the 10-year span, not older amendments', () => {
    const filings = [
      mk('k1', '10-K', '2024-12-31', '2025-02-10'), mk('k2', '10-K', '2015-12-31', '2016-02-10'),
      mk('t1', '10-KT', '2021-12-31', '2022-03-01'), mk('a1', '10-K/A', '2009-12-31', '2010-03-01'),
    ];
    const sel = selectFilings({ filings, fiscalTags: new Map(), fiscalYearEnd: '1231' });
    expect(sel.skipped.map((f) => f.accn)).toEqual(['t1']);
  });
});

describe('selectFilings with a non-December year end', () => {
  const filings = [
    { accn: 'a1', form: '10-Q', reportDate: '2024-12-28', filingDate: '2025-01-31', primaryDocument: 'q.htm', items: '' },
    { accn: 'a2', form: '10-K', reportDate: '2024-09-28', filingDate: '2024-11-01', primaryDocument: 'k.htm', items: '' },
  ];
  it('falls back to period-end math when XBRL tags are absent (Apple)', () => {
    const sel = selectFilings({ filings, fiscalTags: new Map(), fiscalYearEnd: '0928' });
    expect(sel.tenQs[0]).toMatchObject({ fy: 2025, fq: 1 });
    expect(sel.tenKs[0]).toMatchObject({ fy: 2024, fq: 4 });
  });
  it("prefers the company's own XBRL fiscal tags (retailer naming)", () => {
    const sel = selectFilings({ filings, fiscalTags: new Map([['a1', { fy: 2024, fq: 1 }]]), fiscalYearEnd: '0928' });
    expect(sel.tenQs[0]).toMatchObject({ fy: 2024, fq: 1 });
  });
});

// Salesforce (year ends 31 January): the 10-K for the year ended 2026-01-31 carries the company's own dei tag
// fy 2025, between 10-Qs tagged 2026 Q3 and 2027 Q1. Taken as printed, two 10-Ks were both "2025" and the model
// saw no FY 26. A tag that names an earlier quarter than the filing before it is a tagging slip, not a naming choice.
describe('selectFilings and a fiscal tag out of step with its neighbours', () => {
  const mk = (accn, form, reportDate, filingDate) => ({ accn, form, reportDate, filingDate, primaryDocument: 'd.htm', items: '' });
  const filings = [
    mk('q3-27', '10-Q', '2026-10-31', '2026-12-03'), mk('q2-27', '10-Q', '2026-07-31', '2026-08-27'),
    mk('q1-27', '10-Q', '2026-04-30', '2026-05-28'), mk('k-26', '10-K', '2026-01-31', '2026-03-02'),
    mk('q3-26', '10-Q', '2025-10-31', '2025-12-04'), mk('q2-26', '10-Q', '2025-07-31', '2025-09-04'),
    mk('q1-26', '10-Q', '2025-04-30', '2025-05-29'), mk('k-25', '10-K', '2025-01-31', '2025-03-05'),
    mk('q3-25', '10-Q', '2024-10-31', '2024-12-04'),
  ];
  const tags = () => new Map([
    ['q3-27', { fy: 2027, fq: 3 }], ['q2-27', { fy: 2027, fq: 2 }], ['q1-27', { fy: 2027, fq: 1 }],
    ['k-26', { fy: 2025, fq: 4 }], // the slip: should be 2026
    ['q3-26', { fy: 2026, fq: 3 }], ['q2-26', { fy: 2026, fq: 2 }], ['q1-26', { fy: 2026, fq: 1 }],
    ['k-25', { fy: 2025, fq: 4 }], ['q3-25', { fy: 2025, fq: 3 }],
  ]);
  it('labels the 10-K by the quarters around it, so no two years share a label', () => {
    const sel = selectFilings({ filings, fiscalTags: tags(), fiscalYearEnd: '0131' });
    expect(sel.tenKs.map((f) => [f.reportDate, f.fy])).toEqual([['2026-01-31', 2026], ['2025-01-31', 2025]]);
    expect(sel.retagged).toEqual([{ accn: 'k-26', form: '10-K', reportDate: '2026-01-31', tagged: { fy: 2025, fq: 4 }, fy: 2026, fq: 4 }]);
  });
  it('does the same when the mis-tagged filing is the newest (only earlier filings to go by)', () => {
    const sel = selectFilings({ filings: filings.slice(3), fiscalTags: tags(), fiscalYearEnd: '0131' });
    expect(sel.tenKs[0]).toMatchObject({ reportDate: '2026-01-31', fy: 2026, fq: 4 });
  });
  it("keeps a company's own naming when its tags are in step (a retailer naming the year by its start)", () => {
    const t = tags();
    for (const v of t.values()) v.fy -= 1;
    t.set('k-26', { fy: 2025, fq: 4 });
    const sel = selectFilings({ filings, fiscalTags: t, fiscalYearEnd: '0131' });
    expect(sel.tenKs.map((f) => f.fy)).toEqual([2025, 2024]);
    expect(sel.tenQs.map((f) => f.fy)).toEqual([2026, 2026, 2026, 2025, 2025, 2025, 2024]);
    expect(sel.retagged).toEqual([]);
  });
  it('keeps the tags across a change of year end, where only one neighbour disagrees', () => {
    // Year end moved from September to December: the stub is a 10-KT (not selected), so the first new-year 10-Q is
    // two quarters after the last old-year 10-K but only one fiscal quarter later.
    const f = [
      mk('n2', '10-Q', '2016-06-30', '2016-08-01'), mk('n1', '10-Q', '2016-03-31', '2016-05-01'),
      mk('o4', '10-K', '2015-09-30', '2015-11-20'), mk('o3', '10-Q', '2015-06-30', '2015-08-01'),
    ];
    const t = new Map([['n2', { fy: 2016, fq: 2 }], ['n1', { fy: 2016, fq: 1 }], ['o4', { fy: 2015, fq: 4 }], ['o3', { fy: 2015, fq: 3 }]]);
    const sel = selectFilings({ filings: f, fiscalTags: t, fiscalYearEnd: '1231' });
    expect(sel.retagged).toEqual([]);
    expect(sel.tenQs.map((x) => `${x.fy}Q${x.fq}`)).toEqual(['2016Q2', '2016Q1', '2015Q3']);
  });

  // Nvidia (fiscal year ends late January): the 10-Qs for the periods ended 2020-04-26 and 2020-07-26 are both tagged
  // fy 2020 (they are fiscal 2021 Q1 and Q2), so each has a wrong neighbour and the two collided with the real
  // fiscal 2020 Q1 and Q2 of a year earlier; their earnings releases took the wrong label too. Period ends and tags
  // as on EDGAR.
  const run = [
    ['q1-22', '10-Q', '2021-05-02', '2021-05-26', 2022, 1], ['k-21', '10-K', '2021-01-31', '2021-02-26', 2021, 4],
    ['q3-21', '10-Q', '2020-10-25', '2020-11-18', 2021, 3],
    ['q2-21', '10-Q', '2020-07-26', '2020-08-19', 2020, 2], ['q1-21', '10-Q', '2020-04-26', '2020-05-21', 2020, 1], // the slips
    ['k-20', '10-K', '2020-01-26', '2020-02-20', 2020, 4], ['q3-20', '10-Q', '2019-10-27', '2019-11-20', 2020, 3],
    ['q2-20', '10-Q', '2019-07-28', '2019-08-15', 2020, 2], ['q1-20', '10-Q', '2019-04-28', '2019-05-16', 2020, 1],
    ['k-19', '10-K', '2019-01-27', '2019-02-21', 2019, 4],
  ];
  const runFilings = (rows = run) => rows.map(([accn, form, reportDate, filingDate]) => mk(accn, form, reportDate, filingDate));
  const runTags = (rows = run) => new Map(rows.map(([accn, , , , fy, fq]) => [accn, { fy, fq }]));
  it('relabels two mis-tagged 10-Qs in a row from the filings in step on either side, so no two quarters share a label', () => {
    const sel = selectFilings({ filings: runFilings(), fiscalTags: runTags(), fiscalYearEnd: '0131' });
    expect(sel.tenQs.map((f) => `${f.reportDate} ${f.fy}Q${f.fq}`)).toEqual([
      '2021-05-02 2022Q1', '2020-10-25 2021Q3', '2020-07-26 2021Q2', '2020-04-26 2021Q1',
      '2019-10-27 2020Q3', '2019-07-28 2020Q2', '2019-04-28 2020Q1',
    ]);
    expect(sel.tenKs.map((f) => f.fy)).toEqual([2021, 2020, 2019]);
    expect(sel.retagged).toEqual([
      { accn: 'q2-21', form: '10-Q', reportDate: '2020-07-26', tagged: { fy: 2020, fq: 2 }, fy: 2021, fq: 2 },
      { accn: 'q1-21', form: '10-Q', reportDate: '2020-04-26', tagged: { fy: 2020, fq: 1 }, fy: 2021, fq: 1 },
    ]);
  });
  it("labels those two quarters' earnings releases by the corrected quarter (the releases follow the 10-Qs)", () => {
    const filings = [...runFilings(),
      { ...mk('r2', '8-K', '', '2020-08-19'), items: '2.02,9.01' }, { ...mk('r1', '8-K', '', '2020-05-21'), items: '2.02,9.01' }];
    const sel = selectFilings({ filings, fiscalTags: runTags(), fiscalYearEnd: '0131' });
    expect(sel.releases.map((f) => `${f.filingDate} ${f.fy}Q${f.fq}`)).toEqual(['2020-08-19 2021Q2', '2020-05-21 2021Q1']);
  });
  it('leaves the first right filing after the run alone when it is the newest (its two nearest neighbours are the slips)', () => {
    const rows = run.slice(2);
    const sel = selectFilings({ filings: runFilings(rows), fiscalTags: runTags(rows), fiscalYearEnd: '0131' });
    expect(sel.tenQs.slice(0, 3).map((f) => `${f.reportDate} ${f.fy}Q${f.fq}`))
      .toEqual(['2020-10-25 2021Q3', '2020-07-26 2021Q2', '2020-04-26 2021Q1']);
  });
  it('keeps a run with nothing in step after it: a change of naming or of year end looks like that', () => {
    const rows = run.slice(3);
    const sel = selectFilings({ filings: runFilings(rows), fiscalTags: runTags(rows), fiscalYearEnd: '0131' });
    expect(sel.retagged).toEqual([]);
  });
  it('keeps a full year of filings in step with each other: four in a row is a naming, not a slip', () => {
    const rows = [['q2-22', '10-Q', '2021-08-01', '2021-08-20', 2022, 2],
      ...run.map((r) => (['k-21', 'q3-21'].includes(r[0]) ? [...r.slice(0, 4), 2020, r[5]] : r))];
    const sel = selectFilings({ filings: runFilings(rows), fiscalTags: runTags(rows), fiscalYearEnd: '0131' });
    expect(sel.retagged).toEqual([]);
  });

  // W. R. Berkley (December year end): five of the six filings from the 2021 10-K to the 2023 Q1 10-Q carry a wrong
  // fy, by one year or by two, and the one right tag among them (2022 Q3) sits between wrong ones. Taken by its
  // nearest neighbours that right filing was relabelled 2021 Q3 and fiscal 2022 vanished. A stretch whose tags are
  // out of step with each other cannot be a naming, so the years in step on both sides decide. Tags as on EDGAR.
  const mixed = [
    ['q1-24', '10-Q', '2024-03-31', 2024, 1], ['k-23', '10-K', '2023-12-31', 2023, 4], ['q3-23', '10-Q', '2023-09-30', 2023, 3],
    ['q2-23', '10-Q', '2023-06-30', 2023, 2],
    ['q1-23', '10-Q', '2023-03-31', 2022, 1], ['k-22', '10-K', '2022-12-31', 2020, 4], ['q3-22', '10-Q', '2022-09-30', 2022, 3],
    ['q2-22', '10-Q', '2022-06-30', 2021, 2], ['q1-22', '10-Q', '2022-03-31', 2021, 1], ['k-21', '10-K', '2021-12-31', 2020, 4],
    ['q3-21', '10-Q', '2021-09-30', 2021, 3], ['q2-21', '10-Q', '2021-06-30', 2021, 2], ['q1-21', '10-Q', '2021-03-31', 2021, 1],
    ['k-20', '10-K', '2020-12-31', 2020, 4], ['q3-20', '10-Q', '2020-09-30', 2020, 3],
  ];
  it('relabels a longer stretch of tags out of step with each other from the years in step on both sides, and keeps the right tag inside it', () => {
    const f = mixed.map(([accn, form, reportDate]) => mk(accn, form, reportDate, reportDate));
    const t = new Map(mixed.map(([accn, , , fy, fq]) => [accn, { fy, fq }]));
    const sel = selectFilings({ filings: f, fiscalTags: t, fiscalYearEnd: '1231' });
    expect(sel.tenKs.map((x) => `${x.reportDate} ${x.fy}`)).toEqual(['2023-12-31 2023', '2022-12-31 2022', '2021-12-31 2021', '2020-12-31 2020']);
    expect(sel.tenQs.map((x) => `${x.fy}Q${x.fq}`)).toEqual([
      '2024Q1', '2023Q3', '2023Q2', '2023Q1', '2022Q3', '2022Q2', '2022Q1', '2021Q3', '2021Q2', '2021Q1', '2020Q3']);
    expect(sel.retagged.map((r) => r.accn)).toEqual(['q1-23', 'k-22', 'q2-22', 'q1-22', 'k-21']);
  });
});

// Graco files no earnings 8-K for its first three quarters: the release is Exhibit 99 of the 10-Q itself, so 30 of
// 40 quarters had no release. A 10-Q's or 10-K's Exhibit 99 is taken as the quarter's release only when it reads
// like one, because the same exhibit number also carries other things (an oil company's reserve report).
describe('looksLikeEarningsRelease', () => {
  it('takes a release that reports the results of a quarter or a year', () => {
    expect(looksLikeEarningsRelease('| Exhibit 99.1 | GRACO INC. |\n\nFOR IMMEDIATE RELEASE\n\nGraco Reports Third Quarter Results\n')).toBe(true);
    expect(looksLikeEarningsRelease('Acme Announces Record Earnings for Fiscal Year 2025\n')).toBe(true);
  });
  it('leaves other exhibits alone, and a mention far below the opening does not count', () => {
    expect(looksLikeEarningsRelease('Exhibit 99.1\n\nReport of independent petroleum engineers\n\nEstimates of proved reserves as of December 31\n')).toBe(false);
    expect(looksLikeEarningsRelease('Exhibit 99\n\nMine safety disclosures\n' + 'x'.repeat(4000) + '\nthird quarter results\n')).toBe(false);
  });
});

describe('parsers', () => {
  it('flattens EDGAR column arrays into rows', () => {
    const rows = rowsFromColumns({
      accessionNumber: ['x'], form: ['8-K'], filingDate: ['2025-01-01'], reportDate: [''], primaryDocument: ['d.htm'], items: ['2.02'],
    });
    expect(rows).toEqual([{ accn: 'x', form: '8-K', filingDate: '2025-01-01', reportDate: '', primaryDocument: 'd.htm', items: '2.02' }]);
  });
  it('reads fy/fp per accession from the dei concept, first entry wins', () => {
    const tags = parseFiscalTags({ units: { shares: [
      { accn: 'a', fy: 2025, fp: 'Q1' }, { accn: 'a', fy: 2025, fp: 'Q1' },
      { accn: 'b', fy: 2024, fp: 'FY' }, { accn: 'c', fy: 2024, fp: 'H1' },
    ] } });
    expect([...tags]).toEqual([['a', { fy: 2025, fq: 1 }], ['b', { fy: 2024, fq: 4 }]]);
  });
  it('lists EX-99 exhibits from a filing index page with absolute URLs', () => {
    const html = `<table class="tableFile" summary="Document Format Files">
      <tr><th>Seq</th><th>Description</th><th>Document</th><th>Type</th><th>Size</th></tr>
      <tr><td>1</td><td>8-K</td><td><a href="/ix?doc=/Archives/edgar/data/1/000/k.htm">k.htm</a></td><td>8-K</td><td>1</td></tr>
      <tr><td>2</td><td>PRESS RELEASE</td><td><a href="/Archives/edgar/data/1/000/ex991.htm">ex991.htm</a></td><td>EX-99.1</td><td>1</td></tr>
      <tr><td>3</td><td>INVESTOR PRESENTATION</td><td><a href="/Archives/edgar/data/1/000/ex992.pdf">ex992.pdf</a></td><td>EX-99.2</td><td>1</td></tr>
    </table>`;
    expect(parseExhibitIndex(html)).toEqual([
      { type: 'EX-99.1', description: 'PRESS RELEASE', url: 'https://www.sec.gov/Archives/edgar/data/1/000/ex991.htm' },
      { type: 'EX-99.2', description: 'INVESTOR PRESENTATION', url: 'https://www.sec.gov/Archives/edgar/data/1/000/ex992.pdf' },
    ]);
  });
  it('separates press releases from decks', () => {
    expect(classifyExhibit({ type: 'EX-99.1', description: 'Press release', url: 'https://x/ex991.htm' })).toBe('release');
    expect(classifyExhibit({ type: 'EX-99.2', description: 'Investor Presentation', url: 'https://x/ex992.htm' })).toBe('deck');
    expect(classifyExhibit({ type: 'EX-99.2', description: '', url: 'https://x/slides.pdf' })).toBe('deck');
  });
  it('builds an Archives URL without dashes or CIK padding', () => {
    expect(filingUrl('0001318605', { accn: '0001628280-25-000001', primaryDocument: 'k.htm' }))
      .toBe('https://www.sec.gov/Archives/edgar/data/1318605/000162828025000001/k.htm');
  });
});

describe('selectProxies', () => {
  const k = (fy, filingDate) => ({ fy, filingDate });
  const p = (filingDate) => ({ form: 'DEF 14A', filingDate });
  const tenKs = [k(2025, '2026-02-10'), k(2024, '2025-02-10'), k(2023, '2024-02-10')];

  it('pairs each 10-K with the annual proxy that follows it, so the pay tables match that fiscal year', () => {
    const r = selectProxies([p('2025-04-01'), p('2024-04-02'), { form: 'DEFA14A', filingDate: '2025-04-03' }], tenKs);
    expect(r.map((x) => x.proxy?.filingDate)).toEqual([undefined, '2025-04-01', '2024-04-02']);
  });

  it('skips a later special-meeting proxy in the same year (annual proxies only)', () => {
    const r = selectProxies([p('2025-04-01'), p('2025-10-15')], tenKs);
    expect(r[1].proxy.filingDate).toBe('2025-04-01');
    expect(r[0].proxy).toBeNull();
  });

  it('accepts a proxy filed shortly before its 10-K', () => {
    expect(selectProxies([p('2025-02-01')], tenKs)[1].proxy.filingDate).toBe('2025-02-01');
  });
});

// SEC comment letters (UPLOAD) and the company's answers (CORRESP) show what the SEC challenged in the accounting and
// disclosure: part of the book's reading stack (R-063). Collected for the same fiscal years as the 10-Ks.
describe('selectFilings: SEC correspondence', () => {
  const filings = decemberCompany();
  let n = 900;
  const add = (form, filingDate, primaryDocument = 'filename1.pdf') =>
    filings.push({ accn: `0000000000-00-${++n}`, form, reportDate: '', filingDate, primaryDocument, items: '' });
  add('UPLOAD', '2015-11-02');                 // before FY2016, the oldest 10-K year: not collected
  add('UPLOAD', '2016-03-01');
  add('CORRESP', '2016-03-20', 'filename1.htm');
  add('UPLOAD', '2023-07-10');
  add('CORRESP', '2023-08-01', 'filename1.htm');
  add('LETTER', '2023-09-01');                 // not a comment-letter form
  const sel = selectFilings({ filings, fiscalTags: new Map(), fiscalYearEnd: '1231' });

  it('takes every UPLOAD and CORRESP filing from the start of the oldest 10-K year, newest first', () => {
    expect(sel.correspondence.map((f) => [f.form, f.filingDate])).toEqual([
      ['CORRESP', '2023-08-01'], ['UPLOAD', '2023-07-10'], ['CORRESP', '2016-03-20'], ['UPLOAD', '2016-03-01'],
    ]);
  });
  it('is empty, not missing, for a company with no periodic filings', () => {
    expect(selectFilings({ filings: [], fiscalTags: new Map(), fiscalYearEnd: '1231' }).correspondence).toEqual([]);
  });
});
