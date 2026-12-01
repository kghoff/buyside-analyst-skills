"""Who is in the book (spec 4, BK-5): every folder under research_dir whose Brain/thesis.md has a thesis version.
Which model each one uses (P-8): <research_dir>/_book/models.json (the user's) first, else locate_model.py."""
import json
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.realpath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
sys.path.append(os.path.join(REPO, "lib", "brain"))
import pages  # noqa: E402

LOCATE = os.path.join(REPO, "skills", "model-ratios", "scripts", "locate_model.py")


def pitched(rd):
    out = []
    for t in sorted(os.listdir(rd)):
        b = os.path.join(rd, t, "Brain")
        if t.startswith(("_", ".")) or not os.path.isfile(os.path.join(b, "thesis.md")):
            continue
        if pages.versions(b):
            out.append(t)
    return out


def locate(t):
    try:
        p = subprocess.run([sys.executable, LOCATE, "--ticker", t], capture_output=True, text=True, timeout=300)
        r = json.loads(p.stdout)
    except (subprocess.SubprocessError, OSError, json.JSONDecodeError):
        return {"status": "build"}
    return r if isinstance(r, dict) else {"status": "build"}


def models(rd, tickers, locate=locate):
    path = os.path.join(rd, "_book", "models.json")
    mine = {}
    if os.path.exists(path):
        try:
            mine = {str(k).upper(): v for k, v in json.load(open(path)).items()}
        except (json.JSONDecodeError, AttributeError) as e:     # the user's own file: never guess past it
            raise SystemExit(f"track-book: _book/models.json is not valid JSON: {e}")
    out = {}
    for t in tickers:
        if mine.get(t.upper()):
            p = mine[t.upper()]
            out[t] = ({"model": p, "how": "models.json"} if os.path.exists(p) else   # a typo is named, never opened
                      {"model": None, "how": "models.json", "why": f"models.json path does not exist: {p}"})
            continue
        r = locate(t)
        out[t] = ({"model": r["model"], "how": "locate_model"} if r.get("status") == "found" else
                  {"model": None, "how": "no model found (run the chain, or add it to _book/models.json)"})
    return out
