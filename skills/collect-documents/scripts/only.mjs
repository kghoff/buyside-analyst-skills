// Targeted fetch (gather.mjs --only / --quarters): pure helpers that cut selectFilings' output down to the documents
// another skill asked for, so a peer folder never gets half a full run. See SKILL.md "Targeted fetch".
import { quarterKey } from './fiscal.mjs';
import { isDone } from './manifest.mjs';

export const KINDS = ['calls', '10-Q', '10-K', 'releases'];

export function parseOnly(text) {
  const kinds = new Set(String(text || '').split(',').map((s) => s.trim()).filter(Boolean));
  const bad = [...kinds].filter((k) => !KINDS.includes(k));
  if (bad.length || kinds.size === 0) throw new Error(`--only: unknown kind "${bad.join(', ')}"; use ${KINDS.join(', ')}`);
  return kinds;
}

// Fiscal quarters as the manifest keys them ('2026Q3'), or 'lastN' counted back from the company's own window.
export function parseQuarters(text, sel) {
  const t = String(text || 'last2').trim();
  const last = t.match(/^last(\d+)$/);
  if (last) return sel.window.slice(0, Number(last[1])).map(quarterKey);
  const out = t.split(',').map((s) => s.trim());
  const bad = out.filter((s) => !/^\d{4}Q[1-4]$/.test(s));
  if (bad.length) throw new Error(`--quarters: "${bad.join(', ')}" is not a fiscal quarter like 2026Q3 (or use last2)`);
  return out;
}

export function filterSelection(sel, only, quarters) {
  const qs = new Set(quarters);
  const years = new Set(quarters.map((k) => Number(k.slice(0, 4))));
  const inQ = (f) => qs.has(quarterKey(f));
  return {
    ...sel,
    tenKs: only.has('10-K') ? sel.tenKs.filter((f) => years.has(f.fy)) : [],
    tenQs: only.has('10-Q') ? sel.tenQs.filter(inQ) : [],
    releases: only.has('releases') ? sel.releases.filter(inQ) : [],
    news: only.has('releases') ? (sel.news || []).filter(inQ) : [],
    releaseWindow: only.has('releases') ? sel.releaseWindow.filter(inQ) : [],
    window: only.has('calls') ? sel.window.filter(inQ) : [],
    proxies: [],
    regFd: [],
    correspondence: [],
    skipped: [],
  };
}

// The manifest ids a filtered selection writes (8-K releases by their index id; their exhibits are its children).
export function requestedIds(sel) {
  return [
    ...sel.tenKs.map((f) => `10-K:${f.reportDate}`),
    ...sel.tenQs.map((f) => `10-Q:${f.reportDate}`),
    ...sel.releases.map((f) => `8k:${f.accn}`),
    ...(sel.news || []).map((f) => `news:${f.accn}`),
    ...sel.window.map((q) => `call:${quarterKey(q)}`),
  ];
}

export function localStatus(manifest, dir, ids) {
  return Object.fromEntries(ids.map((id) => [id, isDone(dir, manifest.items[id]) ? 'local' : 'todo']));
}

// The base model's documents (gather.mjs --base, used by /financial-model): the 10-Ks, 10-Qs and earnings releases
// of the full window and nothing else. An empty `window` means no transcripts and no deck gaps.
export function baseSelection(sel) {
  return { ...sel, window: [], news: [], regFd: [], proxies: [], correspondence: [] };
}

// A base run saves Markdown only and marks the item mdOnly. That is complete for a base run and for a targeted run
// (its reader wants the Markdown); a full run fetches the item again so the folder gets its PDF.
export function mdOnlyOk({ baseRun, targeted }) {
  return Boolean(baseRun || targeted);
}

// `done` is the ordinary check (found, files on disk); `mdOk` is mdOnlyOk's answer for this run.
export function doneFor(mdOk, done) {
  return (e) => done(e) && (mdOk || !e?.mdOnly);
}

// An 8-K index entry is done when it was read and every exhibit it lists is done. A base run leaves the decks out
// and marks its index mdOnly, so a full run reads the 8-K again even when the list is empty or all done: otherwise
// the deck is never collected. `done` is doneFor's check; `items` is manifest.items.
export function indexDoneFor(mdOk, done, items) {
  return (e) => e?.status === 'found' && Array.isArray(e.children) && (mdOk || !e.mdOnly)
    && e.children.every((c) => done(items[c]));
}

// Why a quarter has no press release, given the index entries of that quarter's earnings 8-Ks. A base run that read
// an 8-K and saved nothing because every exhibit was one it leaves out (`leftOut`) must not say the 8-K is missing.
export function releaseGapReason(indexEntries) {
  return indexEntries.some((e) => e?.status === 'found' && e.leftOut > 0 && (e.children || []).length === 0)
    ? 'the earnings 8-K for this quarter attaches only a PDF or slide deck, which a --base run does not read; a full /collect-documents fetches it'
    : 'no Item 2.02 8-K on EDGAR for this quarter (may be on the IR site or filed under 7.01/8.01)';
}
