"""Has the company re-segmented since the last thesis version? (spec 5 step 2) A forecast rolled on segments the model
no longer matches is wrong in a way no later check catches, so a re-segment stops the review before the roll until
/model-resegment has carried it into the model.

usage: python3 resegment.py --ticker-dir <research_dir>/<T> --since YYYY-MM-DD [--update-work <model dir>/_model_work/update]
       python3 resegment.py --match <update work>/<Q>/match.json --update-work <model dir>/_model_work/update
Prints {"stop": bool, "why": [...], "warnings": [...]}. Signals:
- a file in <T>/Segment Recasts/ dated on or after --since (the date in its name, else its modified time);
- a model-update release match (match.json) modified on or after --since whose no_layout (lines model-update could
  not place in a column) holds a label that the newest earlier quarter's match.json did not. match.py files every
  line of a table whose columns it cannot tell apart there (a release's US | International | Total revenue table,
  every quarter), so only a NEW label is a re-segment. Labels are compared normalised (lower case, no dates, digits,
  footnote marks or punctuation), so "Balance at June 30, 2026" and "Balance at Sept. 30, 2026" are one line.
  Full-year lines parked before a Q4 (`annual`) never count. No earlier quarter, or one with no unplaceable line at
  all: a warning, not a stop (a first unplaceable table is not evidence of a re-segment).
- a 10-Q / 10-K pass (match_10q.json) only ever warns: filings' tables (rollforwards, buyback months, exhibits) carry
  the period in their labels and change every quarter, and a stopped 10-Q match would block every later review.
The --match form checks one quarter (model-update --stop-on-resegment, before it writes).
A re-segment /model-resegment has already carried into the model is not a stop: recast files and quarters listed in
<model dir>/_model_work/resegment/handled.json (next to --update-work) are skipped, with a warning naming them."""
import argparse
import datetime as dt
import glob
import json
import os
import re
import sys

QUARTER = re.compile(r"^Q([1-4]) (\d{2})$")
MONTHS = (r"\b(?:jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|june?|july?|aug(?:ust)?|sept?(?:ember)?|"
          r"oct(?:ober)?|nov(?:ember)?|dec(?:ember)?)\b\.?")
DATE_WORDS = re.compile(MONTHS + r"(?:\s+\d{1,2})?(?:,?\s+\d{4})?", re.I)
SLASH_DATE = re.compile(r"\d{1,2}/\d{1,2}/\d{2,4}")
FOOTNOTE = re.compile(r"\(\s*\w{1,2}\s*\)|[*\u2020\u2021\u00b9\u00b2\u00b3\u2070-\u209f]")
NAME_DATE = re.compile(r"(\d{4}-\d{2}-\d{2})")


def _mdate(p):
    return dt.date.fromtimestamp(os.path.getmtime(p))


def _file_date(p):
    m = NAME_DATE.search(os.path.basename(p))
    if m:
        try:
            return dt.date.fromisoformat(m.group(1))
        except ValueError:
            pass
    return _mdate(p)


def norm(label):
    """A label without what changes every period: dates, digits, footnote marks, punctuation, case and spacing."""
    t = str(label or "").lower()
    t = SLASH_DATE.sub(" ", t)
    t = DATE_WORDS.sub(" ", t)
    t = FOOTNOTE.sub(" ", t)
    t = re.sub(r"\d+", " ", t)
    t = re.sub(r"[^\w\s]|_", "", t)
    return " ".join(t.split())


def _labels(path):
    try:
        with open(path, encoding="utf-8") as f:
            lines = json.load(f).get("no_layout") or []
    except (OSError, ValueError, AttributeError):
        return None
    return [str(x.get("label")) for x in lines if isinstance(x, dict) and not x.get("annual")]


def _qkey(folder):
    m = QUARTER.match(folder)
    return (int(m.group(2)), int(m.group(1))) if m else None


def _baseline(path, update_work):
    """The same-named match file of the newest quarter folder before this one, or None."""
    q, name = _qkey(os.path.basename(os.path.dirname(path))), os.path.basename(path)
    if q is None or not update_work or not os.path.isdir(update_work):
        return None
    earlier = sorted((k, d) for d in os.listdir(update_work) if (k := _qkey(d)) and k < q
                     and os.path.isfile(os.path.join(update_work, d, name)))
    return os.path.join(update_work, earlier[-1][1], name) if earlier else None


