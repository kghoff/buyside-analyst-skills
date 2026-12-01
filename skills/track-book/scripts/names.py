"""Who is in the book (spec 4, BK-5): every folder under research_dir whose Brain/thesis.md has a thesis version.
Which model each one uses (P-8): <research_dir>/_book/models.json (the user's) first, else locate_model.py."""
import json
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.realpath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
sys.path.insert(0, os.path.join(REPO, "lib", "brain"))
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
    p = subprocess.run([sys.executable, LOCATE, "--ticker", t], capture_output=True, text=True, timeout=300)
    try:
        return json.loads(p.stdout)
    except json.JSONDecodeError:
        return {"status": "build"}


def models(rd, tickers, locate=locate):
    path = os.path.join(rd, "_book", "models.json")
    mine = json.load(open(path)) if os.path.exists(path) else {}
    out = {}
    for t in tickers:
        if mine.get(t):
            out[t] = {"model": mine[t], "how": "models.json"}
            continue
        r = locate(t)
        out[t] = ({"model": r["model"], "how": "locate_model"} if r.get("status") == "found" else
                  {"model": None, "how": "no model found (run the chain, or add it to _book/models.json)"})
    return out
