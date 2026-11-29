"""The C12 gate before Step 5: every member of the subject's sub-industry is a comp or pruned with a reason, the group
labels say which comps are sub-industry peers and which look-alikes, and comps.json is for today's sub-industry.

usage: python3 comps_check.py --work W     prints one problem per line, or "comps OK"; exit 1 on any problem"""
import argparse
import json
import os
import re
import sys

SUB, LOOK = "Sub-industry: ", "Look-alike: "


def norm(t):
    """The GICS layer's spelling of a ticker (mirrors dotTicker in lib/marketdata/util.mjs), for comparing only."""
    return re.sub(r"^([A-Z0-9]+)-([A-Z])$", r"\1.\2", str(t).strip().upper())


def check(comps, cand):
    """[problem, ...] for comps.json against candidates.json ([] = pass)."""
    out = []
    subj = cand["subject"]
    st = norm(subj["ticker"])
    members = {norm(m["ticker"]) for m in cand["members"]}
    kept = {}
    for c in comps.get("comps", []):
        t = norm(c["ticker"])
        if t in kept:
            out.append(f"{t} is listed twice in the comps")
        kept.setdefault(t, c)
    pruned = {}
    for p in comps.get("pruned", []):
        t = norm(p["ticker"])
        if t in pruned:
            out.append(f"{t} is listed twice in the pruned list")
        pruned.setdefault(t, p)
    if st in kept:
        out.append(f"the subject {st} is listed as a comp: take it out")
    code = (subj.get("sub_industry") or {}).get("code")
    classified = bool(code)  # the same test candidates.py uses
    if classified:
        saved = (comps.get("gics") or {}).get("code")
        if not comps.get("gics"):
            out.append("comps.json predates GICS (no gics block): propose the comps afresh")
        elif saved != code:
            out.append(f"comps.json is for GICS sub-industry {saved}, but {st} is now in {code} "
                       f"({(subj.get('sub_industry') or {}).get('name')}): propose the comps afresh")
        for t in sorted(members - set(kept) - set(pruned)):
            out.append(f"{t} is in the sub-industry but neither a comp nor pruned: keep it or prune it with a reason")
        for t, c in kept.items():
            g = c.get("group") or ""
            if t in members and not g.startswith(SUB):
                out.append(f"{t} is a sub-industry member: its group must start with '{SUB}' (it is '{g}')")
            if t not in members and g.startswith(SUB):
                out.append(f"{t} is not in the sub-industry: label it '{LOOK}...' (it is '{g}')")
    else:
        for t, c in kept.items():
            if (c.get("group") or "").startswith(SUB):
                out.append(f"{t} is labelled '{SUB}...' but {st} has no sub-industry: label it '{LOOK}...'")
    for t, p in pruned.items():
        if not str(p.get("why") or "").strip():
            out.append(f"{t} is pruned without a reason: say how its business model differs")
        if t in kept:
            out.append(f"{t} is both a comp and pruned")
        if classified and t not in members:
            out.append(f"{t} is pruned but is not a sub-industry member: only members are pruned")
    for t, c in kept.items():
        g = c.get("group") or ""
        if not g.startswith((SUB, LOOK)):
            out.append(f"{t}: its group must start with '{SUB}' or '{LOOK}' (it is '{g}')")
        if g.startswith(LOOK) and not str(c.get("why") or "").strip():
            out.append(f"{t} is a look-alike without a reason: say why the market prices it like the subject")
    for t in comps.get("core", []):
        if norm(t) not in kept:
            out.append(f"core peer {norm(t)} is not among the comps")
    return out


def new_members(comps, cand):
    """Members not in comps.json at all: new since the comps were chosen (Step 4 asks the user about each)."""
    seen = {norm(c["ticker"]) for c in comps.get("comps", [])} | {norm(p["ticker"]) for p in comps.get("pruned", [])}
    return [m["ticker"] for m in cand["members"] if norm(m["ticker"]) not in seen]


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--work", required=True)
    a = ap.parse_args()
    comps = json.load(open(os.path.join(a.work, "comps.json")))
    cand = json.load(open(os.path.join(a.work, "candidates.json")))
    probs = check(comps, cand)
    print("\n".join(probs) if probs else "comps OK")
    sys.exit(1 if probs else 0)
