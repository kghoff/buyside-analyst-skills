// Runs one case's script in a fresh temp folder under the record or replay preload and returns what it produced.
// The temp folder's path is replaced by {OUT} in stdout / stderr so runs compare. TZ is fixed: asof dates use it.
import { spawnSync } from 'node:child_process';
import crypto from 'node:crypto';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

export const ROOT = fileURLToPath(new URL('../..', import.meta.url));
export const FIX = path.join(ROOT, 'tests', 'fixtures', 'marketdata');
export const CASES = JSON.parse(fs.readFileSync(new URL('./cases.json', import.meta.url), 'utf8'));
const PRELOAD = new URL('./preload.mjs', import.meta.url).href;   // --import takes a URL: a bare C:\ path fails on Windows

export function runCase(c, { mode, tape, script = c.script, env = {} }) {
  const out = fs.mkdtempSync(path.join(os.tmpdir(), 'md-case-'));
  try {
    const args = c.args.map((a) => a.replaceAll('{OUT}', out));
    const r = spawnSync(process.execPath, ['--import', PRELOAD, path.join(ROOT, script), ...args], {
      env: { ...process.env, MD_MODE: mode, MD_TAPE: tape, TZ: 'America/New_York',
             BUYSIDE_SETTINGS: path.join(ROOT, 'tests', 'settings.test.json'), ...env },
      encoding: 'utf8', timeout: 300_000,
    });
    if (r.error) throw r.error;
    const files = {};
    const walk = (d) => {
      for (const n of fs.readdirSync(d).sort()) {
        const p = path.join(d, n);
        if (fs.statSync(p).isDirectory()) walk(p); else files[path.relative(out, p).split(path.sep).join('/')] = fs.readFileSync(p);
      }
    };
    walk(out);
    // Windows: the temp path also appears JSON-escaped (C:\\Users\\...), and its separators are '\': both read as {OUT}/...
    const norm = (s) => s.replaceAll(JSON.stringify(out).slice(1, -1), '{OUT}').replaceAll(out, '{OUT}')
      .replace(/\{OUT\}[^"'\s]*/g, (m) => m.replace(/\\\\|\\/g, '/'));
    return { status: r.status, stdout: norm(r.stdout), stderr: norm(r.stderr), files };
  } finally {
    fs.rmSync(out, { recursive: true, force: true });
  }
}

// Files as hash + size (price CSVs are ~1 MB); small text files also kept whole so a failing diff is readable.
export function summarize(r) {
  const files = {};
  for (const [k, buf] of Object.entries(r.files)) {
    files[k] = { sha256: crypto.createHash('sha256').update(buf).digest('hex'), bytes: buf.length,
                 ...(buf.length <= 20_000 ? { text: buf.toString('utf8') } : {}) };
  }
  return { status: r.status, stdout: r.stdout, stderr: r.stderr, files };
}
