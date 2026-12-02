# skills/model-street/scripts/verify.py
"""Recalculate the built copy once in LibreOffice and check the Street Models tab before it replaces the user's
file: every link (=MOD!$C$R) equals the MOD cell it points at; no cell on the tab shows #REF!, #NAME?, #DIV/0!,
#VALUE! or Err:; every Δ evaluates to a number or "n/a", and where both inputs are numbers it equals ours / vendor - 1
(levels, per share) or (ours - vendor) x 10000 (% lines).

usage: python3 verify.py --out OUT.xlsx --work W     (prints JSON; exit 1 if any problem)"""
import argparse
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.realpath(__file__)))
import openpyxl  # noqa: E402

TAB = "Street Models"
BAD = ("#REF!", "#NAME?", "#DIV/0!", "#VALUE!", "Err:")


def close(a, b, rel=1e-6):
    if b is None and a in (0, None):                 # a link to an empty cell shows 0
        return True
    if isinstance(a, (int, float)) and isinstance(b, (int, float)) and not isinstance(a, bool):
        return abs(a - b) <= max(1e-9, rel * max(abs(a), abs(b)))
    return str(a).strip() == str(b).strip()


def compare(built, values, lay):
    """(problems, links checked) against the recalculated copy `values`."""
    fw, vw = openpyxl.load_workbook(built), openpyxl.load_workbook(values, data_only=True)
    try:
        fs, vs, problems, n = fw[TAB], vw[TAB], [], 0
        for row in fs.iter_rows():
            for c in row:
                got = vs[c.coordinate].value
                if isinstance(got, str) and got.startswith(BAD):
                    problems.append(f"{TAB}!{c.coordinate}: {got}")
        for ref, tgt in lay["links"].items():
            n += 1
            if fs[ref].value != "=" + tgt:
                problems.append(f"{TAB}!{ref} should link {tgt} but holds {fs[ref].value!r}")
                continue
            tab, cell = tgt.split("!")
            src = vw[tab.strip("'")][cell.replace("$", "")].value
            if not close(vs[ref].value, src):
                problems.append(f"{TAB}!{ref} = {vs[ref].value!r} but {tgt} = {src!r}")
        for d in lay["deltas"]:
            got, ours, vend = vs[d["ref"]].value, vs[d["ours"]].value, vs[d["vendor"]].value
            num = all(isinstance(x, (int, float)) and not isinstance(x, bool) for x in (ours, vend))
            if num and (d["unit"] == "pct" or vend != 0):
                want = (ours - vend) * 10000 if d["unit"] == "pct" else ours / vend - 1
                if not close(got, want, 1e-5):
                    problems.append(f"{TAB}!{d['ref']} Δ = {got!r}, expected {want!r} from {d['ours']} and {d['vendor']}")
            elif not (isinstance(got, (int, float)) or str(got).strip() == "n/a"):
                problems.append(f"{TAB}!{d['ref']} Δ shows {got!r}; it should be a number or n/a")
        return problems, n
    finally:
        fw.close()
        vw.close()


def run(out, work):
    import lo
    vals = lo.recalc(out, os.path.join(work, "values_out"))
    problems, n = compare(out, vals, json.load(open(os.path.join(work, "layout.json"))))
    return {"problems": problems, "checked_links": n, "recalculated": vals}


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--out", required=True)
    ap.add_argument("--work", required=True)
    a = ap.parse_args()
    r = run(a.out, a.work)
    print(json.dumps(r, indent=1))
    sys.exit(1 if r["problems"] else 0)


if __name__ == "__main__":
    main()
