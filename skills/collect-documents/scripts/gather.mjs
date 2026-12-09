#!/usr/bin/env node
// /collect-documents entry point. Pulls SEC filings, earnings 8-K exhibits and Alpha
// Vantage transcripts for one ticker into <out>/<TICKER>/, tracked in
// _manifest.json. Usage: node gather.mjs TICKER [--out DIR] [--base] [--only KINDS --quarters Q]
// --only (calls, 10-Q, 10-K, releases) fetches just those documents for the --quarters asked (default last2):
// the targeted fetch other skills use for a peer's call or filing (see SKILL.md "Targeted fetch").
// --base fetches only what the base model needs (10-Ks, 10-Qs, earnings releases), as Markdown with no PDF copy:
// /financial-model's lean run. It needs no Chrome and no Alpha Vantage key; a later full run adds the rest.

import { mkdir, writeFile, mkdtemp, rm } from 'node:fs/promises';
import { execFile } from 'node:child_process';
import { promisify } from 'node:util';
import { tmpdir } from 'node:os';
import { join, resolve, dirname, basename } from 'node:path';
import { parseArgs } from 'node:util';
import { secFetch } from './http.mjs';
import { researchDir } from '../../../lib/settings.mjs';
import {
  resolveCik, fetchSubmissions, fetchFiscalTags, selectFilings, fetchExhibits, classifyExhibit, filingUrl, newsLabel, looksLikeEarningsRelease,
} from './sec.mjs';
import { cleanEdgarHtml, convertToMarkdown, plainTextToMarkdown } from './convert.mjs';
import {
  loadManifest, saveManifest, setItem, isDone, visibleItems, createClaimer, syncPlaceholder, safeName as safe,
} from './manifest.mjs';
import { shortLabel, quarterKey } from './fiscal.mjs';
import { relabel } from './relabel.mjs';
import { parseOnly, parseQuarters, filterSelection, requestedIds, localStatus, baseSelection, doneFor, mdOnlyOk, indexDoneFor, releaseGapReason } from './only.mjs';

const CATEGORIES = ['10-Ks', '10-Qs', 'Earnings Calls', 'Press Releases', 'Investor Decks', 'Investor Events', 'Segment Recasts', 'Proxy Statements', 'SEC Correspondence', 'Sellside Research', 'News Releases'];

function fail(msg) {
  process.stderr.write(`gather: ${msg}\n`);
  process.exit(1);
}

const BASE_CATEGORIES = ['10-Ks', '10-Qs', 'Press Releases'];
const { positionals, values } = parseArgs({ allowPositionals: true, options: { out: { type: 'string' }, only: { type: 'string' }, quarters: { type: 'string' }, base: { type: 'boolean' } } });
const ticker = (positionals[0] || '').toUpperCase();
if (!ticker) fail('usage: node gather.mjs TICKER [--out DIR] [--base] [--only KINDS --quarters Q]');
const targeted = values.only !== undefined || values.quarters !== undefined;
const baseRun = values.base === true;
if (baseRun && targeted) fail('--base cannot be combined with --only / --quarters');
if (targeted && values.only === undefined) fail('--quarters needs --only (calls, 10-Q, 10-K, releases)');
const dir = resolve(values.out || researchDir(), ticker);

try {
  await main();
} catch (e) {
  fail(e?.message ?? String(e));
}

