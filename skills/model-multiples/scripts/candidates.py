"""Step 4's starting list (C12): the subject's GICS sub-industry and its members, from the repo's GICS layer
(lib/marketdata/gics-cli.mjs; never Wikipedia or the snapshot folder directly). Members include the user's overrides
(`--include-user`): a ticker the user moved out of the group stays out, one moved in comes in, labelled "user".

usage: python3 candidates.py --ticker T --work W        writes W/candidates.json and prints it
Exit 0 with subject.status "not_classified" and no members when the subject is outside the S&P 1500 (Step 4 then uses
research and the web, and the report says so); exit 1 when the GICS layer has no data (its message passed on)."""
import argparse
import json
import os
import subprocess
import sys

# The repo's lib, found through the real path so a symlinked install in the Claude folder still reaches it.
CLI = os.path.join(os.path.dirname(os.path.realpath(__file__)), "..", "..", "..", "lib", "marketdata", "gics-cli.mjs")


def run_cli(*args):
    """(exit code, stdout JSON or None, stderr) from gics-cli.mjs."""
    try:
        p = subprocess.run(["node", CLI, *args], capture_output=True, text=True, timeout=600)
    except FileNotFoundError:
        raise SystemExit("model-multiples: node was not found; the GICS layer needs Node.js on the PATH")
    except subprocess.TimeoutExpired:
        raise SystemExit("model-multiples: the GICS layer did not answer within 10 minutes")
    try:
        out = json.loads(p.stdout) if p.stdout.strip() else None
    except json.JSONDecodeError:
        out = None
    return p.returncode, out, p.stderr.strip()


def candidates(ticker, cli=run_cli):
    t = ticker.upper()
    code, look, err = cli("lookup", t)
    if code != 0 or not look or t not in look:
        raise SystemExit(f"model-multiples: the GICS layer gave no answer for {t}: {err or 'no output'}")
    s = look[t]
    own = s.get("ticker") or t  # the layer's own spelling (BRK-B is answered as BRK.B) is how it lists the subject
    warnings = []
    if s.get("stale"):
        why = f" ({s['stale_reason']})" if s.get("stale_reason") else ""
        warnings.append(f"GICS data is stale{why}; the membership is as of {s.get('as_of')}.")
    if s["status"] == "user":
        warnings.append(f"{t}'s sub-industry is your override: {s.get('note')}.")
    subject = {"ticker": t, "status": s["status"], "sub_industry": s.get("sub_industry"),
               "industry_group": s.get("industry_group"), "as_of": s.get("as_of"), "stale": bool(s.get("stale")),
               "note": s.get("note") or s.get("reason")}
    if s["status"] != "not_classified" and not (s.get("sub_industry") or {}).get("code"):
        warnings.append(f"{t} is in the S&P 1500 but its sub-industry did not join to a GICS code ({s.get('problem')}): "
                        "propose comps from the research and the web, as before GICS existed.")
        return {"subject": subject, "members": [], "warnings": warnings}
    if s["status"] == "not_classified":
        warnings.append(f"{t} is not in the S&P 1500 GICS lists ({s.get('reason')}): "
                        "propose comps from the research and the web, as before GICS existed.")
        return {"subject": subject, "members": [], "warnings": warnings}
    code, mem, err = cli("members", "sub_industry", s["sub_industry"]["code"], "--include-user")
    if code != 0 or not mem:
        raise SystemExit(f"model-multiples: the GICS layer could not list {s['sub_industry']['name']}: {err}")
    members = [{k: m.get(k) for k in ("ticker", "security", "index", "status")}
               for m in mem["members"] if m["ticker"] not in (t, own)]
    return {"subject": subject, "members": members, "warnings": warnings}


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--ticker", required=True)
    ap.add_argument("--work", required=True)
    a = ap.parse_args()
    res = candidates(a.ticker)
    os.makedirs(a.work, exist_ok=True)
    json.dump(res, open(os.path.join(a.work, "candidates.json"), "w"), indent=1)
    json.dump(res, sys.stdout, indent=1)
    print()
