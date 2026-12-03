#!/usr/bin/env node
// The monthly universe snapshot and momentum screen as a scheduled job on this machine: a user launchd job on macOS, a
// Task Scheduler task on Windows. Claude's cloud schedules cannot reach the local research folder, so the job runs
// here. It fires on the 1st of each month at 07:00 local time; a machine that was asleep runs it on wake (launchd's
// behaviour; StartWhenAvailable on Windows). The job runs market-momentum's monthly.sh (the universe refresh, the
// momentum screen, then market-model): the refresh skips when a snapshot is under 25 days old, so a double run is
// harmless. It logs to <research_dir>/_market/refresh.log, beside the universe folder.
// usage: node schedule.mjs show       print the job (nothing installed); `plist` is the old name and still works
//        node schedule.mjs install    macOS: write ~/Library/LaunchAgents/<LABEL>.plist and load it
//                                     Windows: write <research_dir>/_market/<LABEL>.task.xml and register it with schtasks
//        node schedule.mjs remove     unload / unregister it and delete the file
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { execFileSync } from 'node:child_process';
import { fileURLToPath, pathToFileURL } from 'node:url';
import { universeSupplier } from '../../../lib/marketdata/universe.mjs';

export const LABEL = 'com.buyside-analyst.universe-refresh';   // generic: no user name (house rule)
const esc = (s) => String(s).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;');
const SCRIPT = () => fs.realpathSync(path.join(path.dirname(fileURLToPath(import.meta.url)), '..', '..', 'market-momentum',
  'scripts', 'monthly.sh'));
const LOG = () => path.join(universeSupplier().dir(), '..', 'refresh.log');
// The python3 the job's steps run (python.org's framework install, then /usr/local/bin's link to it): launchd's PATH
// would otherwise find only /usr/bin/python3, which lacks openpyxl.
const PYTHON_DIRS = ['/Library/Frameworks/Python.framework/Versions/Current/bin', '/usr/local/bin'];

const executable = (f) => {
  try {
    fs.accessSync(f, fs.constants.X_OK);
    return fs.statSync(f).isFile();
  } catch {
    return false;
  }
};

// The node the job runs: the first on PATH that is not inside a Homebrew Cellar folder (/opt/homebrew/bin/node, a link
// that survives `brew upgrade`, rather than /opt/homebrew/Cellar/node/<version>/bin/node, which the upgrade deletes);
// a Cellar one only when PATH has nothing else; the running node when PATH has none.
export function findNode(envPath = process.env.PATH ?? '', platform = process.platform) {
  const exe = platform === 'win32' ? 'node.exe' : 'node';
  const found = envPath.split(path.delimiter).filter(Boolean).map((d) => path.join(d, exe)).filter(executable);
  return found.find((f) => !f.split(path.sep).includes('Cellar')) ?? found[0] ?? process.execPath;
}

