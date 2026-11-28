// The tape: every Yahoo / Nasdaq answer a fetch script got, in call order. Dates are tagged so a replay hands the
// script real Date objects again (scripts call toISOString on them). Each entry is encoded when it is recorded, so a
// script mutating an answer later can't change what was saved.
import fs from 'node:fs';

const isDate = (v) => Object.prototype.toString.call(v) === '[object Date]';
export const enc = (v) => JSON.stringify(v, function (k, val) { return isDate(this[k]) ? { $date: this[k].toISOString() } : val; });
export const dec = (s) => JSON.parse(s, (k, v) => (v && typeof v === 'object' && !Array.isArray(v)
  && Object.keys(v).length === 1 && typeof v.$date === 'string' ? new Date(v.$date) : v));

export const log = [];                 // record mode: encoded entries
export const inYahoo = { depth: 0 };   // record mode: >0 while a yahoo-finance2 method runs (its own fetches aren't ours)

// An error as the tape keeps it: message, plus name and code when the error has them (fetch failures are TypeErrors).
export const errorEntry = (e) => ({ error: e.message, errorName: e.name, ...(e.code != null ? { errorCode: e.code } : {}) });

export function save(file, startedAt) {
  fs.writeFileSync(file, `{"startedAt":${startedAt},"calls":[${log.join(',')}]}`);
}

let calls = [];
let i = 0;
export function loadTape(file) {
  const t = dec(fs.readFileSync(file, 'utf8'));
  calls = t.calls; i = 0;
  return t;
}

export const tape = {
  next(method, args) {
    const c = calls[i++];
    if (!c || c.method !== method || enc(c.args) !== enc(args)) {
      throw new Error(`replay: expected ${c ? c.method + ' ' + enc(c.args) : 'no more calls'}, got ${method} ${enc(args)}`);
    }
    if ('error' in c) {
      const e = new Error(c.error);
      if (c.errorName) e.name = c.errorName;
      if (c.errorCode != null) e.code = c.errorCode;
      throw e;
    }
    return c.result;
  },
  unused: () => calls.length - i,   // answers the script never asked for: the replay leaves them out of its output
};
