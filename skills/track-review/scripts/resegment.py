"""Has the company re-segmented since the last thesis version? (spec 5 step 2) A forecast rolled on segments the model
no longer matches is wrong in a way no later check catches, so a re-segment stops the review before the roll (the
re-segment work, N9, is not built).

usage: python3 resegment.py --ticker-dir <research_dir>/<T> --since YYYY-MM-DD [--update-work <model dir>/_model_work/update]
Prints {"stop": bool, "why": [...]}. Signals:
- a file in <T>/Segment Recasts/ dated after --since (the date in its name, else its modified time);
- a model-update match.json / match_10q.json modified after --since whose no_layout lists a line model-update could
  not place in a column (segment columns it cannot tell apart). Full-year lines match.py parks there before a Q4
  (`annual`: no quarter to go to) are routine and do not count."""
import argparse
import datetime as dt
import glob
import json
import os
import re
import sys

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


def detect(td, since, update_work=None):
    since_d = dt.date.fromisoformat(since)
    why = []
    rd = os.path.join(td, "Segment Recasts")
    if os.path.isdir(rd):
        for p in sorted(glob.glob(os.path.join(rd, "*"))):
            if os.path.isfile(p) and not os.path.basename(p).startswith(".") and _file_date(p) > since_d:
                why.append(f"Segment Recasts/{os.path.basename(p)} is dated {_file_date(p)}, after the last thesis "
                           f"version ({since}): the company has recast its segments")
    if update_work and os.path.isdir(update_work):
        for p in sorted(glob.glob(os.path.join(update_work, "*", "match*.json"))):
            if os.path.basename(p) not in ("match.json", "match_10q.json") or _mdate(p) <= since_d:
                continue
            try:
                with open(p, encoding="utf-8") as f:
                    lines = [x for x in json.load(f).get("no_layout") or [] if not x.get("annual")]
            except (OSError, ValueError, AttributeError):
                continue
            if lines:
                labels = ", ".join(str(x.get("label")) for x in lines)
                q = os.path.basename(os.path.dirname(p))
                why.append(f"/model-update {q} ({os.path.basename(p)}) could not place these lines in the model's "
                           f"columns: {labels}")
    return {"stop": bool(why), "why": why}


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--ticker-dir", required=True)
    ap.add_argument("--since", required=True)
    ap.add_argument("--update-work")
    a = ap.parse_args(argv)
    print(json.dumps(detect(a.ticker_dir, a.since, a.update_work), indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