def handled(update_work):
    """(recast file names or stems, quarters) /model-resegment has carried into the model, from its handled.json.
    It records the stems of the recast files its plan and values cite (their Markdown copies under _md/), so a PDF
    and its Markdown twin count as one file."""
    if not update_work:
        return set(), set()
    p = os.path.join(os.path.dirname(os.path.abspath(update_work)), "resegment", "handled.json")
    try:
        entries = json.load(open(p, encoding="utf-8"))
    except (OSError, ValueError):
        return set(), set()
    entries = entries if isinstance(entries, list) else []
    return ({f for e in entries if isinstance(e, dict) for f in e.get("recasts") or []},
            {q for e in entries if isinstance(e, dict) for q in e.get("quarters") or []})


def check_match(path, update_work):
    """One quarter's match file against its baseline: {"stop", "why", "warnings"}."""
    labels = _labels(path)
    q, name = os.path.basename(os.path.dirname(path)), os.path.basename(path)
    out = {"stop": False, "why": [], "warnings": []}
    if not labels:
        return out
    if q in handled(update_work)[1]:
        out["warnings"].append(f"/model-update {q} ({name}): a re-segment /model-resegment has already carried into "
                               f"the model; not a stop")
        return out
    base = _baseline(path, update_work)
    seen = {norm(x) for x in (_labels(base) or [])} - {""} if base else set()
    new = [x for x in labels if norm(x) and norm(x) not in seen]
    if not new:
        return out
    shown = ", ".join(new)
    if base is None or not seen:
        why = "no earlier quarter to compare with" if base is None else \
            f"{os.path.basename(os.path.dirname(base))} had no unplaceable line to compare with"
        out["warnings"].append(f"/model-update {q} ({name}) could not place these lines in the model's columns: "
                               f"{shown}; {why}, so this is not read as a re-segment. Check them")
    elif name != "match.json":
        out["warnings"].append(f"/model-update {q} ({name}, a filing pass) could not place lines the quarter before "
                               f"did not have: {shown}. A filing's tables change every quarter, so this only warns; "
                               f"check them")
    else:
        out["stop"] = True
        out["why"].append(f"/model-update {q} ({name}) found lines it could not place in the model's columns that "
                          f"{os.path.basename(os.path.dirname(base))} did not have: {shown}")
    return out


def detect(td, since, update_work=None):
    since_d = dt.date.fromisoformat(since)
    why, warnings = [], []
    done = handled(update_work)[0]
    rd = os.path.join(td, "Segment Recasts")
    if os.path.isdir(rd):
        for p in sorted(glob.glob(os.path.join(rd, "*"))):
            if not os.path.isfile(p) or os.path.basename(p).startswith(".") or _file_date(p) < since_d:
                continue
            if os.path.basename(p) in done or os.path.splitext(os.path.basename(p))[0] in done:
                warnings.append(f"Segment Recasts/{os.path.basename(p)}: already carried into the model by "
                                f"/model-resegment; not a stop")
                continue
            why.append(f"Segment Recasts/{os.path.basename(p)} is dated {_file_date(p)}, on or after the last "
                       f"thesis version ({since}): the company has recast its segments")
    if update_work and os.path.isdir(update_work):
        for p in sorted(glob.glob(os.path.join(update_work, "*", "match*.json"))):
            if os.path.basename(p) not in ("match.json", "match_10q.json") or _mdate(p) < since_d:
                continue
            r = check_match(p, update_work)
            why += r["why"]
            warnings += r["warnings"]
    return {"stop": bool(why), "why": why, "warnings": warnings}


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--ticker-dir")
    ap.add_argument("--since")
    ap.add_argument("--update-work")
    ap.add_argument("--match")
    a = ap.parse_args(argv)
    if a.match:
        r = check_match(a.match, a.update_work)
    elif a.ticker_dir and a.since:
        r = detect(a.ticker_dir, a.since, a.update_work)
    else:
        ap.error("give --ticker-dir and --since, or --match")
    print(json.dumps(r, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
