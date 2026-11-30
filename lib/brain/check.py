"""Checks the brain (manual/brain.md › Entry format; Who may write what).
  python3 lib/brain/check.py --ticker-dir DIR [--model M.xlsx] [--before SNAPSHOT --writer librarian|pitch]
With --before, only the bullets the writer added or changed are checked (the rest passed when they were written; a
plate copied in at backfill is the pitch analyst's and was checked by write-pitch), and the writer's changes are held
to the permissions table. Prints one problem per line, or "brain OK"; exit 1 on any problem."""
import argparse
import os
import re
import sys
import zipfile
from collections import Counter

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pages  # noqa: E402

BULLET = re.compile(r"^\s*- (.*)$")
DATED = re.compile(r"^\[(\d{4}-\d{2}-\d{2})\]")
FILE_ANCHOR = re.compile(r"\[([^\[\]]+?\.md):(\d+)(?:-(\d+))?\]")
CELL_ANCHOR = re.compile(r"\[([A-Za-z][\w &'-]*?)!\$?[A-Z]{1,3}\$?\d+(?::\$?[A-Z]{1,3}\$?\d+)?\]")
CALC = re.compile(r"\(calc:(?:[^()]|\([^()]*\))*\)")
QUOTE = re.compile(r'"([^"]{4,})"')
NUMBER = re.compile(r"(?<![\w.])-?\$?\d[\d,]*(?:\.\d+)?%?")
# Not numbers in the R-900 sense: ISO dates, rule ids, and a bare year (a period label, not a figure).
NOT_NUMBERS = [re.compile(r"\d{4}-\d{2}-\d{2}"), re.compile(r"\bR-\d{3}\b"),
               re.compile(r"(?<![\w.$,-])(?:19|20)\d{2}(?![\d.,%\w])")]
TIMELINE = ["debate.md", "guidance.md", "management.md", "catalysts.md"]
LIBRARIAN_PAGES = {"debate.md", "guidance.md", "management.md", "catalysts.md", "index.md", "plate.md"}
LIBRARIAN_DIRS = ("drivers" + os.sep, "sources" + os.sep)
PITCH_PAGES = {"plate.md", "thesis.md"}
CODE_FILES = {"_ingested.json"}


def _read(p):
    with open(p, encoding="utf-8", errors="replace") as f:
        return f.read()


def _norm(s):
    s = s.replace("’", "'").replace("‘", "'").replace("“", '"').replace("”", '"')
    s = s.replace("*", "")
    return re.sub(r"\s+", " ", s).strip()


def _nums(s):
    """Numbers as they would be printed, without $ , % and sign: '-$1,234.5%' -> '1234.5'. The sign is dropped
    because filings print negatives as (5%) or 'down 5%'."""
    for rx in NOT_NUMBERS:
        s = rx.sub(" ", s)
    return {n.replace("$", "").replace(",", "").rstrip("%").lstrip("-") for n in NUMBER.findall(s)}


def _lines(root, rel, a, b):
    p = os.path.join(root, rel)
    if not os.path.isfile(p):
        return None
    ls = _read(p).splitlines()
    b = b or a
    return None if a < 1 or b < a or b > len(ls) else ls[a - 1:b]


def _entry_problems(root, page, text, sheets, timeline):
    probs = []
    where = f"{page}: {text[:60]}"
    if timeline and not DATED.match(text):
        probs.append(f"{where}: no [YYYY-MM-DD] date")
    files = FILE_ANCHOR.findall(text)
    cells = CELL_ANCHOR.findall(text)
    calc = CALC.search(text)
    if not files and not cells and not calc:
        probs.append(f"{where}: no anchor")
    cited = []
    for rel, a, b in files:
        got = _lines(root, rel, int(a), int(b) if b else None)
        if got is None:
            probs.append(f"{where}: anchor {rel}:{a}{'-' + b if b else ''} - no such file or line {a}"
                         f"{'-' + b if b else ''}")
        else:
            cited.append(" ".join(got))
    if sheets is not None:
        for sh in cells:
            if sh not in sheets:
                probs.append(f"{where}: anchor sheet {sh} is not in the model")
    src = _norm(" ".join(cited))
    body = _norm(text)
    for q in QUOTE.findall(body):
        if cited and _norm(q) not in src:
            probs.append(f"{where}: quote not verbatim at its anchor: \"{q[:40]}\"")
    if cited and not calc and not cells:
        stripped = FILE_ANCHOR.sub("", DATED.sub("", body))
        for n in sorted(_nums(stripped) - _nums(src)):
            probs.append(f"{where}: number {n} is not on its cited line")
    return probs


