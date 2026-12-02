// Reports that sit behind the user's own logins or that an agent found on the web are
// filed here, not fetched by gather.mjs. The user puts the file in the category folder
// (a PDF, a screenshot of a data screen, or a spreadsheet export); Claude reads its first
// page and decides firm, date, type, title and the channel it came through (a judgment
// call); this script renames and registers it, so every document ends up named and
// indexed the same way. The tier folder follows the AUTHOR of the view, never the channel:
// a broker note read on an aggregator is still broker research (the channel goes in `via`).
// CLI (used by SKILL.md step 4):
//   node inbox.mjs pending <dir> sellside              JSON: unregistered originals (pdf / image / sheet) with first-page text
//   node inbox.mjs register <dir> sellside <plan.json> rename to "<date> <firm> <type> - <title>.<ext>", file in its tier, register
//   node inbox.mjs tidy <dir> sellside                 move registered reports still at the folder root into their tier
//   node inbox.mjs migrate <dir> sellside              one-time: a folder filed under the old four tiers -> the six tiers

import { existsSync, mkdirSync, readFileSync, readdirSync, renameSync, realpathSync, rmdirSync } from 'node:fs';
import { basename, dirname, extname, join } from 'node:path';
import { execFileSync } from 'node:child_process';
import { fileURLToPath, pathToFileURL } from 'node:url';
import { loadManifest, saveManifest, setItem, safeName } from './manifest.mjs';
import { tesseractPath } from './slides.mjs';

const HERE = dirname(fileURLToPath(import.meta.url));
// What the folder takes, by extension. `format` decides how step 5 converts it:
// pdf and image through slides.mjs (page images read by an agent), sheet through sheet2md.py (code).
export const FORMATS = { '.pdf': 'pdf', '.png': 'image', '.jpg': 'image', '.jpeg': 'image', '.xlsx': 'sheet', '.xlsm': 'sheet', '.csv': 'sheet' };
export const formatOf = (file) => FORMATS[extname(file).toLowerCase()] || null;

// Sell-side types are the ones in the tier list below, plus the two forms retail platforms hand out,
// plus the outside pieces that land here from the web (articles, letters, short reports, news),
// an expert-network interview, and a multi-broker data export (consensus, estimates, targets, a valuation grid).
export const KINDS = {
  sellside: {
    category: 'Sellside Research', prefix: 'sell',
    types: ['initiation', 'deep dive', 'industry', 'preview', 'flash note', 'earnings recap', 'rating change',
      'event takeaways', 'survey', 'company report', 'quant rating', 'article', 'investor letter', 'short report', 'news',
      'expert call', 'consensus data', 'financial model'],
  },
};
const kindOf = (k) => { if (!KINDS[k]) throw new Error(`kind must be ${Object.keys(KINDS).join(' or ')}`); return KINDS[k]; };

