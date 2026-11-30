"""Before / after values for the review note (note.py's --before / --after): the call and buy level from a thesis
version, the IRR and blended R/R from the Valuation tab of a recalculated copy, by their labels in column A (values
in B, as model-valuation writes them and write-pitch's labels.py reads them).

usage: python3 values.py --values <recalculated copy> --brain <T>/Brain [--version N] > before.json
--version: the thesis version to read (default: the newest). Prints {"call", "buy", "irr", "rr", "eps", "version"};
a value not found is null. eps is {} (the note prints EPS rows only when given)."""
import argparse
import json
import os
import re
import sys

import openpyxl

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(os.path.realpath(__file__)), "..", "..", "..",
                                                "lib", "brain")))
import pages  # noqa: E402

LABELS = {"irr": "IRR", "rr": "Blended reward / risk"}


def _num(v):
    return v if isinstance(v, (int, float)) and not isinstance(v, bool) else None


def read(values_path, brain, version=None):
    vs = pages.versions(brain)
    v = next((x for x in vs if version is None or x["n"] == version), None)
    out = {"call": None, "buy": None, "irr": None, "rr": None, "eps": {}, "version": v["n"] if v else None}
    if v:
        m = re.search(r"^Call:[ \t]*(.*)$", v["text"], re.M)
        out["call"] = (m.group(1).strip() or None) if m else None
        m = re.search(r"^buy:[ \t]*(.*)$", v["text"], re.M)
        out["buy"] = pages._leading_number(m.group(1), "buy") if m else None
    wb = openpyxl.load_workbook(values_path, read_only=True, data_only=True)
    try:
        if "Valuation" in wb.sheetnames:
            got = {}
            for a, b in wb["Valuation"].iter_rows(min_col=1, max_col=2, values_only=True):
                if isinstance(a, str) and a.strip() not in got:
                    got[a.strip()] = b
            for k, lab in LABELS.items():
                out[k] = _num(got.get(lab))
    finally:
        wb.close()
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--values", required=True)
    ap.add_argument("--brain", required=True)
    ap.add_argument("--version", type=int)
    a = ap.parse_args(argv)
    print(json.dumps(read(a.values, a.brain, a.version)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
