"""Checks the brain (manual/brain.md › Entry format; Who may write what).
  python3 lib/brain/check.py --ticker-dir DIR [--model M.xlsx] [--before SNAPSHOT --writer librarian|pitch|postmortem]
Entries are checked on the timeline, driver and source pages. plate.md is checked for permissions only, not
entry by entry: it is the pitch analyst's front page, its numbers checked through the pitch plan by write-pitch's
anchors.py. With --before, only the bullets the writer added or changed are checked (the full check, at lint,
catches entries that went stale), and the writer's changes are held to the permissions table.
Prints one problem per line, or "brain OK"; exit 1 on any problem."""
import argparse
import ast
import html
import os
import re
import sys
import zipfile
from collections import Counter
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import lessons  # noqa: E402
import pages  # noqa: E402
import sweep  # noqa: E402

BULLET = re.compile(r"^\s*- (.*)$")
DATED = re.compile(r"^\[(\d{4}-\d{2}-\d{2})\]")
FILE_ANCHOR = re.compile(r"\[([^\[\]]+?\.md):(\d+)(?:-(\d+))?\]")
CELL_ANCHOR = re.compile(r"\[([A-Za-z][\w &'()-]*?)!\$?[A-Z]{1,3}\$?\d+(?::\$?[A-Z]{1,3}\$?\d+)?\]")
# write-pitch's plate style: (Valuation!B3) or (Short Check!B6-B8, B47; DCF!C18): every item a cell, the first with
# its tab.
PAREN = re.compile(r"\(([^()]+)\)")
CELL_ITEM = re.compile(r"^(?:([A-Za-z][\w &'-]*?)!)?\$?[A-Z]{1,3}\$?\d+(?:[:-]\$?[A-Z]{1,3}\$?\d+)?$")
CALC = re.compile(r"\(calc:((?:[^()]|\([^()]*\))*)\)")
QUOTE = re.compile(r'"([^"]+)"')
MIN_QUOTE = 4
NUMBER = re.compile(r"(?<![\w.])-?\$?\d[\d,]*(?:\.\d+)?%?")
# Not figures in the R-900 sense: ISO dates, rule ids, form names (10-K, 8-K), index names (S&P 500), labels (thesis
# point 2, driver 3, v1), ordinals (1st), quarter labels (3Q26), and a bare year used as a period label.
NOT_NUMBERS = [re.compile(r"\d{4}-\d{2}-\d{2}"), re.compile(r"\bR-\d{3}\b"), re.compile(r"\b\d{1,2}-[KQ]\b"),
               re.compile(r"\bS&P \d+"), re.compile(r"\b(?:thesis point|point|driver)\s*\d+\b", re.I),
               re.compile(r"\bv\d+\b"),
               re.compile(r"\b\d+(?:st|nd|rd|th)\b"), re.compile(r"\b[1-4]Q\d{2}\b"),
               re.compile(r"(?<![\w.$,-])(?:19|20)\d{2}(?![\d%\w]|[.,]\d)")]
# Constants a calc may use without an anchor: halves (a midpoint), quarters, months, three years, percent and units.
CALC_CONSTANTS = {Decimal(x) for x in ("1", "2", "3", "4", "12", "100", "1000", "1000000")}
SUPERSEDED = re.compile(r"^\s*\(superseded \d{4}-\d{2}-\d{2} by .*\)\s*$")
TIMELINE = ["debate.md", "guidance.md", "management.md", "catalysts.md", "assumptions.md", "lessons.md"]
LIBRARIAN_PAGES = {"debate.md", "guidance.md", "management.md", "catalysts.md", "assumptions.md", "index.md", "plate.md"}
LIBRARIAN_DIRS = ("drivers" + os.sep, "sources" + os.sep)
PITCH_PAGES = {"plate.md", "thesis.md"}
POSTMORTEM_PAGES = {"lessons.md", "plate.md"}
CODE_FILES = {"_ingested.json"}


def _read(p):
    with open(p, encoding="utf-8", errors="replace") as f:
        return f.read()


def _norm(s):
    s = s.replace("\u2019", "'").replace("\u2018", "'").replace("\u201c", '"').replace("\u201d", '"')
    s = s.replace("*", "")
    return re.sub(r"\s+", " ", s).strip()


def _strip_labels(s):
    for rx in NOT_NUMBERS:
        s = rx.sub(" ", s)
    return s


