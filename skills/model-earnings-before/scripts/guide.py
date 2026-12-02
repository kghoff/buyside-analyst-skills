# skills/model-earnings-before/scripts/guide.py
"""The current guide (R-160): the latest range the company gave for this fiscal year and for the quarter being
reported, for each metric research-filings tracks as a guidance block.

Source: <research>/Filings Research/_work/readers/*/guidance.csv (research-filings' readers write one per slice;
model-update adds readers/update_<quarter>/guidance.csv after each print), filtered by model_handoff.json's
'guidance' specs (names, basis, scale). The same files and filter feed Filings Charts' 'Guidance vs actual' blocks
(research-filings handoff.guide_paths; the idea is copied here, not imported: skills stay separate). Filings Charts
shows completed years only, so the current year's guide is read from the files, never from the tab.

Only what a document said by today counts; the latest date wins, a hard guide (release) beats a soft one (call,
deck) the same day. No folder, no specs or no matching row: no guide ("no current guide found"); never invented."""
import csv
import glob
import json
import os
import re

NONE = "no current guide found"
FY_RE = re.compile(r"^\s*(?:FY)?\s*(\d{4})\s*$", re.I)
Q_RE = re.compile(r"^\s*(?:Q([1-4])|([1-4])Q)\s*(?:FY)?\s*'?(\d{2}|\d{4})\s*$", re.I)


def _num(s):
    try:
        return float(str(s).replace(",", ""))
    except (TypeError, ValueError):
        return None


def _cons(spec, unit):
    """The Consensus tab's mean this guided metric compares with ('rev' / 'eps'), or None. Revenue only when the
    guide is in millions, the Consensus tab's revenue unit."""
    words = " ".join([spec.get("key", ""), spec.get("title", ""), str((spec.get("actual") or {}).get("metric", ""))]).lower()
    if "eps" in words or "per share" in words:
        return "eps"
    if spec.get("key", "").lower() in ("revenue", "rev", "sales", "net sales") or re.search(r"\|\s*(total )?(net )?"
                                                                                           r"(revenue|sales)s?\s*$", words):
        return "rev" if "m" in unit.lower() else None
    return None


def current(root, fy, quarter, today):
    """{status, source (the readers folder, relative to root) or None, guides: [{key, title, metric, unit, basis,
    period ('FY2026' / 'Q4 26'), kind ('fy' / 'q'), low, high (in the block's unit), printed (low, high as the
    document printed them), scale, date, hard, source (the document), file (the csv, relative to root),
    cons ('rev_fy' / 'eps_q' / ... or None)}]}. fy: MOD's fiscal-year label ('2026E'); quarter: MOD's ('Q4 26E')."""
    work = os.path.join(root, "Filings Research", "_work")
    hp = os.path.join(work, "model_handoff.json")
    if not os.path.exists(hp):
        return {"status": f"{NONE} (no Filings Research/_work/model_handoff.json: run /research-filings)",
                "source": None, "guides": []}
    specs = json.load(open(hp)).get("guidance") or []
    year = int(fy[:4])
    qn, qy = int(quarter[1]), int(quarter.split()[1][:2])
    best = {}
    for p in sorted(glob.glob(os.path.join(work, "readers", "*", "guidance.csv"))):
        with open(p, newline="", encoding="utf-8") as f:
            rows = list(csv.DictReader(f))
        for g in rows:
            date = (g.get("date") or "").strip()
            if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", date) or date > today:
                continue
            lo, hi = _num(g.get("low")), _num(g.get("high"))
            if lo is None and hi is None:
                continue
            lo, hi = (lo if lo is not None else hi), (hi if hi is not None else lo)
            fyt, name = (g.get("fiscal_year") or "").strip(), (g.get("metric") or "").strip()
            mq, my = Q_RE.match(fyt), FY_RE.match(fyt)
            if mq and int(mq.group(1) or mq.group(2)) == qn and int(mq.group(3)[-2:]) == qy:
                kind, period = "q", f"Q{qn} {qy:02d}"
            elif my and int(my.group(1)) == year:
                kind, period = "fy", f"FY{year}"
            else:
                continue
            for s in specs:
                scale = {n.lower(): k for n, k in (s.get("scale") or {}).items()}
                if name.lower() not in {n.lower() for n in s.get("names", [])}:
                    continue
                if (g.get("basis") or "").strip() not in s.get("basis", []):
                    continue
                k = scale.get(name.lower(), 1)
                hard = (g.get("kind") or "").strip() == "hard"
                cand = {"key": s.get("key"), "title": s.get("title") or s.get("key"), "metric": name,
                        "unit": s.get("unit", ""), "basis": g["basis"].strip(), "period": period, "kind": kind,
                        "low": lo * k, "high": hi * k, "printed": (lo, hi), "scale": k, "date": date, "hard": hard,
                        "source": (g.get("source") or "").strip(), "file": os.path.relpath(p, root).replace(os.sep, "/")}
                c = _cons(s, cand["unit"])
                cand["cons"] = f"{c}_{kind}" if c else None
                old = best.get((s.get("key"), period))
                if old is None or (date, hard) > (old["date"], old["hard"]):
                    best[(s.get("key"), period)] = cand
    guides = sorted(best.values(), key=lambda x: (x["kind"] != "q", x["key"] or ""))
    return {"status": "found" if guides else f"{NONE} (nothing for FY{year} or {quarter.rstrip('E')} in the "
                                             "Filings Research guidance data)",
            "source": "Filings Research/_work/readers" if guides else None, "guides": guides}
