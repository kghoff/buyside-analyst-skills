"""The monthly job's sequence (monthly.sh), with every step faked in a copy of the repo layout: the screen runs only
after a good refresh, the workbook is copied over only when verify passed, a skipped build (Excel open) is not a
failure, and the exit code says which step failed (launchd's log is all the user sees of an unattended run)."""
import os
import shutil
import subprocess

import pytest

SCRIPT = os.path.join(os.path.dirname(os.path.realpath(__file__)), "..", "scripts", "monthly.sh")
PY_FAKE = """import json, os, sys
name = os.path.basename(sys.argv[0])[:-3]
open(os.environ["FAKE_LOG"], "a").write(name + " " + " ".join(sys.argv[1:]) + "\\n")
if name == "build" and not os.environ.get("RC_build"):
    print(json.dumps({"skipped": "Excel has it open"} if os.environ.get("SKIP") else {"sha": "abc123", "out": "o"}))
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
    for n in ("build", "verify", "copyover", "note"):
        (sc / f"{n}.py").write_text(PY_FAKE)
    (mm / "refresh_universe.mjs").write_text(NODE_FAKE)
    (root / "lib" / "settings.py").write_text(f"print({str(tmp_path / 'rd')!r})\n")
    return tmp_path


def run(tmp, **env):
    log = tmp / "calls.log"
    log.write_text("")
    p = subprocess.run(["/bin/sh", str(tmp / "repo" / "skills" / "market-momentum" / "scripts" / "monthly.sh")],
                       capture_output=True, text=True, env={**os.environ, "FAKE_LOG": str(log), **env})
    return p, [line.split(" ")[0] for line in log.read_text().splitlines()], log.read_text()


def test_all_steps_in_order(repo):
    p, steps, raw = run(repo)
    assert p.returncode == 0, p.stdout + p.stderr
    assert steps == ["refresh", "build", "verify", "copyover", "note"]
    rd = str(repo / "rd")
    assert "refresh --scheduled" in raw and f"build --scheduled --work {rd}/_market/work/market-momentum" in raw
    assert f"--workbook {rd}/_market.xlsx" in raw and "--sha abc123" in raw, "copyover gets the build's sha"
    assert f"--out-dir {rd}/_market/notes" in raw
    assert "5/5 note" in p.stdout and "done" in p.stdout


def test_failed_refresh_stops_the_screen(repo):
    p, steps, _ = run(repo, RC_refresh="1")
    assert p.returncode == 1 and steps == ["refresh"] and "refresh failed" in p.stdout


def test_skipped_build_is_not_a_failure(repo):
    p, steps, _ = run(repo, SKIP="1")
    assert p.returncode == 0 and steps == ["refresh", "build"] and "skipped: Excel has it open" in p.stdout


def test_failed_build_stops(repo):
    p, steps, _ = run(repo, RC_build="2")
    assert p.returncode == 2 and steps == ["refresh", "build"]


def test_no_copy_over_when_verify_fails(repo):
    p, steps, _ = run(repo, RC_verify="1")
    assert p.returncode == 1 and steps == ["refresh", "build", "verify"] and "not touched" in p.stdout


def test_refused_copy_over_skips_the_note(repo):
    # a workbook saved during the run is never overwritten, and no note describes a screen that is not in it
    p, steps, _ = run(repo, RC_copyover="1")
    assert p.returncode == 1 and steps == ["refresh", "build", "verify", "copyover"]