def _dec(n):
    """A printed number as a value, without $ , % and sign ('-$1,234.50%' -> 1234.5). The sign is dropped because
    filings print negatives as (5%) or 'down 5%'; trailing zeros do not change a value ($5.2 is $5.20)."""
    return Decimal(n.replace("$", "").replace(",", "").rstrip("%").lstrip("-"))


def _numbers(s):
    """The printed numbers in s, in order, as strings (labels removed)."""
    return NUMBER.findall(_strip_labels(s))


def _nums(s):
    return {_dec(n) for n in _numbers(s)}


def _show(d):
    return format(d.normalize(), "f")


def _inside(rel):
    """The path as cited, normalised; None when it is absolute or climbs out of the ticker folder ('..')."""
    if not rel or os.path.isabs(rel) or rel.startswith(("/", "\\")):
        return None
    n = os.path.normpath(rel).replace(os.sep, "/")
    return None if n == ".." or n.startswith("../") else n


def _lines(root, rel, a, b):
    rel = _inside(rel)
    if rel is None:
        return None
    p = os.path.join(root, rel)
    if not os.path.isfile(p):
        return None
    ls = _read(p).splitlines()
    b = b or a
    return None if a < 1 or b < a or b > len(ls) else ls[a - 1:b]


def _raw_source(rel):
    """An anchor must point at the raw layer: not into the brain, not into a work file (a folder starting with '_'
    other than _md and _web, or a file starting with '_')."""
    rel = _inside(rel)
    if rel is None:
        return False                     # absolute, or outside the ticker folder: not the raw layer
    parts = rel.split("/")
    if parts[0].lower() == "brain" or parts[-1].startswith("_"):   # lower: a case-blind disk finds Brain/
        return False
    return not any(x.startswith("_") and x not in sweep.KEEP_UNDERSCORE for x in parts[:-1])


def _paren_cells(text):
    """Tabs named in write-pitch-style parenthesised cell lists."""
    out = []
    for m in PAREN.finditer(text):
        body = m.group(1).strip()
        if body.startswith("calc:"):
            continue
        items = [x.strip() for x in re.split(r"[,;]", body)]
        ms = [CELL_ITEM.match(x) for x in items]
        if all(ms) and ms[0].group(1):
            out += [x.group(1) for x in ms if x.group(1)]
    return out


OPS = {ast.Add: lambda a, b: a + b, ast.Sub: lambda a, b: a - b, ast.Mult: lambda a, b: a * b,
       ast.Div: lambda a, b: a / b}


def _calc_value(expr):
    """Evaluate a calc safely: numbers and + - * / ( ) only (no names, no exponent or hex literals). Returns the value
    and its operands as printed, each with whether it directly multiplies or divides (a scaling constant may only do
    that)."""
    expr = re.sub(r"(?<=\d),(?=\d{3})", "", expr.replace("$", "").replace("%", "")).strip()
    if re.search(r"[A-Za-z_]", expr):
        raise ValueError("only numbers and + - * / ( ) are allowed")
    node = ast.parse(expr, mode="eval")
    operands = []

    def ev(n, scaling=False):
        if isinstance(n, ast.Expression):
            return ev(n.body)
        if isinstance(n, ast.Constant) and type(n.value) in (int, float):
            operands.append((_dec(expr[n.col_offset:n.end_col_offset]), scaling))
            return float(n.value)
        if isinstance(n, ast.UnaryOp) and isinstance(n.op, (ast.USub, ast.UAdd)):
            v = ev(n.operand, scaling)
            return -v if isinstance(n.op, ast.USub) else v
        if isinstance(n, ast.BinOp) and type(n.op) in OPS:
            s = isinstance(n.op, (ast.Mult, ast.Div))
            return OPS[type(n.op)](ev(n.left, s), ev(n.right, s))
        raise ValueError("only numbers and + - * / ( ) are allowed")

    return ev(node), operands


def _matches_calc(n, results):
    """A text number equals a calc's result rounded to the precision the text shows."""
    shown = _dec(n)
    places = -shown.as_tuple().exponent if shown.as_tuple().exponent < 0 else 0
    return any(abs(Decimal(repr(r)).quantize(Decimal(1).scaleb(-places), rounding=ROUND_HALF_UP)) == shown
               for r in results)


