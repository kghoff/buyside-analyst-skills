// Live check against real Wikipedia, run only with GICS_LIVE=1 (`bash run-tests.sh --full` sets it). It catches a
// page-format change before a skill's lookup meets it as a stale answer.
import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { gicsSupplier } from '../lib/marketdata/gics.mjs';

test('live: a forced refresh parses all three lists and the hierarchy and passes the sanity gate',
  { skip: !process.env.GICS_LIVE && 'set GICS_LIVE=1 to run (run-tests.sh --full does)' }, async () => {
    const g = gicsSupplier({ dir: fs.mkdtempSync(path.join(os.tmpdir(), 'gics-live-')), log: () => {} });
    const r = await g.refresh({ force: true });
    assert.equal(r.refreshed, true, `rejected: ${JSON.stringify(r.rejected)}`);
    const a = await g.classification('DXCM');
    assert.equal(a.status, 'official');
    assert.match(a.sub_industry.code, /^\d{8}$/);
  });
