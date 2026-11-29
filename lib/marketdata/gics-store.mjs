// The GICS snapshot store in <research_dir>/_gics/: one dated folder per accepted refresh (never deleted), a
// .rejected twin for a refresh the sanity gate turned down, and the user's overrides.json.
import fs from 'node:fs';
import path from 'node:path';

const DAY = /^\d{4}-\d{2}-\d{2}$/;
const FILES = ['hierarchy', 'constituents', 'source'];

export const isoDay = (d) => d.toISOString().slice(0, 10);
export const ageDays = (asOf, now) => (now - new Date(`${asOf}T00:00:00Z`)) / 86400000;

// The newest accepted snapshot {as_of, hierarchy, constituents, source}, or null when there is none.
export function newest(dir) {
  if (!fs.existsSync(dir)) return null;
  const days = fs.readdirSync(dir).filter((n) => DAY.test(n) && fs.statSync(path.join(dir, n)).isDirectory()).sort();
  if (!days.length) return null;
  const as_of = days.at(-1);
  const snap = { as_of };
  for (const f of FILES) snap[f] = JSON.parse(fs.readFileSync(path.join(dir, as_of, `${f}.json`), 'utf8'));
  return snap;
}

// Written to a temp folder and renamed into place, so a reader never sees half a snapshot. Same day: the later wins.
export function write(dir, day, snap, { rejected = false } = {}) {
  fs.mkdirSync(dir, { recursive: true });
  const tmp = fs.mkdtempSync(path.join(dir, '.tmp-'));
  for (const f of FILES) fs.writeFileSync(path.join(tmp, `${f}.json`), `${JSON.stringify(snap[f], null, 1)}\n`);
  const final = path.join(dir, rejected ? `${day}.rejected` : day);
  fs.rmSync(final, { recursive: true, force: true });
  fs.renameSync(tmp, final);
  return final;
}

export function readOverrides(dir) {
  const p = path.join(dir, 'overrides.json');
  return fs.existsSync(p) ? JSON.parse(fs.readFileSync(p, 'utf8')) : {};
}

export function writeOverrides(dir, overrides) {
  fs.mkdirSync(dir, { recursive: true });
  fs.writeFileSync(path.join(dir, 'overrides.json'), `${JSON.stringify(overrides, null, 1)}\n`);
}
