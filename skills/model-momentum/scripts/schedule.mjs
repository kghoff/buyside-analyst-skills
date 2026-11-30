#!/usr/bin/env node
// The monthly universe snapshot as a user launchd job (macOS). Claude's cloud schedules cannot reach the local
// research folder, so the job runs on this Mac. It fires on the 1st of each month at 07:00 local time; a Mac that was
// asleep runs it on wake. The refresh itself skips when a snapshot is under 25 days old, so a double run is harmless.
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

export function plist({ node = process.execPath, script = fs.realpathSync(path.join(path.dirname(fileURLToPath(import.meta.url)),
  'refresh_universe.mjs')), log = path.join(universeSupplier().dir(), 'refresh.log'), settings = process.env.BUYSIDE_SETTINGS ?? null } = {}) {
  // a settings path other than the default goes with the job, made absolute (launchd starts in /)
  const env = settings ? `  <key>EnvironmentVariables</key>\n  <dict><key>BUYSIDE_SETTINGS</key><string>${esc(path.resolve(settings))}</string></dict>\n` : '';
  return `<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
  <key>Label</key><string>${LABEL}</string>
  <key>ProgramArguments</key>
  <array><string>${esc(node)}</string><string>${esc(script)}</string><string>--scheduled</string></array>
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
