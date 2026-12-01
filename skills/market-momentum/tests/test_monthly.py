"""The monthly job's sequence (monthly.sh), with every step faked in a copy of the repo layout: the universe refresh
first (its failure stops everything), then the two halves of _market.xlsx, each standing alone (a failed half is
named in the note and the other still lands), each copied over only when its verify passed, a skipped build (Excel
open) is not a failure, and the note says what landed. The exit code says which step failed (launchd's log is all
the user sees of an unattended run)."""
import os
import shutil
import subprocess

import pytest

SCRIPT = os.path.join(os.path.dirname(os.path.realpath(__file__)), "..", "scripts", "monthly.sh")
PY_FAKE = """import json, os, sys
name = PREFIX + os.path.basename(sys.argv[0])[:-3]
open(os.environ["FAKE_LOG"], "a").write(name + " " + " ".join(sys.argv[1:]) + "\\n")
if name.endswith("build") and not os.environ.get("RC_" + name):
    skip = os.environ.get("SKIP") or os.environ.get("SKIP_" + name)
    print(json.dumps({"skipped": "Excel has it open"} if skip else {"sha": "abc123", "out": "o"}))
sys.exit(int(os.environ.get("RC_" + name, "0")))
"""
NODE_FAKE = """import fs from 'node:fs';
fs.appendFileSync(process.env.FAKE_LOG, 'refresh ' + process.argv.slice(2).join(' ') + '\\n');
process.exit(Number(process.env.RC_refresh ?? 0));
"""


@pytest.fixture
def repo(tmp_path):
    root = tmp_path / "repo"
    sc = root / "skills" / "market-momentum" / "scripts"
    mm = root / "skills" / "model-momentum" / "scripts"
    for d in (sc, mm, root / "lib"):
        d.mkdir(parents=True)
    shutil.copy(SCRIPT, sc / "monthly.sh")
    km = root / "skills" / "market-model" / "scripts"
    km.mkdir(parents=True)
    for n in ("build", "verify", "copyover", "note"):
        (sc / f"{n}.py").write_text('PREFIX = ""\n' + PY_FAKE)
    for n in ("build", "verify", "copyover"):
        (km / f"{n}.py").write_text('PREFIX = "mm-"\n' + PY_FAKE)
    (mm / "refresh_universe.mjs").write_text(NODE_FAKE)
    (root / "lib" / "settings.py").write_text(f"print({str(tmp_path / 'rd')!r})\n")
    return tmp_path


def run(tmp, **env):
    log = tmp / "calls.log"
    log.write_text("")
    sh = shutil.which("sh") or "/bin/sh"   # Windows has no /bin/sh path; Git Bash's sh is on PATH
    p = subprocess.run([sh, str(tmp / "repo" / "skills" / "market-momentum" / "scripts" / "monthly.sh")],
                       capture_output=True, text=True, env={**os.environ, "FAKE_LOG": str(log), **env})
    return p, [line.split(" ")[0] for line in log.read_text().splitlines()], log.read_text()


def test_all_steps_in_order(repo):
    p, steps, raw = run(repo)
    assert p.returncode == 0, p.stdout + p.stderr
    assert steps == ["refresh", "build", "verify", "copyover", "mm-build", "mm-verify", "mm-copyover", "note"]
    rd = str(repo / "rd")
    assert "refresh --scheduled" in raw and f"build --scheduled --work {rd}/_market/work/market-momentum" in raw
    assert f"mm-build --scheduled --work {rd}/_market/work/market-model" in raw
    assert f"--workbook {rd}/_market.xlsx" in raw and "--sha abc123" in raw, "copyover gets the build's sha"
    assert f"--publish {rd}/_market/work/market-model/market_now.json --to {rd}/_market/market_now.json" in raw
    note = raw.splitlines()[-1]
    assert f"--out-dir {rd}/_market/notes" in note and f"--market {rd}/_market/work/market-model/market.json" in note
    assert "--no-screen" not in note and "--problem" not in note
    assert "8/8 note" in p.stdout and "done" in p.stdout


def test_failed_refresh_stops_everything(repo):
    p, steps, _ = run(repo, RC_refresh="1")
    assert p.returncode == 1 and steps == ["refresh"] and "refresh failed" in p.stdout


def test_skipped_build_is_not_a_failure(repo):
    # Excel open: both builds skip, nothing is written and no note describes a month that did not land
    p, steps, _ = run(repo, SKIP="1")
    assert p.returncode == 0 and steps == ["refresh", "build", "mm-build"]
    assert "skipped: Excel has it open" in p.stdout and "no note" in p.stdout


def test_one_half_skipped_is_said_in_the_note(repo):
    p, steps, raw = run(repo, **{"SKIP_build": "1"})
    assert p.returncode == 0 and steps == ["refresh", "build", "mm-build", "mm-verify", "mm-copyover", "note"]
    note = raw.splitlines()[-1]
    assert "--no-screen" in note and "--market" in note and "skipped (not a failure)" in note


def test_a_failed_market_half_still_writes_the_note(repo):
    p, steps, raw = run(repo, **{"RC_mm-verify": "1"})
    assert p.returncode == 1 and steps[-1] == "note" and "mm-copyover" not in steps
    assert "copyover" in steps, "the momentum half landed"
    note = raw.splitlines()[-1]
    assert "--problem market-model: verify failed" in note and "--market" not in note and "--no-screen" not in note


def test_a_failed_momentum_half_still_runs_the_market(repo):
    p, steps, raw = run(repo, RC_verify="1")
    assert p.returncode == 1 and "mm-copyover" in steps and steps[-1] == "note" and "copyover" not in steps
    note = raw.splitlines()[-1]
    assert "--no-screen" in note and "--market" in note and "market-momentum: verify failed" in note


def test_failed_build_is_named(repo):
    p, steps, raw = run(repo, RC_build="2")
    assert p.returncode == 2 and steps == ["refresh", "build", "mm-build", "mm-verify", "mm-copyover", "note"]
    assert "market-momentum: the build failed (exit 2)" in raw.splitlines()[-1]


def test_refused_copy_over_is_not_described_as_landed(repo):
    # a workbook saved during the run is never overwritten, and the note does not describe a screen that is not in it
    p, steps, raw = run(repo, RC_copyover="1")
    assert p.returncode == 1 and steps[-1] == "note" and "--no-screen" in raw.splitlines()[-1]
    assert "market-momentum: not copied" in raw.splitlines()[-1]


def test_the_note_failing_is_the_exit_code(repo):
    p, steps, _ = run(repo, RC_note="3")
    assert p.returncode == 3 and steps[-1] == "note" and "the note failed" in p.stdout


def test_both_halves_failed_still_writes_a_note_of_today(repo):
    # neither half landed: the note carries only the problems, with no screen and no market (note.py dates it today,
    # so last month's note is never overwritten)
    p, steps, raw = run(repo, RC_verify="1", **{"RC_mm-build": "1"})
    assert p.returncode == 1 and steps[-1] == "note"
    note = raw.splitlines()[-1]
    assert "--no-screen" in note and "--market" not in note
    assert "market-momentum: verify failed" in note and "market-model: the build failed" in note


def test_an_unpublished_reading_is_said_but_the_tabs_landed(repo):
    # copyover exit 3: the workbook was copied, the reading was not published; the market section is still this
    # month's (the tabs were updated), and the problem is named
    p, steps, raw = run(repo, **{"RC_mm-copyover": "3"})
    assert p.returncode == 3 and steps[-1] == "note"
    note = raw.splitlines()[-1]
    assert "--market" in note and "the reading was not published" in note and "tabs were updated" in note
