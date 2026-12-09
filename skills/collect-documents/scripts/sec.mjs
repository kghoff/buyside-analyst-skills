// SEC EDGAR: ticker→CIK, filing history, fiscal tags, filing selection, 8-K exhibits.

import * as cheerio from 'cheerio';
import { secFetch } from './http.mjs';
import {
  fyeMonthOf, fiscalFromPeriodEnd, quarterKey, windowQuarters, quarterForRelease, addDays, daysBetween,
} from './fiscal.mjs';

const ANNUALS = 10;
const QUARTERS = 12;
const pad = (cik) => String(cik).padStart(10, '0');

export async function resolveCik(ticker) {
  const data = await (await secFetch('https://www.sec.gov/files/company_tickers.json')).json();
  const t = ticker.toUpperCase().replace('.', '-'); // SEC spells BRK.B as BRK-B
  const hit = Object.values(data).find((c) => c.ticker === t);
  return hit ? { cik: pad(hit.cik_str), name: hit.title } : null;
}

// EDGAR returns filings as parallel arrays; turn them into row objects.
export function rowsFromColumns(cols) {
  return cols.accessionNumber.map((accn, i) => ({
    accn,
    form: cols.form[i],
    filingDate: cols.filingDate[i],
    reportDate: cols.reportDate[i],
    primaryDocument: cols.primaryDocument[i],
    items: cols.items?.[i] || '',
  }));
}

export async function fetchSubmissions(cik, sinceDate) {
  const sub = await (await secFetch(`https://data.sec.gov/submissions/CIK${pad(cik)}.json`)).json();
  const filings = rowsFromColumns(sub.filings.recent);
  // Busy filers (lots of Form 4s) push older 10-Ks into paginated files.
  for (const page of sub.filings.files || []) {
    if (page.filingTo < sinceDate) continue;
    const cols = await (await secFetch(`https://data.sec.gov/submissions/${page.name}`)).json();
    filings.push(...rowsFromColumns(cols));
  }
  return { name: sub.name, fiscalYearEnd: sub.fiscalYearEnd, filings };
}

// The company's own fy/fp per accession, from a dei tag on every 10-K/10-Q cover.
export function parseFiscalTags(concept) {
  const map = new Map();
  for (const rows of Object.values(concept.units || {})) {
    for (const r of rows) {
      const fq = r.fp === 'FY' ? 4 : Number(String(r.fp).replace('Q', ''));
      if (r.accn && r.fy && fq >= 1 && fq <= 4 && !map.has(r.accn)) map.set(r.accn, { fy: r.fy, fq });
    }
  }
  return map;
}

export async function fetchFiscalTags(cik) {
  try {
    const url = `https://data.sec.gov/api/xbrl/companyconcept/CIK${pad(cik)}/dei/EntityCommonStockSharesOutstanding.json`;
    return parseFiscalTags(await (await secFetch(url)).json());
  } catch {
    return new Map(); // selectFilings falls back to period-end math
  }
}

function uniqBy(list, keyFn) {
  const seen = new Set();
  return list.filter((x) => (seen.has(keyFn(x)) ? false : seen.add(keyFn(x))));
}

// A company's own tag can be a slip: one 10-K tagged with last year's fy between 10-Qs that are tagged right gives
// two years the same label and leaves the real year missing. The tags name consecutive quarters, so each filing's two
// nearest tagged neighbours say which quarter it should be (their quarter plus the quarters between the period ends).
// When both say the same quarter and the tag says another, the neighbours win. One disagreeing neighbour changes
// nothing (a change of year end looks like that), and the company's naming (year by its start or its end) is kept.
// The slip can also be a run: two 10-Qs in a row tagged with last year's fy claim quarters that the 10-Qs of a year
// earlier already hold, and each has a wrong neighbour. So filings are compared by their step: the tagged quarter
// less the quarters elapsed since the oldest period end, the same number for every filing in step. A run of up to
// three filings (under a year) between two filings that share a step takes that step; four or more in step with each
// other are a naming, and a run with nothing in step after it is left alone. Last, the newest or oldest filing alone
// against the two next to it, as before. Before any of that: a stretch of up to eight filings whose steps differ from
// each other (so it is no naming), between two stretches of four or more in step that share a step, takes that step;
// taken by nearest neighbours instead, a right tag between wrong ones was made wrong.
export function outOfStepTags(periodic, fiscalTags) {
  const rank = (t) => t.fy * 4 + t.fq;
  const tagged = uniqBy(periodic.filter((f) => fiscalTags.has(f.accn)), (f) => f.reportDate)
    .sort((a, b) => a.reportDate.localeCompare(b.reportDate));
  const n = tagged.length;
  const elapsed = (f) => Math.round(daysBetween(tagged[0].reportDate, f.reportDate) / 91.3);
  const steps = tagged.map((f) => rank(f) - elapsed(f));
  const quarterAt = (k, step) => {
    const r = step + elapsed(tagged[k]);
    return { fy: Math.floor((r - 1) / 4), fq: ((r - 1) % 4) + 1 };
  };
  const setStep = (from, to, step) => {
    for (let k = from; k < to; k++) if (tagged[k].form === '10-K' && quarterAt(k, step).fq !== 4) return; // a 10-K is always the fourth quarter
    steps.fill(step, from, to);
  };
  const settled = [];
  for (let i = 0; i < n;) {
    let j = i;
    while (j < n && steps[j] === steps[i]) j++;
    if (j - i >= 4) settled.push([i, j]);
    i = j;
  }
  for (let k = 0; k + 1 < settled.length; k++) {
    const from = settled[k][1], to = settled[k + 1][0];
    if (steps[from - 1] === steps[to] && to - from <= 8 && new Set(steps.slice(from, to)).size > 1) setStep(from, to, steps[to]);
  }
  for (let len = 1; len < 4; len++) {
    for (let i = 1; i + len < n; i++) {
      if (steps[i] !== steps[i - 1] && steps[i + len] === steps[i - 1]) setStep(i, i + len, steps[i - 1]);
    }
  }
  if (n >= 3 && steps[n - 1] !== steps[n - 2] && steps[n - 2] === steps[n - 3]) setStep(n - 1, n, steps[n - 2]);
  if (n >= 3 && steps[0] !== steps[1] && steps[1] === steps[2]) setStep(0, 1, steps[1]);
  const fixes = new Map();
  tagged.forEach((f, k) => {
    if (steps[k] !== rank(f) - elapsed(f)) fixes.set(f.reportDate, quarterAt(k, steps[k]));
  });
  return fixes;
}

