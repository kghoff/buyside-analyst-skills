// SEC requests need a contact; a missing or "github" contact must fail loudly, not send a blocked request.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { writeFileSync, mkdtempSync } from 'node:fs';
import { join } from 'node:path';
import { tmpdir, homedir } from 'node:os';

const dir = mkdtempSync(join(tmpdir(), 'bs-'));
const use = (obj) => { const p = join(dir, `${Math.random()}.json`); writeFileSync(p, JSON.stringify(obj)); process.env.BUYSIDE_SETTINGS = p; };
const S = await import('../lib/settings.mjs');

test('secContact returns the configured contact', () => { use({ sec_contact: 'A B a@b.com' }); assert.equal(S.secContact(), 'A B a@b.com'); });
test('secContact refuses a missing contact', () => { use({}); assert.throws(() => S.secContact(), /sec_contact is not set/); });
test('secContact refuses "github"', () => { use({ sec_contact: 'me github.com/me' }); assert.throws(() => S.secContact(), /github/); });
test('defaults fill what the file leaves out', () => { use({ sec_contact: 'x y@z.com' }); assert.deepEqual(S.loadSettings().alpha_vantage_keys, []); assert.match(S.loadSettings().chrome_path, /Chrome/); });
// why: the default must point where each platform installs Chrome; a Mac bundle path on Windows fails every web-page PDF
test('chrome default by platform: the Mac bundle, Windows Program Files (first that exists, else the first), Linux the command', () => {
  assert.match(S.chromeDefault('darwin'), /Google Chrome\.app/);
  const env = { ProgramFiles: 'C:\\PF', LOCALAPPDATA: 'C:\\LA' };
  assert.equal(S.chromeDefault('win32', env, () => false), join('C:\\PF', 'Google', 'Chrome', 'Application', 'chrome.exe'));
  assert.equal(S.chromeDefault('win32', env, (p) => p.startsWith('C:\\LA')), join('C:\\LA', 'Google', 'Chrome', 'Application', 'chrome.exe'));
  assert.equal(S.chromeDefault('linux'), 'google-chrome');
});
// why: Windows 11 often moves the Desktop into OneDrive and leaves no C:\Users\<you>\Desktop; the default research
// folder must land on the Desktop the user sees, and agree with settings.py's desktop()
test('desktop follows OneDrive on Windows only, when there is no ~/Desktop', () => {
  const home = join(homedir(), 'Desktop'); const od = join('C:\\OD', 'Desktop'); const env = { OneDrive: 'C:\\OD' };
  assert.equal(S.desktopDir('win32', env, (p) => p === od), od);
  assert.equal(S.desktopDir('win32', env, () => true), home);
  assert.equal(S.desktopDir('win32', {}, () => false), home);
  assert.equal(S.desktopDir('darwin', env, (p) => p === od), home);
  assert.equal(S.expand('~/Desktop/Research', 'win32', env, (p) => p === od), join(od, 'Research'));
  assert.equal(S.expand('~/DesktopX/R', 'win32', env, (p) => p === od), join(homedir(), 'DesktopX', 'R'));
});
test('market_data_provider defaults to free (no paid provider)', () => { use({ sec_contact: 'x y@z.com' }); assert.equal(S.loadSettings().market_data_provider, 'free'); });
