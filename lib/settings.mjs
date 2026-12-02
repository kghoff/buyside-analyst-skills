// User settings for the buyside skills: ~/.config/buyside-analyst/settings.json (BUYSIDE_SETTINGS overrides the path).
import { readFileSync, existsSync } from 'node:fs';
import { homedir } from 'node:os';
import { join } from 'node:path';

// Google Chrome's executable where each platform installs it (the chrome_path setting overrides it).
export function chromeDefault(platform = process.platform, env = process.env, exists = existsSync) {
  if (platform === 'darwin') return '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome';
  if (platform === 'win32') {
    const cands = ['ProgramFiles', 'ProgramFiles(x86)', 'LOCALAPPDATA'].filter((v) => env[v])
      .map((v) => join(env[v], 'Google', 'Chrome', 'Application', 'chrome.exe'));
    return cands.find((c) => exists(c)) ?? cands[0] ?? 'C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe';
  }
  return 'google-chrome';
}

export const DEFAULTS = {
  sec_contact: '', research_dir: '~/Desktop/Research', alpha_vantage_keys: [],
  chrome_path: chromeDefault(),
  xbrl_cli: '~/Desktop/edgar-xbrl-financials/bin/cli.js',
  market_data_provider: 'free',   // 'free' = Yahoo / Nasdaq; a paid provider's name once its adapter exists (lib/marketdata)
};
// The user's Desktop. Windows often moves it into OneDrive (<OneDrive>\Desktop) and leaves no ~/Desktop; the same rule
// as settings.py's desktop(), so the Python and Node skills always agree on the research folder.
export function desktopDir(platform = process.platform, env = process.env, exists = existsSync) {
  const d = join(homedir(), 'Desktop');
  if (platform === 'win32' && !exists(d)) {
    for (const v of ['OneDrive', 'OneDriveConsumer', 'OneDriveCommercial']) {
      if (env[v] && exists(join(env[v], 'Desktop'))) return join(env[v], 'Desktop');
    }
  }
  return d;
}
// ~ expanded, with ~/Desktop as the real Desktop (desktopDir).
export function expand(p, platform = process.platform, env = process.env, exists = existsSync) {
  const m = /^~[/\\]Desktop(?=[/\\]|$)/.exec(p);
  if (m) return join(desktopDir(platform, env, exists), p.slice(m[0].length));
  return p.startsWith('~/') ? join(homedir(), p.slice(2)) : p;
}

export function settingsPath() { return expand(process.env.BUYSIDE_SETTINGS || '~/.config/buyside-analyst/settings.json'); }

export function loadSettings() {
  const p = settingsPath();
  return { ...DEFAULTS, ...(existsSync(p) ? JSON.parse(readFileSync(p, 'utf8')) : {}) };
}

export function xbrlCli() { return expand(loadSettings().xbrl_cli); }

export function researchDir() { return expand(loadSettings().research_dir); }

// SEC silently 403s requests without a contact, or whose User-Agent contains "github".
export function secContact() {
  const c = String(loadSettings().sec_contact ?? '').trim();
  if (!c) throw new Error(`sec_contact is not set in ${settingsPath()}. The SEC requires a contact on every request: add "sec_contact": "Your Name you@example.com".`);
  if (/github/i.test(c)) throw new Error('sec_contact must not contain "github": the SEC silently blocks such requests.');
  return c;
}