export function selectFilings({ filings, fiscalTags, fiscalYearEnd }) {
  const fyeMonth = fyeMonthOf(fiscalYearEnd);
  const TRANSITION_OR_AMENDED = new Set(['10-K/A', '10-Q/A', '10-KT', '10-QT', '10-KT/A', '10-QT/A']);
  const periodic = filings
    .filter((f) => (f.form === '10-K' || f.form === '10-Q') && f.reportDate)
    .map((f) => {
      const tag = fiscalTags.get(f.accn) || fiscalFromPeriodEnd(f.reportDate, fyeMonth);
      return { ...f, fy: tag.fy, fq: f.form === '10-K' ? 4 : tag.fq };
    })
    .sort((a, b) => b.reportDate.localeCompare(a.reportDate));
  const fixes = outOfStepTags(periodic, fiscalTags);
  const retagged = [];
  for (const f of periodic) {
    const fix = fiscalTags.has(f.accn) && fixes.get(f.reportDate);
    if (!fix) continue;
    retagged.push({ accn: f.accn, form: f.form, reportDate: f.reportDate, tagged: { fy: f.fy, fq: f.fq }, ...fix });
    Object.assign(f, fix);
  }
  const skippedFrom = (since) => filings.filter((f) => TRANSITION_OR_AMENDED.has(f.form) && f.filingDate >= since);
  if (periodic.length === 0) return { tenKs: [], tenQs: [], proxies: [], releases: [], regFd: [], news: [], window: [], releaseWindow: [], skipped: [], correspondence: [], retagged: [] };

  const latest = periodic[0];
  const periods = periodic.map((f) => ({ end: f.reportDate, fy: f.fy, fq: f.fq }));
  const is8K = (f, item) => f.form === '8-K' && new RegExp(`\\b${item.replace('.', '\\.')}\\b`).test(f.items);

  const mapped = filings
    .filter((f) => is8K(f, '2.02'))
    .map((f) => ({ ...f, ...quarterForRelease(f.filingDate, periods) }))
    .filter((f) => f.fy);
  // Anchor on the later of the newest periodic filing and the newest release,
  // so a quarter whose earnings are out (10-Q not yet filed) is included.
  const rank = (q) => q.fy * 4 + q.fq;
  const anchor = mapped.reduce((a, r) => (rank(r) > rank(a) ? r : a), latest);
  const window = windowQuarters(anchor, QUARTERS);

  const cutoff = addDays(latest.reportDate, -3 * 365);
  const regFd = filings
    .filter((f) => is8K(f, '7.01') && !is8K(f, '2.02') && f.filingDate >= cutoff)
    .sort((a, b) => b.filingDate.localeCompare(a.filingDate));
  // The company's other news: every 8-K of the same 3 years but the earnings ones (a payer or FDA decision, a
  // management change, a deal, a Reg FD release), dated to the fiscal quarter it follows so a targeted run can ask
  // for the last quarters. Being informed on a name means every release, not only the earnings ones.
  const news = filings
    .filter((f) => f.form === '8-K' && !is8K(f, '2.02') && f.filingDate >= cutoff)
    .map((f) => ({ ...f, ...(quarterForRelease(f.filingDate, periods) || {}) }))
    .sort((a, b) => b.filingDate.localeCompare(a.filingDate));

  // Dedupe on period end, not the XBRL fiscal label, so a mis-tagged fy can't drop a real filing.
  const tenKs = uniqBy(periodic.filter((f) => f.form === '10-K'), (f) => f.reportDate).slice(0, ANNUALS);
  // 10-Qs cover the same fiscal years as the 10-Ks (plus the current year), so
  // model-historicals can build 10 years of quarters (Q4 comes from the 10-K).
  const oldestFy = tenKs.length ? tenKs[tenKs.length - 1].fy : latest.fy;
  const tenQs = uniqBy(periodic.filter((f) => f.form === '10-Q' && f.fy >= oldestFy), (f) => f.reportDate);
  const skipped = skippedFrom(tenKs.length ? tenKs[tenKs.length - 1].reportDate : '');
  // Earnings releases cover the same fiscal years as the 10-Qs (house default): /model-kpis needs every
  // year's reconciliations and /model-price-history every quarter's release date. Transcripts and decks keep `window`.
  const releaseWindow = windowQuarters(anchor, Math.max(QUARTERS, rank(anchor) - (oldestFy * 4 + 1) + 1));
  const inReleaseWindow = new Set(releaseWindow.map(quarterKey));
  const releases = mapped
    .filter((f) => inReleaseWindow.has(quarterKey(f)))
    .sort((a, b) => b.filingDate.localeCompare(a.filingDate));

  return {
    tenKs, tenQs, proxies: selectProxies(filings, tenKs), releases, regFd, news, window, releaseWindow, skipped,
    correspondence: selectCorrespondence(filings, tenKs.length ? tenKs[tenKs.length - 1] : latest),
    retagged,
  };
}