def _entry_problems(root, page, text, sheets, timeline):
    probs = []
    where = f"{page}: {text[:60]}"
    if page == "lessons.md":
        text = lessons.RULES_SEG.sub(r"\1", text)      # the book's words, not a claim about the cited line
    if timeline and not DATED.match(text):
        probs.append(f"{where}: no [YYYY-MM-DD] date")
    files = FILE_ANCHOR.findall(text)
    cells = CELL_ANCHOR.findall(text) + _paren_cells(text)
    calcs = [m.group(1) for m in CALC.finditer(text)]
    if not files and not cells:
        probs.append(f"{where}: no anchor" + (" (a calc needs the anchors of its numbers beside it)" if calcs else ""))
    cited = []
    for rel, a, b in files:
        span = f"{rel}:{a}{'-' + b if b else ''}"
        if not _raw_source(rel):
            probs.append(f"{where}: anchor {span} is not a raw source (the brain and work files are not sources)")
            continue
        got = _lines(root, rel, int(a), int(b) if b else None)
        if got is None:
            probs.append(f"{where}: anchor {span} - no such file or line {a}{'-' + b if b else ''}")
        else:
            cited.append(" ".join(got))
    if sheets is not None:
        for sh in dict.fromkeys(cells):
            if sh not in sheets:
                probs.append(f"{where}: anchor sheet {sh} is not in the model")
    src = _norm(" ".join(cited))
    body = _norm(text)
    for q in QUOTE.findall(body):
        if len(q) >= MIN_QUOTE and cited and _norm(q) not in src:
            probs.append(f"{where}: quote not verbatim at its anchor: \"{q[:40]}\"")
    if not cited or cells:
        return probs                     # a cell's value is not read here (no recalculation of workbooks)
    have = _nums(src)
    have_raw = {_dec(n) for n in NUMBER.findall(src)}      # a calc's operands are read as printed, labels included
    results = []
    for c in calcs:
        try:
            value, operands = _calc_value(c)
        except (ValueError, SyntaxError, ZeroDivisionError, InvalidOperation) as e:
            probs.append(f"{where}: calc '{c.strip()[:40]}' cannot be evaluated ({e})")
            continue
        results.append(value)
        if not any(v in have_raw for v, _ in operands):
            probs.append(f"{where}: calc '{c.strip()[:40]}' has no operand on its cited line")
        for v, scaling in operands:
            if v in have_raw or v == 1 or (scaling and v in CALC_CONSTANTS):
                continue
            probs.append(f"{where}: calc operand {_show(v)} is not on its cited line" +
                         (" (a constant may only multiply or divide)" if v in CALC_CONSTANTS else ""))
    stripped = FILE_ANCHOR.sub("", DATED.sub("", CALC.sub("", body)))
    for n in _numbers(stripped):
        if _dec(n) not in have and not _matches_calc(n, results):
            probs.append(f"{where}: number {_show(_dec(n))} is not on its cited line" +
                         (" nor the calc's result" if calcs else ""))
    return probs


def _bullets(path):
    if not os.path.isfile(path):
        return []
    return [m.group(1) for m in map(BULLET.match, _read(path).splitlines()) if m]


def _targets(b):
    out = [(p, True) for p in TIMELINE]          # plate.md is not entry-checked: see manual/brain.md › Entry format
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
    return {html.unescape(n) for n in re.findall(r'<sheet [^>]*name="([^"]+)"', wb)}


def _conclusions(path):
    t = _read(path) if os.path.isfile(path) else ""
    return t.split("## Current conclusions", 1)[1].split("\n## ", 1)[0] if "## Current conclusions" in t else ""


def _without_section(text, head):
    """The page without one '## ' section (its heading line through the line before the next '## ')."""
    out, skip = [], False
    for ln in text.splitlines():
        if ln.startswith("## "):
            skip = ln.strip() == head
        if not skip:
            out.append(ln)
    return "\n".join(out)


def _nonblank(text):
    return [ln for ln in text.splitlines() if ln.strip()]


def _section(text, head):
    """One '## ' section's lines, heading included ('' when the page has none)."""
    out, inside = [], False
    for ln in text.splitlines():
        if ln.startswith("## "):
            inside = ln.strip() == head
        if inside:
            out.append(ln)
    return "\n".join(out)


def _anchors(bullet):
    return [m.group(0) for m in FILE_ANCHOR.finditer(bullet)] + [m.group(0) for m in CELL_ANCHOR.finditer(bullet)]


