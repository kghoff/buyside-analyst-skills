#!/usr/bin/env node
// The monthly universe snapshot and momentum screen as a user launchd job (macOS). Claude's cloud schedules cannot
// reach the local research folder, so the job runs on this Mac. It fires on the 1st of each month at 07:00 local time;
// a Mac that was asleep runs it on wake. The job runs market-momentum's monthly.sh (the universe refresh, the momentum
// screen, then market-model): the refresh skips when a snapshot is under 25 days old, so a double run is harmless.
// It logs to <research_dir>/_market/refresh.log, beside the universe folder.
// usage: node schedule.mjs plist      print the job (nothing installed)
//        node schedule.mjs install    write ~/Library/LaunchAgents/<LABEL>.plist and load it
//        node schedule.mjs remove     unload it and delete the file
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { execFileSync } from 'node:child_process';
import { fileURLToPath, pathToFileURL } from 'node:url';
import { universeSupplier } from '../../../lib/marketdata/universe.mjs';

export const LABEL = 'com.buyside-analyst.universe-refresh';   // generic: no user name (house rule)
const esc = (s) => String(s).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;');
const SCRIPT = () => fs.realpathSync(path.join(path.dirname(fileURLToPath(import.meta.url)), '..', '..', 'market-momentum',
  'scripts', 'monthly.sh'));
// The python3 the job's steps run (python.org's framework install, then /usr/local/bin's link to it): launchd's PATH
// would otherwise find only /usr/bin/python3, which lacks openpyxl.
const PYTHON_DIRS = ['/Library/Frameworks/Python.framework/Versions/Current/bin', '/usr/local/bin'];

// The node the job runs: the first on PATH that is not inside a Homebrew Cellar folder (/opt/homebrew/bin/node, a link
// that survives `brew upgrade`, rather than /opt/homebrew/Cellar/node/<version>/bin/node, which the upgrade deletes);
// a Cellar one only when PATH has nothing else; the running node when PATH has none.
export function findNode(envPath = process.env.PATH ?? '') {
  const found = envPath.split(':').filter(Boolean).map((d) => path.join(d, 'node')).filter((f) => {
    try {
      fs.accessSync(f, fs.constants.X_OK);
      return fs.statSync(f).isFile();
    } catch {
      return false;
    }
  });
  return found.find((f) => !f.split(path.sep).includes('Cellar')) ?? found[0] ?? process.execPath;
}

// The job runs this checkout's script for months: a worktree (its .git is a file) is deleted after the merge, and the
// job would then fail every month. null when the script sits in a main checkout.
export function mainCheckoutProblem(script) {
  const root = path.resolve(path.dirname(script), '..', '..', '..');
  const git = path.join(root, '.git');
  if (fs.existsSync(git) && fs.statSync(git).isFile()) {
    return `${root} is a git worktree (its .git is a file): the job would break when it is removed; install from the main checkout`;
  }
  return null;
}

export function plist({ node = findNode(), script = SCRIPT(), log = path.join(universeSupplier().dir(), '..', 'refresh.log'), settings = process.env.BUYSIDE_SETTINGS ?? null } = {}) {
  // launchd gives a job almost no PATH: python3's folders first (node's folder may hold another python3, Homebrew's,
  // without openpyxl), then node's own, then the system's. A settings path other than the default goes with the job,
  // made absolute (launchd starts in /).
  const dirs = [...PYTHON_DIRS, ...(PYTHON_DIRS.includes(path.dirname(node)) ? [] : [path.dirname(node)]), '/usr/bin', '/bin', '/usr/sbin', '/sbin'];
  const vars = `<key>PATH</key><string>${esc(dirs.join(':'))}</string>`
    + (settings ? `<key>BUYSIDE_SETTINGS</key><string>${esc(path.resolve(settings))}</string>` : '');
  const env = `  <key>EnvironmentVariables</key>\n  <dict>${vars}</dict>\n`;
  return `<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
  <key>Label</key><string>${LABEL}</string>
  <key>ProgramArguments</key>
  <array><string>/bin/sh</string><string>${esc(script)}</string></array>
  <key>StartCalendarInterval</key>
  <dict><key>Day</key><integer>1</integer><key>Hour</key><integer>7</integer><key>Minute</key><integer>0</integer></dict>
${env}  <key>StandardOutPath</key><string>${esc(log)}</string>
  <key>StandardErrorPath</key><string>${esc(log)}</string>
</dict>
</plist>
`;
}

const target = () => path.join(os.homedir(), 'Library', 'LaunchAgents', `${LABEL}.plist`);
const uid = () => String(process.getuid());

export function main(argv) {
  const [cmd] = argv;
  if (cmd === 'plist' && argv.length === 1) return plist();
  if (cmd === 'install' && argv.length === 1) {
    const problem = mainCheckoutProblem(SCRIPT());
    if (problem) throw new Error(problem);
    fs.mkdirSync(universeSupplier().dir(), { recursive: true });
    fs.mkdirSync(path.dirname(target()), { recursive: true });
    fs.writeFileSync(target(), plist());
    try { execFileSync('launchctl', ['bootout', `gui/${uid()}/${LABEL}`], { stdio: 'ignore' }); } catch { /* not loaded */ }
    execFileSync('launchctl', ['bootstrap', `gui/${uid()}`, target()]);
    return `installed ${target()} (monthly, the 1st at 07:00):\n${plist()}`;
  }
  if (cmd === 'remove' && argv.length === 1) {
    try { execFileSync('launchctl', ['bootout', `gui/${uid()}/${LABEL}`], { stdio: 'ignore' }); } catch { /* not loaded */ }
    const had = fs.existsSync(target());
    fs.rmSync(target(), { force: true });
    return had ? `removed ${target()}` : 'nothing installed';
  }
  throw new Error('usage: schedule.mjs plist | install | remove');
}

if (process.argv[1] && import.meta.url === pathToFileURL(process.argv[1]).href) {
  try {
    process.stdout.write(`${main(process.argv.slice(2))}\n`);
  } catch (e) {
    console.error(e.message);
    process.exit(1);
  }
}
