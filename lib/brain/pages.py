"""The per-ticker brain's files (manual/brain.md). Stdlib only; skills call it by path:
  python3 lib/brain/pages.py ensure --ticker-dir DIR --ticker T
  python3 lib/brain/pages.py position --brain B [--set-status S --since D [--entry-price P]]
  python3 lib/brain/pages.py add-version --brain B --file version.md
  python3 lib/brain/pages.py versions --brain B
  python3 lib/brain/pages.py levels --brain B
  python3 lib/brain/pages.py log --brain B --kind K --title TEXT [--day D]
  python3 lib/brain/pages.py last-log --brain B --kinds ingest,backfill
  python3 lib/brain/pages.py snapshot --brain B --out DIR
  python3 lib/brain/pages.py restore --brain B --snapshot DIR
  python3 lib/brain/pages.py plate-written --file PLATE
  python3 lib/brain/pages.py points --brain B
  python3 lib/brain/pages.py drivers --ticker-dir DIR
Prints JSON. Shared exception (CLAUDE.md): one copy, used by every skill."""
import argparse
import datetime as dt
import json
import os
import re
import shutil

PAGES = ["plate.md", "thesis.md", "debate.md", "guidance.md", "management.md", "catalysts.md", "assumptions.md",
         "index.md", "log.md"]
DIRS = ["drivers", "sources"]
STATUSES = ("long", "short", "watch")
LOG_KINDS = ("ingest", "backfill", "review", "lint", "monitor")
VERSION = re.compile(r"^## v(\d+) (\d{4}-\d{2}-\d{2}) \((pitch|review)\)\s*$", re.M)
LOG = re.compile(r"^## \[(\d{4}-\d{2}-\d{2})\] (\w+) \| (.*)$", re.M)
POS_HEAD = "## Position (yours)"
SEED = "(none yet)"           # the skeleton plate's Current conclusions
POINT = re.compile(r"^(\d+)\. (.+?)\s*$")
# An older thesis.py wrote "<n>. <head> — <status> (reviewer: <status>): <reason>"; that tail is not part of the head.
# Anchored at the end, so a head's own " — intact despite X" is kept.
STATUS_TAIL = re.compile(r"\s+\u2014\s+(?:intact|weakened|broken)"
                         r"(?:\s+\(reviewer: (?:intact|weakened|broken)\)(?::\s.*)?)?$")
DRIVER_HEAD = re.compile(r"^### Driver \d+\s*[:.\u2014\u2013-]?\s*(.+?)\s*$", re.M)


def _read(p):
    with open(p, encoding="utf-8") as f:
        return f.read()


def _write(p, text):
    with open(p, "w", encoding="utf-8") as f:
        f.write(text)


def ensure(ticker_dir, ticker):
    """Create the skeleton; never touch a page that already exists."""
    b = os.path.join(ticker_dir, "Brain")
    os.makedirs(b, exist_ok=True)
    for d in DIRS:
        os.makedirs(os.path.join(b, d), exist_ok=True)
    seeds = {
        "plate.md": f"# {ticker} plate\n\n## Current conclusions\n(none yet)\n\n## Links\n",
        "thesis.md": f"# {ticker} thesis\n\n{POS_HEAD}\nstatus:\nsince:\nentry price:\n\n",
        "index.md": f"# {ticker} brain index\n",
        "log.md": f"# {ticker} brain log\n",
    }
    for p in PAGES:
        f = os.path.join(b, p)
        if not os.path.exists(f):
            _write(f, seeds.get(p, f"# {ticker} {p[:-3].capitalize()}\n\n## Timeline\n"))
    return b


def _thesis(b):
    return os.path.join(b, "thesis.md")


def _position_block(text):
    if POS_HEAD not in text:
        raise ValueError(f"thesis.md has no '{POS_HEAD}' section")
    return text.split(POS_HEAD, 1)[1].split("\n## ", 1)[0]


POS_KEYS = ("status", "since", "entry price")


def _leading_number(value, what):
    """'$1,082.06 (avg)' -> 1082.06; blank -> None; text with no leading number -> a clear error naming the line."""
    if value is None or not value.strip():
        return None
    m = re.match(r"\$?\s*([0-9][0-9,]*(?:\.[0-9]+)?)", value.strip())
    if not m:
        raise ValueError(f"'{what}: {value.strip()}' has no number to read")
    return float(m.group(1).replace(",", ""))


def read_position(b):
    blk = _position_block(_read(_thesis(b)))

    def val(k):
        m = re.search(rf"^{k}:[ \t]*(.*)$", blk, re.M)
        return (m.group(1).strip() or None) if m else None

    return {"status": val("status"), "since": val("since"),
            "entry_price": _leading_number(val("entry price"), "entry price")}


