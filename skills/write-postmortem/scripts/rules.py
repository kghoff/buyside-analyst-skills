"""The rules ledger (manual/rules.md) read for people: every R-### written out with its text (PM-9).
  python3 rules.py --ledger manual/rules.md R-256 R-023   -> {"R-256": {"rule", "section"}, ...}"""
import argparse
import json
import re

ROW = re.compile(r"^\| (R-\d{3}) \| (.+?) \| (.+?) \| (.+?) \| ([NPJ]) \|\s*$")


def load(path):
    out = {}
    with open(path, encoding="utf-8") as f:
        for ln in f:
            m = ROW.match(ln.rstrip("\n"))
            if m:
                out[m.group(1)] = {"rule": m.group(2).strip(), "section": m.group(3).strip()}
    return out


def unknown(ids, led):
    return [i for i in ids if i not in led]


def expand_text(text, led):
    """Each known id followed by its rule in brackets; an id already followed by '(' is left alone."""
    return re.sub(r"\b(R-\d{3})\b(?!\s*\()", lambda m: f"{m.group(1)} ({led[m.group(1)]['rule']})"
                  if m.group(1) in led else m.group(1), text)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--ledger", required=True)
    ap.add_argument("ids", nargs="*")
    a = ap.parse_args()
    led = load(a.ledger)
    print(json.dumps({i: led.get(i) for i in a.ids}, indent=1))


if __name__ == "__main__":
    main()
