"""The monitor's group (spec 4 step 3; P-4): model-momentum's choice, imported live so the two never disagree: the
sub-industry's members besides the stock (share classes folded), stepping up a level when under 3, from the universe
snapshot as it is. Never refreshes the snapshot (about 25 minutes); a stale one only changes who is in the basket, and
the note says so. Prices are not read here: fetch_week.mjs fetches them fresh. Also returns the group's revisions
from the snapshot (model-momentum's group_revisions over the same rows), which the quadrant needs for R-056.

  python3 members.py --ticker T     prints {members, level, code, name, why, extras, folds, snapshot_as_of, stale,
                                    revisions, revisions_counted}; on any failure prints {error, members: []} and
                                    exits 1 (the monitor then runs with no group measures)"""
import argparse
import json
import os
import sys

HERE = os.path.dirname(os.path.realpath(__file__))
# appended, not prepended: model-momentum has its own note.py, which must not shadow this skill's
sys.path.append(os.path.join(HERE, "..", "..", "model-momentum", "scripts"))
import compute  # noqa: E402
import group  # noqa: E402
import momentum as mm  # noqa: E402


def pick(ticker, run=group.node):
    cls = group.classify(ticker, run)
    rc, status, err = run(group.UNIV, "status")
    if rc != 0 or not status:
        raise SystemExit(f"track-monitor: no universe snapshot ({err or 'no answer'}); run /model-momentum {ticker} "
                         "once to take one")
    snap = group.read([], run, prices=False)
    c = group.choose(ticker, cls, set(snap["rows"]), run)
    rows = compute._sub(snap, c["members"], c.get("folded"))
    rev = {k: v for k, v in mm.group_revisions(rows, snap["as_of"]).items() if k != "per"}
    return {"members": c["members"], "level": c["level"], "code": c["code"], "name": c["name"], "why": c["why"],
            "extras": c["extras"], "folds": c["folds"], "snapshot_as_of": status.get("as_of"),
            "stale": bool(status.get("stale")), "revisions": rev, "revisions_counted": rev["counted"]}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--ticker", required=True)
    a = ap.parse_args()
    try:
        out = pick(a.ticker.upper())
    except (SystemExit, Exception) as e:          # anything: the skill always reads members.json
        print(json.dumps({"error": str(e) or type(e).__name__, "members": []}))
        sys.exit(1)
    print(json.dumps(out))


if __name__ == "__main__":
    main()
