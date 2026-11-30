"""Step 5: SEC XBRL for the subject and every comp (the comp sheet's second table needs each one), recorded in
comps.json `files`. Reuses, in order: model-industry's <model dir>/Industry P&L/peers/<T>/xbrl.json, then
W/xbrl/<T>.json when under 30 days old; otherwise runs the edgar-xbrl-financials CLI (settings xbrl_cli). A ticker
that fails gets files.<T>.xbrl_error and the run goes on: its cells are n/a with that reason, never estimated.

usage: python3 fetch_xbrl.py --work W --model-dir D      prints {ticker: path or error}"""
import argparse
import json
import os
import subprocess
import sys
import time

sys.path.insert(0, os.path.join(os.path.dirname(os.path.realpath(__file__)), "..", "..", "..", "lib"))
import settings  # noqa: E402

MAX_AGE = 30 * 86400
from quality import MIN_SCHEMA  # noqa: E402  (the SEC tool's schemaVersion quality.py's invested capital needs)


def run_cli(cli, ticker):
    """(json text or None, error or None) from `node cli <ticker> --json`."""
    if not os.path.exists(cli):
        return None, f"the edgar-xbrl-financials CLI is not installed ({cli}); see model-industry's SKILL.md"
    try:
        p = subprocess.run(["node", cli, ticker, "--json"], capture_output=True, text=True, timeout=300)
    except subprocess.TimeoutExpired:
        return None, "the edgar-xbrl-financials CLI timed out after 5 minutes"
    except OSError as e:
        return None, f"could not run node: {e}"
    if p.returncode == 0 and not p.stdout.strip().startswith("{"):
        return None, "the SEC tool printed no JSON"
    if p.returncode != 0:
        lines = [x.strip() for x in p.stderr.splitlines() if x.strip()]
        msg = next((x for x in lines if x.lower().startswith("error")), lines[-1] if lines else f"exit {p.returncode}")
        return None, msg[:200]
    return p.stdout, None


def usable(path):
    try:
        x = json.load(open(path, encoding="utf-8"))
    except (OSError, ValueError):                       # missing, cut off, or not text
        return False
    if not isinstance(x, dict) or not isinstance(x.get("ttm"), dict) or not x["ttm"]:
        return False
    # Written before the SEC tool's schema 11 (employee_related_liabilities): the missing field would read as "the
    # company has none" and leave invested capital too high, so such a file is refetched, never reused.
    if not isinstance(x.get("schemaVersion"), int) or x["schemaVersion"] < MIN_SCHEMA:
        return False
    ann = x.get("annual")
    if not isinstance(ann, dict) or not isinstance(ann.get("income"), dict) or not isinstance(ann.get("balance"), dict):
        return False
    return bool(set(ann["income"]) & set(ann["balance"]))      # a fiscal year with both statements


def fetch(work, model_dir, now=time.time, cli=None, runner=run_cli):
    cfg_p = os.path.join(work, "comps.json")
    cfg = json.load(open(cfg_p))
    cli = cli or settings.xbrl_cli()
    files = cfg.setdefault("files", {})
    out = {}
    for t in [cfg["subject"]] + [c["ticker"] for c in cfg["comps"]]:
        f = files.setdefault(t, {})
        f.pop("xbrl_error", None)
        u = t.upper()                                   # model-industry's peers folder is upper case
        shared = os.path.join(model_dir, "Industry P&L", "peers", u, "xbrl.json")
        own = os.path.join(work, "xbrl", f"{u}.json")
        if usable(shared):
            f["xbrl"] = shared
        elif usable(own) and now() - os.path.getmtime(own) < MAX_AGE:
            f["xbrl"] = own
        else:
            text, err = runner(cli, u)
            if text is not None:
                try:
                    json.loads(text)
                except ValueError:
                    err = "the edgar-xbrl-financials CLI printed text that is not valid JSON"
                else:
                    os.makedirs(os.path.dirname(own), exist_ok=True)
                    tmp = own + ".tmp"                  # a bad pull must not replace or leave a cached file
                    open(tmp, "w", encoding="utf-8").write(text)
                    if usable(tmp):
                        os.replace(tmp, own)
                        f["xbrl"] = own
                    else:
                        os.remove(tmp)
                        err = "the SEC data has no TTM block or no fiscal year with both an income statement and a balance sheet"
            if err:
                f.pop("xbrl", None)
                f["xbrl_error"] = err
                if t == cfg["subject"]:
                    print(f"WARNING: no SEC data for the subject {t}: {err}", file=sys.stderr)
        out[t] = f.get("xbrl") or f"FAILED: {f['xbrl_error']}"
    json.dump(cfg, open(cfg_p, "w"), indent=1)
    return out


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--work", required=True)
    ap.add_argument("--model-dir", required=True)
    a = ap.parse_args()
    json.dump(fetch(a.work, a.model_dir), sys.stdout, indent=1)
    print()
