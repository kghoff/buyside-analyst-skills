#!/usr/bin/env node
// One-time move of every market-level artifact under <research_dir>/_market/ (2026-11-30, the market-model spec §3).
// Run once by hand, with the user's OK:  node lib/marketdata/migrate-market-dir.mjs [--dry-run]
// Stops, changing nothing, when a destination exists, when Excel has _momentum.xlsx open, or when the root
// _model_work/ holds anything besides screen-momentum/ (the skill's old name; company work is never touched). A rerun
// after success is a no-op. After it: reinstall the launchd job (node skills/model-momentum/scripts/schedule.mjs install).
import fs from 'node:fs';
import path from 'node:path';
import { pathToFileURL } from 'node:url';
import { researchDir } from '../settings.mjs';

const MOVES = [['_gics', '_market/gics'], ['_universe', '_market/universe'], ['_momentum', '_market/notes'],
  ['_model_work/screen-momentum', '_market/work/market-momentum'], ['_momentum.xlsx', '_market.xlsx']];
const IGNORED = new Set(['.DS_Store']);

// Every move, checked before any is made: {moves: [{from, to}], removeEmpty}. Throws (nothing changed) when it would
// have to guess.
export function plan(rd) {
  const ex = (p) => fs.existsSync(path.join(rd, p));
  if (ex('~$_momentum.xlsx')) throw new Error('Excel has _momentum.xlsx open (~$_momentum.xlsx exists): close it, then rerun');
  if (ex('_model_work')) {
    const other = fs.readdirSync(path.join(rd, '_model_work')).filter((n) => n !== 'screen-momentum' && !IGNORED.has(n));
    if (other.length) throw new Error(`_model_work holds ${other.join(', ')}: not ours to move; nothing was changed`);
  }
  const moves = [];
  for (const [from, to] of MOVES) {
    if (!ex(from)) continue;                       // already moved, or never there
    if (ex(to)) throw new Error(`${to} exists and ${from} too: move one by hand; nothing was changed`);
    moves.push({ from: path.join(rd, from), to: path.join(rd, to) });
  }
  // The job's log sat in the universe folder; it moves up beside it. `from` is where it is now (what a dry run shows);
  // `at` is where it will be when its turn comes (after _universe moved). A half-finished earlier run can have left
  // it in _market/universe: it still moves.
  const log = ['_universe/refresh.log', '_market/universe/refresh.log'].find(ex);
  if (log) {
    if (ex('_market/refresh.log')) throw new Error(`_market/refresh.log exists and ${log} too; nothing was changed`);
    moves.push({ from: path.join(rd, log), to: path.join(rd, '_market/refresh.log'),
      at: path.join(rd, '_market/universe/refresh.log') });
  }
  return { moves, removeEmpty: path.join(rd, '_model_work') };
}

export function migrate(rd, { dryRun = false } = {}) {
  const p = plan(rd);
  if (!p.moves.length) return { status: 'nothing to move', moves: [] };
  if (dryRun) return { status: 'dry run', moves: p.moves };
  for (const m of p.moves) {
    fs.mkdirSync(path.dirname(m.to), { recursive: true });
    fs.renameSync(m.at ?? m.from, m.to);
  }
  const mw = p.removeEmpty;
  if (fs.existsSync(mw) && fs.readdirSync(mw).every((n) => IGNORED.has(n))) fs.rmSync(mw, { recursive: true });
  return { status: 'moved', moves: p.moves };
}

if (process.argv[1] && import.meta.url === pathToFileURL(fs.realpathSync(process.argv[1])).href) {
  try {
    const r = migrate(researchDir(), { dryRun: process.argv.includes('--dry-run') });
    for (const m of r.moves) console.log(`${r.status === 'dry run' ? 'would move' : 'moved'} ${m.from} -> ${m.to}`);
    console.log(r.status);
    if (r.status === 'moved') console.log('now reinstall the monthly job: node skills/model-momentum/scripts/schedule.mjs install');
  } catch (e) {
    console.error(`migrate-market-dir: ${e.message}`);
    process.exit(1);
  }
}