def write_position(b, status, since, entry_price=None):
    """The user's block: only the skill's confirm step (the user's answer) calls this, never an agent."""
    if status not in STATUSES:
        raise ValueError(f"status must be one of {STATUSES}, not {status!r}")
    dt.date.fromisoformat(since)
    t = _read(_thesis(b))
    _position_block(t)
    head, rest = t.split(POS_HEAD, 1)
    after = rest.split("\n## ", 1)
    tail = ("\n## " + after[1]) if len(after) > 1 else "\n"
    extra = [ln for ln in after[0].splitlines() if ln.strip() and not ln.startswith(tuple(k + ":" for k in POS_KEYS))]
    blk = f"\nstatus: {status}\nsince: {since}\nentry price: {'' if entry_price is None else entry_price}\n"
    blk += "".join(ln + "\n" for ln in extra)
    _write(_thesis(b), head + POS_HEAD + blk + tail)


def versions(b):
    """Every thesis version, newest first: n, date, kind and its full text."""
    t = _read(_thesis(b))
    ms = list(VERSION.finditer(t))
    out = []
    for i, m in enumerate(ms):
        end = ms[i + 1].start() if i + 1 < len(ms) else len(t)
        out.append({"n": int(m.group(1)), "date": m.group(2), "kind": m.group(3), "text": t[m.start():end]})
    return sorted(out, key=lambda v: -v["n"])


def add_version(b, text):
    """Append-only: the next number, inserted above the previous newest; earlier versions are left byte for byte."""
    m = VERSION.match(text)
    if not m:
        raise ValueError("a version must start with '## v<n> <YYYY-MM-DD> (pitch|review)'")
    if len(VERSION.findall(text)) != 1:
        raise ValueError("add one version at a time")
    have = versions(b)
    want = (have[0]["n"] + 1) if have else 1
    if int(m.group(1)) != want:
        raise ValueError(f"next version is v{want}, not v{m.group(1)}")
    t = _read(_thesis(b))
    first = VERSION.search(t)
    cut = first.start() if first else len(t)
    _write(_thesis(b), t[:cut].rstrip("\n") + "\n\n" + text.rstrip("\n") + "\n\n" + t[cut:])
    return want


def latest_levels(b):
    """Buy, no-brainer and trim from the newest version (None when blank or no version yet)."""
    v = versions(b)
    if not v:
        return {"buy": None, "no_brainer": None, "trim": None}

    def num(k):
        m = re.search(rf"^{k}:[ \t]*(.*)$", v[0]["text"], re.M)
        return _leading_number(m.group(1), k) if m else None

    return {"buy": num("buy"), "no_brainer": num("no-brainer"), "trim": num("trim")}


def log(b, kind, title, day=None):
    if kind not in LOG_KINDS:
        raise ValueError(f"log kind must be one of {LOG_KINDS}, not {kind!r}")
    day = day or dt.date.today().isoformat()
    dt.date.fromisoformat(day)
    title = " ".join(str(title).split())
    with open(os.path.join(b, "log.md"), "a", encoding="utf-8") as f:
        f.write(f"\n## [{day}] {kind} | {title}\n")


def last_log(b, kinds):
    hits = [m.group(1) for m in LOG.finditer(_read(os.path.join(b, "log.md"))) if m.group(2) in kinds]
    return max(hits) if hits else None


def snapshot(b, out):
    """A copy of the brain before a writer runs, for check.py's permission diff."""
    if os.path.exists(out):
        shutil.rmtree(out)
    shutil.copytree(b, out)
    return out


def plate_written(path):
    """True when a plate holds a pitch's conclusions, not the skeleton's '(none yet)' seed (False when missing)."""
    if not os.path.isfile(path):
        return False
    t = _read(path)
    body = t.split("## Current conclusions", 1)[1].split("\n## ", 1)[0] if "## Current conclusions" in t else t
    return body.strip() != SEED


def version_points(b):
    """The newest version's numbered thesis points as printed: [{"point": n, "head": text}], [] before the first."""
    v = versions(b)
    if not v:
        return []
    sec = v[0]["text"].split("\n### Thesis points\n", 1)
    body = sec[1].split("\n### ", 1)[0] if len(sec) > 1 else ""
    return [{"point": int(m.group(1)), "head": STATUS_TAIL.sub("", m.group(2))}
            for ln in body.splitlines() if (m := POINT.match(ln))]