// Windows: the Git Bash that runs monthly.sh (Claude Code's own shell on Windows). CLAUDE_CODE_GIT_BASH_PATH when the
// user set it, else a bash.exe on PATH that is Git's (System32's bash.exe is WSL, which cannot see this machine's
// Python), else Git's usual install folders. null when none.
export function findBash(env = process.env) {
  const cands = [env.CLAUDE_CODE_GIT_BASH_PATH];
  cands.push(...(env.PATH ?? '').split(path.delimiter).filter(Boolean).map((d) => path.join(d, 'bash.exe')));
  for (const v of ['ProgramFiles', 'ProgramFiles(x86)']) if (env[v]) cands.push(path.join(env[v], 'Git', 'bin', 'bash.exe'));
  if (env.LOCALAPPDATA) cands.push(path.join(env.LOCALAPPDATA, 'Programs', 'Git', 'bin', 'bash.exe'));
  return cands.find((f) => f && !/[\\/]system32[\\/]/i.test(f) && executable(f)) ?? null;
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

export function plist({ node = findNode(), script = SCRIPT(), log = LOG(), settings = process.env.BUYSIDE_SETTINGS ?? null } = {}) {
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

// A Windows path as Git Bash reads it inside single quotes (C:/Research/... is accepted; backslashes would be escapes).
const bashPath = (p) => path.win32.resolve(p).replace(/\\/g, '/').replace(/'/g, "'\\''");   // win32: a C:\ path is absolute on every host

// The Task Scheduler job (schtasks /Create /XML). Git Bash runs monthly.sh as a login shell, so the user's PATH and
// ~/bin (the python3 shim) are there; the log is appended the way launchd's StandardOutPath does. StartWhenAvailable
// runs a missed 07:00 when the machine wakes; one instance at a time.
export function taskXml({ bash = findBash() ?? 'C:\\Program Files\\Git\\bin\\bash.exe', script = SCRIPT(), log = LOG(),
  settings = process.env.BUYSIDE_SETTINGS ?? null } = {}) {
  const pre = settings ? `export BUYSIDE_SETTINGS='${bashPath(settings)}'; ` : '';
  const cmd = `${pre}sh '${bashPath(script)}' >> '${bashPath(log)}' 2>&1`;
  return `<?xml version="1.0" encoding="UTF-16"?>
<Task version="1.2" xmlns="http://schemas.microsoft.com/windows/2004/02/mit/task">
  <RegistrationInfo><Description>${LABEL}: the monthly universe snapshot, momentum screen and market model (buyside-analyst-skills)</Description></RegistrationInfo>
  <Triggers>
    <CalendarTrigger>
      <StartBoundary>2026-01-01T07:00:00</StartBoundary>
      <Enabled>true</Enabled>
      <ScheduleByMonth>
        <DaysOfMonth><Day>1</Day></DaysOfMonth>
        <Months><January/><February/><March/><April/><May/><June/><July/><August/><September/><October/><November/><December/></Months>
      </ScheduleByMonth>
    </CalendarTrigger>
  </Triggers>
  <Principals><Principal id="Author"><LogonType>InteractiveToken</LogonType><RunLevel>LeastPrivilege</RunLevel></Principal></Principals>
  <Settings>
    <MultipleInstancesPolicy>IgnoreNew</MultipleInstancesPolicy>
    <DisallowStartIfOnBatteries>false</DisallowStartIfOnBatteries>
    <StopIfGoingOnBatteries>false</StopIfGoingOnBatteries>
    <StartWhenAvailable>true</StartWhenAvailable>
    <ExecutionTimeLimit>PT3H</ExecutionTimeLimit>
    <Enabled>true</Enabled>
  </Settings>
  <Actions Context="Author">
    <Exec>
      <Command>${esc(bash)}</Command>
      <Arguments>-l -c "${esc(cmd)}"</Arguments>
    </Exec>
  </Actions>
</Task>
`;
}

// The task file's bytes: schtasks /XML refuses UTF-8 ("unable to switch the encoding"); it reads UTF-16 with a BOM.
export const taskFile = (xml) => Buffer.from(`\uFEFF${xml}`, 'utf16le');

const plistTarget = () => path.join(os.homedir(), 'Library', 'LaunchAgents', `${LABEL}.plist`);
const taskTarget = () => path.join(universeSupplier().dir(), '..', `${LABEL}.task.xml`);
const uid = () => String(process.getuid());

export function main(argv, { platform = process.platform } = {}) {
  const [cmd] = argv;
  const win = platform === 'win32';
  if ((cmd === 'show' || cmd === 'plist') && argv.length === 1) return win ? taskXml() : plist();
  if (cmd === 'install' && argv.length === 1) {
    const problem = mainCheckoutProblem(SCRIPT());
    if (problem) throw new Error(problem);
    fs.mkdirSync(universeSupplier().dir(), { recursive: true });
    if (win) {
      if (!findBash()) throw new Error('Git Bash not found (Claude Code on Windows runs in it): install Git for Windows, or set CLAUDE_CODE_GIT_BASH_PATH to its bash.exe');
      fs.writeFileSync(taskTarget(), taskFile(taskXml()));
      try {
        execFileSync('schtasks', ['/Create', '/F', '/TN', LABEL, '/XML', taskTarget()], { stdio: 'pipe' });
      } catch (e) {   // say schtasks's own reason, not just "Command failed"
        throw new Error(`schtasks could not register ${LABEL}: ${`${e.stdout ?? ''}${e.stderr ?? ''}`.trim() || e.message}`);
      }
      return `installed Task Scheduler task ${LABEL} from ${taskTarget()} (monthly, the 1st at 07:00):\n${taskXml()}`;
    }
    fs.mkdirSync(path.dirname(plistTarget()), { recursive: true });
    fs.writeFileSync(plistTarget(), plist());
    try { execFileSync('launchctl', ['bootout', `gui/${uid()}/${LABEL}`], { stdio: 'ignore' }); } catch { /* not loaded */ }
    execFileSync('launchctl', ['bootstrap', `gui/${uid()}`, plistTarget()]);
    return `installed ${plistTarget()} (monthly, the 1st at 07:00):\n${plist()}`;
  }
  if (cmd === 'remove' && argv.length === 1) {
    if (win) {
      let had = false;
      try { execFileSync('schtasks', ['/Delete', '/F', '/TN', LABEL], { stdio: 'pipe' }); had = true; } catch { /* not registered */ }
      had = fs.existsSync(taskTarget()) || had;
      fs.rmSync(taskTarget(), { force: true });
      return had ? `removed Task Scheduler task ${LABEL}` : 'nothing installed';
    }
    try { execFileSync('launchctl', ['bootout', `gui/${uid()}/${LABEL}`], { stdio: 'ignore' }); } catch { /* not loaded */ }
    const had = fs.existsSync(plistTarget());
    fs.rmSync(plistTarget(), { force: true });
    return had ? `removed ${plistTarget()}` : 'nothing installed';
  }
  throw new Error('usage: schedule.mjs show | install | remove');
}

if (process.argv[1] && import.meta.url === pathToFileURL(fs.realpathSync(process.argv[1])).href) {
  try {
    process.stdout.write(`${main(process.argv.slice(2))}\n`);
  } catch (e) {
    console.error(e.message);
    process.exit(1);
  }
}
