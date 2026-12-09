"""How much of the model can be built from what extract.py read. usage: python3 plan_build.py --work <work dir>

build.py needs a 10-K and Q1-Q3 10-Qs for every year it builds and stops on the first gap. /financial-model never
stops there: it builds the most recent unbroken run of years and names the rest in its report.

Prints JSON: {"years": N (pass as build.py --years), "last_fy": 2025 (the newest 10-K that was read),
              "stopped_at": [the periods that end the run], "stopped_unread": [those of them extract could not read;
              the rest were never filed or not collected, e.g. a young company],
              "unread_recent": [unread periods after last_fy: an unread newest 10-K means the model ends a year early],
              "untied": {period: reasons} inside the built years, "unread": {period: reasons}}"""
import argparse, json, os


def plan(P, want=10):
    per, unread = P.get("periods", {}), P.get("unread", {})
    fys = sorted(2000 + int(k[3:]) for k in per if k.startswith("FY"))
    if not fys:
        return {"years": 0, "last_fy": None, "stopped_at": [], "stopped_unread": [], "unread_recent": [], "untied": {}, "unread": unread}
    last, years, stopped = fys[-1], 0, []
    for y in range(last, last - want, -1):
        need = [f"Q{q} {y % 100:02d}" for q in (1, 2, 3)] + [f"FY {y % 100:02d}"]
        gaps = [k for k in need if k not in per]
        if gaps:
            stopped = gaps
            break
        years += 1
    built = {f"{y % 100:02d}" for y in range(last - years + 1, last + 2)}     # the built years plus the current partial year
    return {"years": years, "last_fy": last, "stopped_at": stopped, "stopped_unread": [k for k in stopped if k in unread],
            "unread_recent": [k for k in unread if 2000 + int(k[3:]) > last],
            "untied": {k: v for k, v in P.get("untied", {}).items() if k[3:] in built}, "unread": unread}


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("--work", required=True)
    a = ap.parse_args()
    print(json.dumps(plan(json.load(open(os.path.join(a.work, "periods.json"), encoding="utf-8"))), indent=1))