// SEC comment letters (UPLOAD) and the company's responses (CORRESP), filed from the start of the oldest 10-K's
// fiscal year (the same years as the 10-Ks), newest first. EDGAR releases them 20+ business days after the review closes.
export function selectCorrespondence(filings, oldestTenK) {
  const from = addDays(oldestTenK.reportDate, -365);
  return filings
    .filter((f) => (f.form === 'UPLOAD' || f.form === 'CORRESP') && f.filingDate >= from && f.primaryDocument)
    .sort((a, b) => b.filingDate.localeCompare(a.filingDate) || a.accn.localeCompare(b.accn));
}

// The annual proxy (DEF 14A) for each 10-K: the first one filed from a month before
// that 10-K up to a month before the next. Later DEF 14As in the same span are
// special-meeting proxies (annual proxies only). proxy is null when not filed yet.
export function selectProxies(filings, tenKs) {
  const proxies = filings.filter((f) => f.form === 'DEF 14A').sort((a, b) => a.filingDate.localeCompare(b.filingDate));
  return tenKs.map((k, i) => {
    const from = addDays(k.filingDate, -30);
    const to = i > 0 ? addDays(tenKs[i - 1].filingDate, -30) : '9999';
    return { tenK: k, proxy: proxies.find((p) => p.filingDate >= from && p.filingDate < to) || null };
  });
}

export function filingUrl(cik, f) {
  return `https://www.sec.gov/Archives/edgar/data/${Number(cik)}/${f.accn.replace(/-/g, '')}/${f.primaryDocument}`;
}

export function parseExhibitIndex(html) {
  const $ = cheerio.load(html);
  const out = [];
  $('table.tableFile').first().find('tr').each((_, tr) => {
    const td = $(tr).find('td');
    if (td.length < 4) return;
    const type = $(td[3]).text().trim().toUpperCase();
    const href = $(td[2]).find('a').attr('href');
    if (!href || !type.startsWith('EX-99')) return;
    out.push({
      type,
      description: $(td[1]).text().trim(),
      url: new URL(href.replace(/^\/ix\?doc=/, ''), 'https://www.sec.gov').href,
    });
  });
  return out;
}

export async function fetchExhibits(cik, accn) {
  const url = `https://www.sec.gov/Archives/edgar/data/${Number(cik)}/${accn.replace(/-/g, '')}/${accn}-index.htm`;
  return parseExhibitIndex(await (await secFetch(url)).text());
}

// A news 8-K's file name: date, ticker, its items (9.01 is only the exhibit list) and the exhibit, if any. Never
// "<FY> Q<n> ... release", so the print counter, model-update and model-earnings-after never take it for earnings.
export function newsLabel(f, ticker, ex) {
  const items = String(f.items || '').split(',').map((x) => x.trim()).filter((x) => x && x !== '9.01').join(' ');
  return `${f.filingDate} ${ticker} 8-K ${items}${ex ? ` ${ex.type}` : ''}`;
}

// Is this Exhibit 99 of a 10-Q or 10-K the quarter's earnings release? Some companies file no earnings 8-K and
// attach the release to the periodic report. Its opening names the results of a quarter or a year; other things
// filed under the same exhibit number (a reserve report, mine safety) do not.
const RESULTS_RE = /(quarter|year)[^\n|]{0,60}(results|earnings)|(results|earnings)[^\n|]{0,60}(quarter|year)/i;
export function looksLikeEarningsRelease(md) {
  return RESULTS_RE.test(String(md).slice(0, 3000));
}

const DECK_RE = /presentation|slides|deck|investor\s*day/i;

export function classifyExhibit(ex) {
  const name = ex.url.split('/').pop();
  return DECK_RE.test(ex.description) || DECK_RE.test(name) || /\.pdf$/i.test(name) ? 'deck' : 'release';
}