// Not every outside source carries the same weight, so each document is filed in a tier folder by WHO authored
// the view (the street research ranks facts by it; see manual/rules.md R-163). Tiers 1-5 are the fact ranking;
// tier 6 sits outside it: consensus data is the expectations bar, neither a fact nor a view.
export const TIERS = {
  1: '1 Broker Research',       // bulge bracket, mid-size and independent brokers, industry specialists
  2: '2 Expert Calls',          // primary interviews: expert networks and transcript libraries (an operator's first-hand account)
  3: '3 Independent Research',  // rating shops and the quant ratings retail platforms hand out
  4: '4 Independent Analysis',  // Seeking Alpha, Substack, newsletters, investor letters, short sellers, student funds
  5: '5 News and Trade Press',
  6: '_Street Data',           // multi-broker datasets: consensus, estimates, targets, valuation grids (the expectations bar)
};
export const STREET_DATA_TIER = 6;
const FIRM_TIERS = {
  1: ['JPM', 'J.P. Morgan', 'Goldman Sachs', 'Morgan Stanley', 'BofA', 'Citi', 'Barclays', 'UBS', 'Deutsche Bank',
    'Wells Fargo', 'Evercore ISI', 'Bernstein', 'Jefferies', 'Wolfe Research', 'RBC', 'BMO', 'TD Cowen', 'Mizuho',
    'Raymond James', 'Stifel', 'Piper Sandler', 'William Blair', 'Baird', 'KeyBanc', 'Truist', 'Oppenheimer',
    'Guggenheim', 'Needham', 'Cantor Fitzgerald', 'Canaccord', 'BTIG', 'Leerink', 'MoffettNathanson', 'New Street',
    'Vertical Research', 'Melius', 'Redburn'],
  2: ['AlphaSense', 'Tegus', 'Third Bridge', 'GLG', 'Guidepoint', 'Coleman', 'Stream', 'In Practise'],
  3: ['Morningstar', 'CFRA', 'Argus', 'Value Line', 'Schwab', 'LSEG StarMine', 'SmartConsensus', 'Market Edge'],
  6: ['Visible Alpha', 'Koyfin', 'Google Finance', 'Yahoo Finance', 'FactSet', 'Bloomberg', 'LSEG', 'S&P Capital IQ', 'Refinitiv',
    'Canalyst', 'AlphaSense Canalyst'],
};
// The folders a ticker filed before 2026-12-02 used (four tiers); migrate() moves them to the six above.
const OLD_TIERS = { 2: '2 Independent Research', 3: '3 Independent Analysis', 4: '4 News and Trade Press', 6: '6 Street Data' };
// '6 Street Data' lived for a day (2026-12-02): the number read as a rank, and street data is outside the ranking, so
// the folder lost it ('_Street Data' sorts apart from the numbered tiers); its tier code stays 6 in the manifest.
// A plan entry's own tier wins; otherwise the firm's tier from FIRM_TIERS; firms not on that list need one.
export function tierOf({ firm, tier }) {
  if (tier !== undefined) return TIERS[tier] ? Number(tier) : null;
  const f = (firm || '').toLowerCase();
  return Number(Object.keys(FIRM_TIERS).find((t) => FIRM_TIERS[t].some((x) => x.toLowerCase() === f))) || null;
}

const registered = (m, category) => new Set(Object.values(m.items).filter((e) => e.category === category)
  .flatMap((e) => e.files || []).map((f) => f.split('/').pop()));

const firstLines = (text) => text.split('\n').map((l) => l.trim()).filter(Boolean).slice(0, 40).join('\n');

// What Claude reads to name the document: a PDF's first page, a screenshot's OCR, a spreadsheet's first cells.
function peek(path, format) {
  if (format === 'pdf') {
    const info = execFileSync('pdfinfo', [path], { encoding: 'utf8', stdio: ['ignore', 'pipe', 'ignore'] });
    const text = execFileSync('pdftotext', ['-enc', 'UTF-8', '-l', '1', path, '-'], { encoding: 'utf8', stdio: ['ignore', 'pipe', 'ignore'] });   // xpdf's (Git for Windows) defaults to Latin-1
    return { pages: Number(/^Pages:\s+(\d+)/m.exec(info)?.[1] || 0), pdfTitle: /^Title:\s+(.*)$/m.exec(info)?.[1]?.trim() || '', firstPage: firstLines(text) };
  }
  if (format === 'image') {
    try {
      const text = execFileSync(tesseractPath(), [path, '-'], { encoding: 'utf8', stdio: ['ignore', 'pipe', 'ignore'] });
      return { pages: 1, pdfTitle: '', firstPage: firstLines(text) };
    } catch {
      return { pages: 1, pdfTitle: '', firstPage: '', note: 'tesseract not found: no text read from the image; open it to name it' };
    }
  }
  try {
    const out = execFileSync('python3', [join(HERE, 'sheet2md.py'), 'peek', path], { encoding: 'utf8', stdio: ['ignore', 'pipe', 'pipe'] });
    const j = JSON.parse(out);
    return { pages: j.sheets.length, pdfTitle: j.sheets.join(', '), firstPage: j.firstLines.join('\n'), note: j.note };
  } catch (e) {
    return { pages: 0, pdfTitle: '', firstPage: '', note: `sheet2md.py peek failed: ${(e.stderr || e.message || '').toString().trim().split('\n').pop()}` };
  }
}

// The user drops files at the folder root; one dropped straight into a tier folder is picked up too.
// `file` is the path inside the category folder; `format` is pdf, image or sheet.
export function pendingReports(dir, m, kind = 'sellside') {
  const folder = join(dir, kindOf(kind).category);
  if (!existsSync(folder)) return [];
  const done = registered(m, kindOf(kind).category);
  const originals = (sub) => (existsSync(join(folder, sub)) ? readdirSync(join(folder, sub)) : [])
    .filter((f) => formatOf(f) && !done.has(f)).map((f) => (sub ? `${sub}/${f}` : f));
  return ['', ...Object.values(TIERS), ...Object.values(OLD_TIERS)].flatMap(originals).sort().map((file) => {
    const format = formatOf(file);
    const p = peek(join(folder, file), format);
    return { file, format, ...p };
  });
}

