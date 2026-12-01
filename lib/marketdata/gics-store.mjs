// The GICS snapshot store in <research_dir>/_market/gics/: one dated folder per accepted refresh (never deleted), a
// .rejected twin for a refresh the sanity gate turned down, and the user's overrides.json.
import fs from 'node:fs';
import path from 'node:path';
import { nyDate } from './util.mjs';

const DAY = /^\d{4}-\d{2}-\d{2}$/;
const FILES = ['hierarchy', 'constituents', 'source'];

// Snapshot and override dates are New York dates, the market calendar the rest of lib/marketdata uses; the age is
// whole days between them, so "more than 35 days" means day 36.
export const isoDay = (d) => nyDate(d);
export const ageDays = (asOf, now) => (Date.parse(nyDate(now)) - Date.parse(asOf)) / 86400000;

const readDay = (dir, as_of) => {
  const snap = { as_of };
  for (const f of FILES) snap[f] = JSON.parse(fs.readFileSync(path.join(dir, as_of, `${f}.json`), 'utf8'));
  return snap;
};

// The newest accepted snapshot {as_of, hierarchy, constituents, source}, or null when there is none. Only YYYY-MM-DD
// folders count (not .tmp-*, .old-* or .rejected). A folder that vanishes while being read (another process is
// replacing it) is skipped for the next-newest: a reader never gets a raw ENOENT.
export function newest(dir) {
  if (!fs.existsSync(dir)) return null;
  const days = fs.readdirSync(dir).filter((n) => DAY.test(n)).sort().reverse();
  for (const as_of of days) {
    try {
      return readDay(dir, as_of);
    } catch (e) {
      if (e.code !== 'ENOENT' && e.code !== 'ENOTDIR') throw e;
    }
  }
  return null;
}

// Written to a temp folder and renamed into place, so a reader never sees half a snapshot. Same day: the old folder
// is moved aside, the new one renamed in, then the old one deleted. If another process lands the same day between
// those two renames, its folder stays and ours is dropped: "the later wins" is best effort, and both are full
// snapshots of the same day. The temp folder is always removed, even when the write throws.
export function write(dir, day, snap, { rejected = false } = {}) {
  fs.mkdirSync(dir, { recursive: true });
  const tmp = fs.mkdtempSync(path.join(dir, '.tmp-'));
  const final = path.join(dir, rejected ? `${day}.rejected` : day);
  const old = path.join(dir, `.old-${path.basename(tmp).slice(5)}`);
  try {
    for (const f of FILES) fs.writeFileSync(path.join(tmp, `${f}.json`), `${JSON.stringify(snap[f], null, 1)}\n`);
    let moved = false;
    try {
      fs.renameSync(final, old);
      moved = true;
    } catch (e) {
      if (e.code !== 'ENOENT') throw e;
    }
    try {
      fs.renameSync(tmp, final);
    } catch (e) {
      const landed = e.code === 'EEXIST' || e.code === 'ENOTEMPTY' || (e.code === 'EPERM' && fs.existsSync(final));   // Windows: EPERM
      if (!landed) {
        if (moved) fs.renameSync(old, final);
        throw e;
      }
    }
    if (moved) fs.rmSync(old, { recursive: true, force: true });
  } finally {
    fs.rmSync(tmp, { recursive: true, force: true });
  }
  return final;
}

export function readOverrides(dir) {
  const p = path.join(dir, 'overrides.json');
  if (!fs.existsSync(p)) return {};
  try {
    return JSON.parse(fs.readFileSync(p, 'utf8'));
  } catch (e) {
    throw new Error(`GICS overrides file ${p} is not valid JSON (${e.message}); fix or remove it`);
  }
}

// Temp file and rename, so a crash mid-write never leaves the user's overrides half written.
export function writeOverrides(dir, overrides) {
  fs.mkdirSync(dir, { recursive: true });
  const p = path.join(dir, 'overrides.json');
  const tmp = `${p}.tmp-${process.pid}`;
  try {
    fs.writeFileSync(tmp, `${JSON.stringify(overrides, null, 1)}\n`);
    fs.renameSync(tmp, p);
  } finally {
    fs.rmSync(tmp, { force: true });
  }
}