def _split_links(text):
    """(before, the '## Links' section with its heading, after); the section is '' when the page has none."""
    lines = text.splitlines(keepends=True)
    start = next((i for i, ln in enumerate(lines) if ln.strip() == "## Links"), None)
    if start is None:
        return text, "", ""
    end = next((i for i in range(start + 1, len(lines)) if lines[i].startswith("## ")), len(lines))
    return "".join(lines[:start]), "".join(lines[start:end]), "".join(lines[end:])


def _files_under(d):
    return {os.path.relpath(os.path.join(r, f), d).replace(os.sep, "/")
            for r, _, fs in os.walk(d) for f in fs}


def restore(b, snap):
    """Put the brain back as the snapshot holds it, except the plate's text outside '## Links' (the pitch analyst's):
    every other file changed, added or removed since the snapshot is restored, and the plate's Links section is the
    snapshot's again. Returns the restored paths (relative, sorted)."""
    done = []
    old, new = _files_under(snap), _files_under(b)
    for rel in sorted(new - old):
        os.remove(os.path.join(b, rel))
        done.append(rel)
    for rel in sorted(old):
        src, dst = os.path.join(snap, rel), os.path.join(b, rel)
        if rel == "plate.md" and os.path.isfile(dst):
            head, links, tail = _split_links(_read(dst))
            want = _split_links(_read(src))[1]
            if links != want:
                if links:
                    text = head + want + tail
                else:
                    text = head.rstrip("\n") + "\n\n" + want if want else head
                _write(dst, text)
                done.append(rel)
            continue
        if not os.path.isfile(dst) or _read_bytes(src) != _read_bytes(dst):
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            shutil.copy2(src, dst)
            done.append(rel)
    return sorted(done)


def _read_bytes(p):
    with open(p, "rb") as f:
        return f.read()


def _driver_name(n):
    """Drop the driver analyst's process notes from a heading (', added after the PM review' or '(added ...)'); a
    parenthetical that is part of the name, like '(volume)', stays."""
    n = re.sub(r",\s*added\b.*$", "", n)
    return re.sub(r"\s*\(added\b[^()]*\)\s*$", "", n).strip()


def key_drivers(ticker_dir):
    """The key drivers by the filings research's names (R-904): the '### Driver N: <name>' headings of its driver
    analysis; else the driver pages already in the brain; else []."""
    f = os.path.join(ticker_dir, "Filings Research", "_work", "drivers.md")
    if os.path.isfile(f):
        names = [_driver_name(n) for n in DRIVER_HEAD.findall(_read(f))]
        if names:
            return names
    d = os.path.join(ticker_dir, "Brain", "drivers")
    return sorted(x[:-3] for x in os.listdir(d) if x.endswith(".md")) if os.path.isdir(d) else []


def driver_page(name):
    """A driver's page in the brain: drivers/<slug>.md (lower case, words joined by '-', at most 60 characters), so a
    name with a slash or a colon still makes one file."""
    slug = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")[:60].rstrip("-")
    return f"drivers/{slug or 'driver'}.md"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["ensure", "position", "add-version", "levels", "versions", "log", "last-log",
                                    "snapshot", "drivers", "restore", "plate-written", "points"])
    for a in ("ticker-dir", "ticker", "brain", "set-status", "since", "entry-price", "file", "kind", "kinds", "title",
              "day", "out", "snapshot"):
        ap.add_argument(f"--{a}")
    a = ap.parse_args()
    if a.cmd == "ensure":
        r = {"brain": ensure(a.ticker_dir, a.ticker)}
    elif a.cmd == "drivers":
        r = {"drivers": [{"name": n, "page": driver_page(n)} for n in key_drivers(a.ticker_dir)]}
    elif a.cmd == "versions":
        r = [{k: v[k] for k in ("n", "date", "kind")} for v in versions(a.brain)]
    elif a.cmd == "last-log":
        r = {"date": last_log(a.brain, tuple(a.kinds.split(",")))}
    elif a.cmd == "position":
        if a.set_status:
            write_position(a.brain, a.set_status, a.since, float(a.entry_price) if a.entry_price else None)
        r = read_position(a.brain)
    elif a.cmd == "add-version":
        r = {"version": add_version(a.brain, _read(a.file))}
    elif a.cmd == "levels":
        r = latest_levels(a.brain)
    elif a.cmd == "log":
        log(a.brain, a.kind, a.title, a.day)
        r = {"ok": True}
    elif a.cmd == "restore":
        r = {"restored": restore(a.brain, a.snapshot)}
    elif a.cmd == "plate-written":
        r = {"written": plate_written(a.file)}
    elif a.cmd == "points":
        r = version_points(a.brain)
    else:
        r = {"snapshot": snapshot(a.brain, a.out)}
    print(json.dumps(r))


if __name__ == "__main__":
    main()