// The original keeps its own extension; the label (and the Markdown twin) drop it.
export function reportName({ date, firm, type, title }, ext = '.pdf') {
  const t = (title || '').replace(/\s+/g, ' ').trim().slice(0, 90).trim();
  return safeName(`${date} ${firm} ${type}${t ? ` - ${t}` : ''}`).replace(/[?*"<>|]/g, '') + ext.toLowerCase();
}

const slug = (s) => s.toLowerCase().replace(/[^a-z0-9]+/g, '-').replace(/^-|-$/g, '');

// Validates the whole plan before renaming anything, so a bad entry never leaves the folder half filed.
export function register(dir, m, plan, kind = 'sellside') {
  const { category: CATEGORY, prefix, types } = kindOf(kind);
  const folder = join(dir, CATEGORY);
  const pending = new Set(pendingReports(dir, m, kind).map((p) => p.file));
  const taken = new Set();
  const rows = plan.map((r) => {
    if (!pending.has(r.file)) throw new Error(`${r.file}: not a pending report in ${CATEGORY}/`);
    if (!/^\d{4}-\d{2}-\d{2}$/.test(r.date || '')) throw new Error(`${r.file}: date must be YYYY-MM-DD (the report's own date)`);
    if (!types.includes(r.type)) throw new Error(`${r.file}: type must be one of ${types.join(', ')}`);
    if (!r.firm) throw new Error(`${r.file}: firm is required`);
    const tier = tierOf(r);
    if (!tier) throw new Error(`${r.file}: tier (1-6) is required for ${r.firm}, which is not ranked in FIRM_TIERS (inbox.mjs)`);
    const name = reportName(r, extname(r.file));
    const to = `${TIERS[tier]}/${name}`;
    if (to !== r.file && (existsSync(join(folder, to)) || taken.has(to.toLowerCase()))) throw new Error(`${r.file}: ${to} already exists`);
    taken.add(to.toLowerCase());
    return { ...r, tier, name, to, id: `${prefix}:${r.date}:${slug(r.firm)}:${slug(r.title || r.type)}`.slice(0, 120) };
  });
  for (const r of rows) {
    if (m.items[r.id]) throw new Error(`${r.file}: id ${r.id} already registered`);
  }
  for (const r of rows) {
    mkdirSync(join(folder, TIERS[r.tier]), { recursive: true });
    if (r.to !== r.file) renameSync(join(folder, r.file), join(folder, r.to));
    setItem(m, r.id, {
      category: CATEGORY, label: r.name.replace(/\.[^.]+$/, ''), status: 'found', files: [`${CATEGORY}/${r.to}`],
      url: r.url || `file:${basename(r.file)}`, reason: '', by: r.by || 'user', firm: r.firm, type: r.type, date: r.date,
      tier: r.tier, ...(r.via ? { via: r.via } : {}),
      note: `added by ${r.by || 'user'} (original file name: ${basename(r.file)}${r.via ? `; via ${r.via}` : ''})`,
    });
  }
  saveManifest(dir, m);
  return rows.map((r) => ({ id: r.id, file: r.to }));
}

// Reports filed before tiers existed sit at the folder root with their Markdown in `_md/`.
// Moves each into its tier folder (PDF and Markdown) and records the tier. Checks every entry first.
export function tidy(dir, m, kind = 'sellside') {
  const { category: CATEGORY } = kindOf(kind);
  const moves = Object.entries(m.items)
    .filter(([, e]) => e.category === CATEGORY && (e.files || []).some((f) => f.split('/').length === 2 && formatOf(f)))
    .map(([id, e]) => {
      const tier = tierOf({ firm: e.firm, tier: e.tier });
      if (!tier) throw new Error(`${e.label}: no firm tier for ${e.firm}; set "tier" (1-6) on ${id} in _manifest.json`);
      const files = e.files.map((f) => f.replace(`${CATEGORY}/`, `${CATEGORY}/${TIERS[tier]}/`));
      return { id, e, tier, files };
    });
  for (const { e, tier, files } of moves) {
    e.files.forEach((from, i) => {
      if (!existsSync(join(dir, from))) return;
      mkdirSync(join(dir, files[i], '..'), { recursive: true });
      renameSync(join(dir, from), join(dir, files[i]));
    });
    e.files = files;
    e.tier = tier;
  }
  saveManifest(dir, m);
  return moves.map(({ id, files }) => ({ id, files }));
}

// Move one item's files from one tier folder to another (original and its `_md/` twin), returning the new paths.
function moveItem(dir, e, fromFolder, toFolder) {
  const files = e.files.map((f) => f.replace(`/${fromFolder}/`, `/${toFolder}/`));
  e.files.forEach((from, i) => {
    if (from === files[i] || !existsSync(join(dir, from))) return;
    mkdirSync(dirname(join(dir, files[i])), { recursive: true });
    renameSync(join(dir, from), join(dir, files[i]));
  });
  e.files = files;
  return files;
}

const rmIfEmpty = (p) => { try { if (existsSync(p) && readdirSync(p).length === 0) rmdirSync(p); } catch { /* leave it */ } };

// A ticker filed before 2026-12-02 used four tiers (1 broker, 2 independent research, 3 independent analysis, 4 news).
// Tier 2 is now expert calls and the old 2-4 moved to 3-5, so every item still sitting in an OLD folder for its recorded
// tier shifts one up (files and manifest), highest first so nothing collides; then any item whose firm is a street-data
// vendor (FIRM_TIERS[6]) is re-filed to tier 6. Idempotent: a migrated folder has no old folders left.
export function migrate(dir, m, kind = 'sellside') {
  const { category: CATEGORY } = kindOf(kind);
  const folder = join(dir, CATEGORY);
  const moves = [];
  const inFolder = (e, name) => (e.files || []).some((f) => f.startsWith(`${CATEGORY}/${name}/`));
  for (const t of [6, 4, 3, 2]) {
    const old = OLD_TIERS[t];
    for (const [id, e] of Object.entries(m.items)) {
      if (e.category !== CATEGORY || !inFolder(e, old)) continue;
      const to = t === STREET_DATA_TIER || tierOf({ firm: e.firm }) === STREET_DATA_TIER ? STREET_DATA_TIER : t + 1;   // a data vendor goes straight to 6
      const files = moveItem(dir, e, old, TIERS[to]);
      e.tier = to;
      moves.push({ id, from: old, to: TIERS[to], files });
    }
    rmIfEmpty(join(folder, old, '_md'));
    rmIfEmpty(join(folder, old));
  }
  for (const [id, e] of Object.entries(m.items)) {
    if (e.category !== CATEGORY || e.tier === STREET_DATA_TIER || tierOf({ firm: e.firm }) !== STREET_DATA_TIER) continue;
    const cur = (e.files || []).map((f) => f.split('/')[1]).find((d) => Object.values(TIERS).includes(d));
    if (!cur) continue;
    const files = moveItem(dir, e, cur, TIERS[STREET_DATA_TIER]);
    e.tier = STREET_DATA_TIER;
    moves.push({ id, from: cur, to: TIERS[STREET_DATA_TIER], files });
  }
  if (moves.length) saveManifest(dir, m);
  return moves;
}

function cli() {
  const [cmd, dir, kind, planPath] = process.argv.slice(2);
  const die = (msg) => { process.stderr.write(`inbox: ${msg}\n`); process.exit(1); };
  const usage = 'usage: inbox.mjs pending|register|tidy|migrate <dir> sellside [plan.json]';
  if (!dir || !existsSync(dir) || !KINDS[kind]) die(usage);
  try {
    if (cmd === 'pending') console.log(JSON.stringify(pendingReports(dir, loadManifest(dir), kind), null, 2));
    else if (cmd === 'tidy') console.log(JSON.stringify(tidy(dir, loadManifest(dir), kind), null, 2));
    else if (cmd === 'migrate') console.log(JSON.stringify(migrate(dir, loadManifest(dir), kind), null, 2));
    else if (cmd === 'register' && planPath) console.log(JSON.stringify(register(dir, loadManifest(dir), JSON.parse(readFileSync(planPath, 'utf8')), kind), null, 2));
    else die(usage);
  } catch (e) {
    die(e.message);
  }
}

if (process.argv[1] && import.meta.url === pathToFileURL(realpathSync(process.argv[1])).href) cli();