def _lost_entries(before, after, writer="librarian"):
    """Bullets the librarian removed or rewrote on its timeline and source pages. Allowed: appending
    '(superseded <date> by [anchor])' to an entry, and moving an entry into '## Earlier' as prose that keeps every one
    of its anchors (lint's condensing). Nothing else: the trail is what a post-mortem reads."""
    probs = []
    pages_ = [p for p, _ in _targets(before)]
    for page in pages_:
        nf = os.path.join(after, page)
        if not os.path.isfile(nf):
            continue                     # a removed file is reported on its own
        old, new = Counter(_bullets(os.path.join(before, page))), Counter(_bullets(nf))
        added = list((new - old).elements())
        earlier = _section(_read(nf), "## Earlier")
        for r in (old - new).elements():
            sup = next((a for a in added if a.startswith(r) and SUPERSEDED.match(a[len(r):])), None)
            if sup is not None:
                added.remove(sup)
                continue
            anchors = _anchors(r)
            if not (earlier and anchors and all(x in earlier for x in anchors)):
                probs.append(f"{writer} removed or rewrote an entry on {page} (only superseding or condensing into "
                             f"## Earlier with its anchors is allowed): {r[:60]}")
    return probs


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
        pb, pa = os.path.join(before, "plate.md"), os.path.join(after, "plate.md")
        if _conclusions(pb) != _conclusions(pa):
            probs.append("librarian changed plate.md's Current conclusions")
        elif os.path.isfile(pa) and _nonblank(_without_section(_read(pb), "## Links")) != \
                _nonblank(_without_section(_read(pa), "## Links")):
            probs.append("librarian changed plate.md outside ## Links (the plate is the pitch analyst's)")
        if old.get("thesis.md") != new.get("thesis.md"):
            probs.append("librarian changed thesis.md")
        for rel in changed:
            if rel not in LIBRARIAN_PAGES | {"thesis.md"} and not rel.startswith(LIBRARIAN_DIRS):
                probs.append(f"librarian changed {rel}, which is not its page")
        probs += _lost_entries(before, after)
    elif writer == "pitch":
        # the analyst, checked before code adds this run's version (write-pitch Step 9 to 10): thesis.md is untouched
        olds = {v["n"]: v["text"].strip() for v in pages.versions(before)}
        news = {v["n"]: v["text"].strip() for v in pages.versions(after)}
        for n, t in olds.items():
            if news.get(n) != t:
                probs.append(f"thesis version v{n} was edited or removed")
        for n in sorted(set(news) - set(olds)):
            probs.append(f"thesis version v{n} was written by hand (code adds the version from the plan after the "
                         f"check)")
        pb, pa = os.path.join(before, "plate.md"), os.path.join(after, "plate.md")
        if os.path.isfile(pa) and _nonblank(_section(_read(pb), "## Links"))[1:] != \
                _nonblank(_section(_read(pa), "## Links"))[1:]:
            probs.append("pitch changed plate.md's ## Links section (the librarian keeps it)")
        try:
            if pages.read_position(before) != pages.read_position(after):
                probs.append("the position block is the user's: the pitch may not change it")
        except ValueError as e:
            probs.append(f"the position block could not be read: {e}")
        for rel in changed:
            if rel not in PITCH_PAGES:
                probs.append(f"pitch changed {rel}, which is the librarian's or code's")
    elif writer == "postmortem":
        pb, pa = os.path.join(before, "plate.md"), os.path.join(after, "plate.md")
        if os.path.isfile(pa) and _nonblank(_without_section(_read(pb), "## Closed")) != \
                _nonblank(_without_section(_read(pa), "## Closed")):
            probs.append("postmortem changed plate.md outside ## Closed (the plate is the pitch analyst's)")
        if old.get("thesis.md") != new.get("thesis.md"):
            probs.append("the position block and thesis are not the post-mortem's: it may not change thesis.md")
        for rel in changed:
            if rel not in POSTMORTEM_PAGES:
                probs.append(f"postmortem changed {rel}, which is not its page")
        probs += _lost_entries(before, after, "postmortem")
        # lessons.md is strictly append-only for this writer: the old lessons stay first, in order, unchanged
        ob, nb = _bullets(os.path.join(before, "lessons.md")), _bullets(os.path.join(after, "lessons.md"))
        if nb[:len(ob)] != ob:
            probs.append("postmortem changed an earlier lesson on lessons.md (lessons are only ever appended: no "
                         "superseding, no condensing)")
        lp = os.path.join(after, "lessons.md")
        if os.path.isfile(lp) and "## Earlier" in _read(lp):
            probs.append("lessons.md has no ## Earlier section (it is never condensed)")
    return probs


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--ticker-dir", required=True)
    ap.add_argument("--model")
    ap.add_argument("--before")
    ap.add_argument("--writer", choices=["librarian", "pitch", "postmortem"])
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