async function main() {
  const company = await resolveCik(ticker);
  if (!company) fail(`unknown ticker "${ticker}": not in SEC company_tickers.json`);
  const since = new Date(Date.now() - 11 * 365.25 * 86_400_000).toISOString().slice(0, 10);
  const sub = await fetchSubmissions(company.cik, since);
  const fiscalTags = await fetchFiscalTags(company.cik);
  let sel = selectFilings({ filings: sub.filings, fiscalTags, fiscalYearEnd: sub.fiscalYearEnd });
  if (sel.tenKs.length === 0) fail(`no 10-K filings for ${ticker} (foreign filers on 20-F are not supported)`);
  for (const r of sel.retagged || []) {
    process.stderr.write(`gather: NOTE ${r.form} for the period ended ${r.reportDate} is tagged ${r.tagged.fy} Q${r.tagged.fq} by the company, out of step with the filings around it; labelled ${r.fy} Q${r.fq}\n`);
  }
  if (targeted) sel = filterSelection(sel, parseOnly(values.only), parseQuarters(values.quarters, sel));
  if (baseRun) sel = baseSelection(sel);

  for (const c of baseRun ? BASE_CATEGORIES : CATEGORIES) await mkdir(join(dir, c), { recursive: true });
  relabel(dir); // folders gathered before year-first names
  const manifest = loadManifest(dir);
  Object.assign(manifest, { ticker, cik: company.cik, company: sub.name, fiscalYearEnd: sub.fiscalYearEnd });
  if (fiscalTags.size === 0) {
    const warning = 'no XBRL fiscal tags; quarter labels use period-end math (check labels)';
    process.stderr.write(`gather: WARNING ${warning}\n`);
    manifest.note = warning;
  }
  const tmp = await mkdtemp(join(tmpdir(), 'gather-'));
  const stats = { fetched: 0, skipped: 0 };
  const claim = createClaimer(manifest.items);
  const wanted = targeted ? requestedIds(sel) : [];
  const before = localStatus(manifest, dir, wanted);

  const mdOk = mdOnlyOk({ baseRun, targeted });   // who takes a base run's Markdown-only item as done
  const done = doneFor(mdOk, (e) => isDone(dir, e));

  // Run one item unless already complete (default: found with files on disk).
  // Errors become 'missing' and the run continues.
  async function step(id, entry, work, isComplete = done) {
    if (isComplete(manifest.items[id])) { stats.skipped++; return manifest.items[id]; }
    stats.fetched++;
    let result;
    try {
      result = await work();
    } catch (e) {
      result = { status: 'missing', files: [], reason: e.message };
    }
    setItem(manifest, id, { ...entry, by: 'script', ...result });
    saveManifest(dir, manifest);
    return manifest.items[id];
  }

  // Markdown copies live in a `_md/` subfolder so each category folder shows PDFs first. makeHtml gets the render
  // module, so nothing from render.mjs (Chrome) is touched on a base run.
  async function writeMdAndPdf(base, md, makeHtml) {
    const mdPath = join(dirname(base), '_md', `${basename(base)}.md`);
    await mkdir(join(dir, dirname(mdPath)), { recursive: true });
    await writeFile(join(dir, mdPath), md);
    if (baseRun) return { status: 'found', files: [mdPath], mdOnly: true };
    const render = await import('./render.mjs');
    const htmlPath = join(tmp, 'doc.html');
    await writeFile(htmlPath, makeHtml(render));
    try {
      await render.renderHtmlToPdf(htmlPath, join(dir, `${base}.pdf`));
    } catch (e) {
      return { status: 'missing', files: [mdPath], reason: `PDF render failed: ${e.message}` };
    }
    return { status: 'found', files: [mdPath, `${base}.pdf`] };
  }

  // textCopy (SEC letters): a PDF's text layer becomes its Markdown copy (letters are text; decks are not, so decks
  // keep no copy here and go through slides.mjs), and a plain-text filing is kept as text, not run through HTML.
  async function saveSecDocument(url, category, label, { textCopy = false } = {}) {
    const base = join(category, safe(label));
    const res = await secFetch(url);
    if (/\.pdf$/i.test(url)) {
      await writeFile(join(dir, `${base}.pdf`), Buffer.from(await res.arrayBuffer()));
      if (textCopy) {
        let text = '';
        try {
          // -enc UTF-8: Git for Windows' own pdftotext (xpdf, ahead of Poppler in Git Bash) writes Latin-1 otherwise
          text = (await promisify(execFile)('pdftotext', ['-enc', 'UTF-8', '-layout', join(dir, `${base}.pdf`), '-'], { maxBuffer: 64 << 20 })).stdout;
        } catch { /* no poppler or a broken PDF: keep the PDF alone */ }
        const md = plainTextToMarkdown(text);
        if (md) {
          const mdPath = join(category, '_md', `${safe(label)}.md`);
          await mkdir(join(dir, category, '_md'), { recursive: true });
          await writeFile(join(dir, mdPath), `<!-- source: ${url} -->\n\n${md}\n`);
          return { status: 'found', files: [mdPath, `${base}.pdf`] };
        }
        return { status: 'found', files: [`${base}.pdf`], note: 'PDF has no text layer (or pdftotext is missing); no Markdown copy' };
      }
      return { status: 'found', files: [`${base}.pdf`], note: 'original is a PDF; no Markdown copy' };
    }
    if (textCopy && /\.txt$/i.test(url)) {
      const md = plainTextToMarkdown(await res.text());
      return writeMdAndPdf(base, `<!-- source: ${url} -->\n\n${md}\n`, (r) => r.markdownToHtmlDoc(label, md));
    }
    const html = await res.text();
    const md = `<!-- source: ${url} -->\n\n${convertToMarkdown(cleanEdgarHtml(html))}\n`;
    return writeMdAndPdf(base, md, (r) => r.withBaseHref(html, url));
  }

  async function saveFiling(id, category, label, url, opts) {
    const final = claim(category, label, id, id);
    await step(id, { category, label: final, url }, () => saveSecDocument(url, category, final, opts));
  }

  // 8-K exhibits: earnings press releases + decks (2.02), and the company's other news (every other 8-K: its
  // releases into News Releases, its decks into Investor Decks, the 8-K itself when it has no EX-99). The index
  // entry lists its exhibit ids; it reruns until every one of them is done
  // (done exhibits still skip individually). Returns the categories saved.
  async function save8kExhibits(f, labelFor, keep, { prefix = '8k', releaseCategory = 'Press Releases', bare = null, check = null } = {}) {
    const id = `${prefix}:${f.accn}`;
    const indexDone = indexDoneFor(mdOk, done, manifest.items);
    const idx = await step(id, { category: '_index', label: `8-K ${f.accn}`, url: filingUrl(company.cik, f) }, async () => {
      const all = await fetchExhibits(company.cik, f.accn);
      const exhibits = all.filter((ex) => keep(classifyExhibit(ex)));
      // a base run's index is not the whole 8-K: a full run reads it again (indexDoneFor)
      const partial = baseRun ? { mdOnly: true, leftOut: all.length - exhibits.length } : {};
      const children = [];
      let allFound = true;
      for (const ex of exhibits) {
        const kind = classifyExhibit(ex);
        if (check && kind !== 'deck' && !(await check(ex))) continue;
        const category = kind === 'deck' ? 'Investor Decks' : releaseCategory;
        const docFilename = ex.url.split('/').pop();
        const exId = `ex:${f.accn}:${docFilename}`;
        const label = claim(category, labelFor(kind, ex), exId, docFilename);
        children.push(exId);
        const item = await step(exId, { category, label, url: ex.url }, () => saveSecDocument(ex.url, category, label));
        if (item.status !== 'found') allFound = false;
      }
      if (bare && exhibits.length === 0) {   // no press release attached: the 8-K's own text is the news
        const docId = `doc:${f.accn}`;
        const label = claim(releaseCategory, bare, docId, f.primaryDocument || f.accn);
        children.push(docId);
        const item = await step(docId, { category: releaseCategory, label, url: filingUrl(company.cik, f) },
          () => saveSecDocument(filingUrl(company.cik, f), releaseCategory, label));
        if (item.status !== 'found') allFound = false;
      }
      return allFound
        ? { status: 'found', files: [], children, note: `${exhibits.length} exhibits`, ...partial }
        : { status: 'missing', files: [], children, reason: 'one or more exhibits failed' };
    }, indexDone);
    if (!Array.isArray(idx.children)) return null; // index fetch failed; the 8-K itself is the gap
    return new Set(idx.children.map((c) => manifest.items[c]?.category));
  }

  try {
    // 1. Annual and quarterly reports (ids keyed on period end; labels stay fiscal)
    for (const f of sel.tenKs) {
      await saveFiling(`10-K:${f.reportDate}`, '10-Ks', `${ticker} ${f.fy} 10-K`, filingUrl(company.cik, f));
    }
    for (const f of sel.tenQs) {
      await saveFiling(`10-Q:${f.reportDate}`, '10-Qs', `${ticker} ${shortLabel(f)} 10-Q`, filingUrl(company.cik, f));
    }

    // Annual proxies (DEF 14A), one per 10-K, labeled with the fiscal year they report on
    for (const { tenK, proxy } of sel.proxies) {
      const id = `proxy:${tenK.reportDate}`;
      if (proxy) {
        await saveFiling(id, 'Proxy Statements', `${ticker} ${tenK.fy} proxy filed ${proxy.filingDate}`, filingUrl(company.cik, proxy));
      } else {
        syncPlaceholder(manifest, dir, id, false, {
          category: 'Proxy Statements', label: `${ticker} ${tenK.fy} proxy`,
          reason: 'no DEF 14A on EDGAR after this 10-K yet (annual proxies usually follow the 10-K within 4 months)',
        });
      }
    }
    // SEC correspondence: the SEC's comment letters (UPLOAD) and the company's responses (CORRESP), same years as the 10-Ks
    for (const f of sel.correspondence) {
      const kind = f.form === 'UPLOAD' ? 'SEC comment letter' : 'company response';
      await saveFiling(`corresp:${f.accn}`, 'SEC Correspondence', `${f.filingDate} ${ticker} ${kind}`,
        filingUrl(company.cik, f), { textCopy: true });
    }
    saveManifest(dir, manifest);

    // 2. 8-K exhibits. Names carry the filing date (and exhibit type), so
    // several 2.02 8-Ks in one quarter (e.g. Tesla's deliveries reports) never collide.
    const covered = { 'Press Releases': new Set(), 'Investor Decks': new Set() };
    for (const f of sel.releases) {
      const q = shortLabel(f);
      const cats = await save8kExhibits(f, (kind, ex) => (kind === 'deck'
        ? `${q} ${ticker} deck ${f.filingDate} ${ex.type}`
        : `${q} ${ticker} release ${f.filingDate}${ex.type === 'EX-99.1' ? '' : ` ${ex.type}`}`),
        (kind) => !baseRun || kind !== 'deck');
      // A failed index fetch is already a gap; don't also call the quarter release-less.
      for (const c of cats || ['Press Releases']) covered[c]?.add(quarterKey(f));
    }
    // A quarter with no earnings 8-K: some companies attach the release to the 10-Q or 10-K itself as Exhibit 99.
    // It is taken only when it reads like an earnings release. Not on a targeted run.
    const inWindow = new Set(sel.releaseWindow.map(quarterKey));
    const isRelease = async (ex) => !/\.pdf$/i.test(ex.url)
      && looksLikeEarningsRelease(convertToMarkdown(cleanEdgarHtml(await (await secFetch(ex.url)).text())));
    for (const f of targeted ? [] : [...sel.tenKs, ...sel.tenQs]) {
      const key = quarterKey(f);
      if (!inWindow.has(key) || covered['Press Releases'].has(key)) continue;
      const q = shortLabel(f);
      const cats = await save8kExhibits(f, (kind, ex) => (kind === 'deck'
        ? `${q} ${ticker} deck ${f.filingDate} ${ex.type}`
        : `${q} ${ticker} release ${f.filingDate}${/^EX-99(\.1)?$/.test(ex.type) ? '' : ` ${ex.type}`}`),
        (kind) => !baseRun || kind !== 'deck', { prefix: 'periodic', check: isRelease });
      for (const c of cats || []) covered[c]?.add(key);
    }
    // 3. The company's other news: every 8-K but the earnings ones (the Reg FD decks included, under the names
    // they always had), so the brain sees every release, not only the earnings ones.
    for (const f of sel.news) {
      await save8kExhibits(f, (kind, ex) => (kind === 'deck' ? `${f.filingDate} ${ticker} deck ${ex.type}` : newsLabel(f, ticker, ex)),
        () => true, { prefix: 'news', releaseCategory: 'News Releases', bare: newsLabel(f, ticker, null) });
    }
    // Gap placeholders say "tried and failed" for a whole window; a targeted run never makes them.
    for (const q of targeted ? [] : sel.releaseWindow) {
      const key = quarterKey(q);
      syncPlaceholder(manifest, dir, `pr:${key}`, covered['Press Releases'].has(key), {
        category: 'Press Releases', label: `${shortLabel(q)} ${ticker} press release`,
        reason: releaseGapReason(sel.releases.filter((f) => quarterKey(f) === key).map((f) => manifest.items[`8k:${f.accn}`])),
      });
    }
    for (const q of targeted ? [] : sel.window) {
      const key = quarterKey(q);
      syncPlaceholder(manifest, dir, `deck:${key}`, covered['Investor Decks'].has(key), {
        category: 'Investor Decks', label: `${shortLabel(q)} ${ticker} deck`,
        reason: 'no deck filed with the SEC for this quarter; IR agent searches the IR site',
      });
    }
    saveManifest(dir, manifest);

    // 3. Earnings call transcripts (none on a base run: its window is empty)
    if (sel.window.length) {
      const { loadAvKeys, createTranscriptFetcher, formatTranscript, isKnownMiss } = await import('./transcripts.mjs');
      const fetchTranscript = createTranscriptFetcher(loadAvKeys());
      for (const [i, q] of sel.window.entries()) {
        const label = `${shortLabel(q)} ${ticker} call`;
        const avQuarter = quarterKey(q);
        const id = `call:${avQuarter}`;
        if (isKnownMiss(manifest.items[id], i)) { stats.skipped++; continue; }
        await step(id, {
          category: 'Earnings Calls', label, url: `alphavantage:EARNINGS_CALL_TRANSCRIPT/${ticker}/${avQuarter}`,
        }, async () => {
          const r = await fetchTranscript(ticker, avQuarter);
          if (r.status !== 'found') return { status: r.status, files: [], reason: r.reason };
          const md = formatTranscript(r.data);
          return writeMdAndPdf(join('Earnings Calls', safe(label)), md, (rm) => rm.markdownToHtmlDoc(label, md));
        });
      }
    }

    for (const f of sel.skipped) {
      setItem(manifest, `skip:${f.accn}`, {
        category: f.form.startsWith('10-K') ? '10-Ks' : '10-Qs', label: `${ticker} ${f.form} filed ${f.filingDate}`,
        status: 'skipped', files: [], url: filingUrl(company.cik, f),
        reason: `${f.form.includes('T') ? 'transition-period report' : 'amendment'}; not collected`, by: 'script',
      });
    }
    saveManifest(dir, manifest);
  } finally {
    await rm(tmp, { recursive: true, force: true });
  }

  // 4. Summary
  const items = visibleItems(manifest);
  const by = (s) => items.filter((e) => e.status === s);
  console.log(`${ticker} → ${dir}`);
  if (targeted) {
    // One line per requested document: found | local (already on disk) | missing | deferred, label → md path.
    const md = (e) => (e?.files || []).find((f) => f.endsWith('.md')) || (e?.files || [])[0] || '';
    for (const id of wanted) {
      const e = manifest.items[id];
      const docs = /^(8k|news):/.test(id) ? (e?.children || []).map((c) => [c, manifest.items[c]]) : [[id, e]];
      if (docs.length === 0) console.log(`missing ${id} →  : ${e?.reason || 'not fetched'}`);
      for (const [cid, d] of docs) {
        const status = before[id] === 'local' ? 'local' : (d?.status || 'missing');
        console.log(`${status} ${d?.label || cid} → ${md(d) ? join(ticker, md(d)) : ''}${d?.reason && status !== 'found' && status !== 'local' ? ` : ${d.reason}` : ''}`);
      }
    }
    return;
  }
  console.log(`found ${by('found').length} · missing ${by('missing').length} · deferred ${by('deferred').length} · skipped ${by('skipped').length}`);
  console.log(`this run: fetched ${stats.fetched}, already done ${stats.skipped}`);
  if (sel.tenKs.length < 10) console.log(`note: only ${sel.tenKs.length} 10-Ks on EDGAR`);
  for (const e of [...by('missing'), ...by('deferred')]) console.log(`  GAP ${e.category} / ${e.label}: ${e.reason}`);
}