def _bullets(path):
    if not os.path.isfile(path):
        return []
    return [m.group(1) for m in map(BULLET.match, _read(path).splitlines()) if m]


def _targets(b):
    out = [(p, True) for p in TIMELINE] + [("plate.md", False)]
    for sub in ("drivers", "sources"):
        d = os.path.join(b, sub)
        if os.path.isdir(d):
            out += [(os.path.join(sub, f), sub == "drivers") for f in sorted(os.listdir(d)) if f.endswith(".md")]
    return out


def entries(root, sheets=None, since=None):
    """Every bullet on the pages that hold facts; with `since` (a snapshot of Brain/), only bullets added or changed
    after it."""
    b = os.path.join(root, "Brain")
    probs = []
    for page, timeline in _targets(b):
        old = Counter(_bullets(os.path.join(since, page))) if since else Counter()
        for text in _bullets(os.path.join(b, page)):
            if old[text]:
                old[text] -= 1
                continue
            probs += _entry_problems(root, page, text, sheets, timeline)
    return probs


def sheets_of(model):
    with zipfile.ZipFile(model) as z:
        wb = z.read("xl/workbook.xml").decode()
    return set(re.findall(r'<sheet [^>]*name="([^"]+)"', wb))


def _conclusions(path):
    t = _read(path) if os.path.isfile(path) else ""
    return t.split("## Current conclusions", 1)[1].split("\n## ", 1)[0] if "## Current conclusions" in t else ""


def _files(d):
    out = {}
    for base, _, fs in os.walk(d):
        for f in fs:
            p = os.path.join(base, f)
            with open(p, "rb") as fh:
                out[os.path.relpath(p, d)] = fh.read()
    return out


def permissions(before, after, writer):
    probs = []
    old, new = _files(before), _files(after)
    for rel in sorted(set(old) - set(new)):
        probs.append(f"{writer} removed {rel} (nothing in the brain is deleted)")
    changed = sorted(r for r in set(old) | set(new) if old.get(r) != new.get(r) and r in new and r not in CODE_FILES)
    if writer == "librarian":
        if _conclusions(os.path.join(before, "plate.md")) != _conclusions(os.path.join(after, "plate.md")):
            probs.append("librarian changed plate.md's Current conclusions")
        if old.get("thesis.md") != new.get("thesis.md"):
            probs.append("librarian changed thesis.md")
        for rel in changed:
            if rel not in LIBRARIAN_PAGES | {"thesis.md"} and not rel.startswith(LIBRARIAN_DIRS):
                probs.append(f"librarian changed {rel}, which is not its page")
    elif writer == "pitch":
        olds = {v["n"]: v["text"].strip() for v in pages.versions(before)}
        news = {v["n"]: v["text"].strip() for v in pages.versions(after)}
        for n, t in olds.items():
            if news.get(n) != t:
                probs.append(f"thesis version v{n} was edited or removed")
        if pages.read_position(before) != pages.read_position(after):
            probs.append("the position block is the user's: the pitch may not change it")
        for rel in changed:
            if rel not in PITCH_PAGES:
                probs.append(f"pitch changed {rel}, which is the librarian's or code's")
    return probs


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--ticker-dir", required=True)
    ap.add_argument("--model")
    ap.add_argument("--before")
    ap.add_argument("--writer", choices=["librarian", "pitch"])
    a = ap.parse_args()
    if a.before and not a.writer:
        ap.error("--before needs --writer")
    probs = entries(a.ticker_dir, sheets_of(a.model) if a.model else None, since=a.before)
    if a.before:
        probs += permissions(a.before, os.path.join(a.ticker_dir, "Brain"), a.writer)
    print("\n".join(probs) if probs else "brain OK")
    sys.exit(1 if probs else 0)


if __name__ == "__main__":
    main()
