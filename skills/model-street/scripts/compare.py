# skills/model-street/scripts/compare.py
"""Our model against the vendor models, line by line, into compare.json (the contract build.py draws the Street Models
tab from). Code only: it finds the lines in MOD (statement rows by label within their section, the forecast plan's
revenue-identity factors and driver rows, the organic-growth KPIs), finds each line in every vendor file (synonyms
first, then token matching on the label, an override from the tab's yellow cells wins outright), and copies the
vendor's values for MOD's periods. Nothing is averaged or judged here; an unmapped line is listed with its nearest
candidates so the user can type the vendor label into the override cell.

usage: python3 compare.py --model M.xlsx --ticker T --out compare.json [--plan forecast_plan.json]
                          [--overrides overrides.json] FILE.xlsx [FILE.xlsx ...]"""
import argparse
import datetime as dt
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.realpath(__file__))
sys.path.insert(0, HERE)
import periods as P  # noqa: E402
import vendors as VD  # noqa: E402
from modmap import ModMap  # noqa: E402

SYN = json.load(open(os.path.join(HERE, "synonyms.json"), encoding="utf-8"))
ACCEPT = 0.7                 # token Jaccard a company-specific line needs to map (3 of 4 words, not 2 of 3: a wrong
                             # comparison misleads, a miss lists its candidates for the override cell)
N_Q, N_Y, N_AQ, N_AY = 2, 3, 8, 3

# (role, label, unit, group, section regex, label regex): the statement lines, found like model-summary's modrows
ROLES = [
    ("rev", "Revenue", "level", "Income statement", r"^income statement", r"^revenue"),
    ("gp", "Gross profit", "level", "Income statement", r"^income statement", r"^gross profit"),
    ("oi", "Operating income", "level", "Income statement", r"^income statement", r"^operating income"),
    ("gp_ng", "Non-GAAP gross profit", "level", "Non-GAAP", r"^non-gaap", r"^non-gaap gross profit"),
    ("oi_ng", "Non-GAAP operating income", "level", "Non-GAAP", r"^non-gaap", r"^non-gaap operating income"),
    ("ebitda_ng", "Adjusted EBITDA", "level", "Non-GAAP", r"^non-gaap", r"^adjusted ebitda"),
    ("eps_gaap", "EPS, diluted (GAAP)", "per_share", "Per share", r"^income statement", r"^eps, diluted"),
    ("eps_ng", "Non-GAAP EPS, diluted", "per_share", "Per share", r"^non-gaap", r"non-gaap eps, diluted"),
    ("shares", "Diluted shares", "level", "Per share", r"^income statement", r"^shares, diluted"),
    ("da", "Depreciation & amortization", "level", "Cash flow", r"operating activities", r"^depreciation"),
    ("cfo", "Cash from operations", "level", "Cash flow", r"operating activities", r"^net cash provided by operating"),
    ("capex", "Capital expenditure", "level", "Cash flow", r"investing activities", r"^capex|^capital expenditure|^purchases? of (pp&e|property)"),
]
ANALYSIS = [("rev", "% yoy", "rev_yoy", "Revenue growth", "pct", "Income statement"),
            ("gp", "% margin", "gm", "Gross margin", "pct", "Income statement"),
            ("oi", "% margin", "om", "Operating margin", "pct", "Income statement"),
            ("gp_ng", "% margin", "gm_ng", "Non-GAAP gross margin", "pct", "Non-GAAP")]
MARGIN_KINDS = ("gross", "operating", "ebitda", "ebit", "net", "pretax", "segment", "contribution")
UNIT_OK = {"level": {"mm", "other"}, "per_share": {"per_share"}, "pct": {"pct"}}
# Lines whose sign is only a convention (an outflow printed negative in a cash flow statement, positive in a vendor's
# "purchases of property and equipment"). Only these may be flipped: FCF, EPS or income can truly change sign.
SIGN_CONVENTION = {"capex"}


def _sign(xs):
    """+1 / -1 when every non-zero number in xs shares one sign, else None."""
    s = {1 if x > 0 else -1 for x in xs if isinstance(x, (int, float)) and not isinstance(x, bool) and x != 0}
    return s.pop() if len(s) == 1 else None


def mod_typed_sign(model, row, cols):
    """The sign of the numbers TYPED (not formulas) on a MOD row in the given columns: the actuals, which every model
    carries as typed values, so no cached formula results are needed."""
    import openpyxl
    wb = openpyxl.load_workbook(model, read_only=True)
    try:
        ws = wb["MOD"]
        vals = [ws[f"{c}{row}"].value for c in cols if c]
    finally:
        wb.close()
    return _sign(vals)
SCALE = {"m": 1.0, "mm": 1.0, "mn": 1.0, "million": 1.0, "millions": 1.0, "k": 1000.0, "thousand": 1000.0,
         "thousands": 1000.0, "000": 1000.0, "b": 0.001, "bn": 0.001, "billion": 0.001, "billions": 0.001}


def norm_label(t):
    t = str(t).lower().replace("(-)", "").replace("(+)", "").replace("(+/-)", "").replace(":", "")
    return " ".join(re.sub(r"\s+-\s*|\s*-\s+", " - ", t).split())    # spaced separators only, never in-word hyphens


def slug(s):
    return re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")


# ------------------------------------------------------------------------------------------------ MOD lines
def mod_lines(mm, plan):
    """The lines to compare, in display order, with their MOD rows; missing optional lines become notes."""
    lines, notes, seen = [], [], set()
    keyed = [(r, k.split(" | ", 1)[0].lower(), norm_label(re.sub(r" #\d+$", "", k.split(" | ", 1)[1])), k) for k, r in mm.keys.items()]

    def add(lid, label, unit, group, row, key):
        if row in seen:
            return
        seen.add(row)
        lines.append({"id": lid, "label": label, "unit": unit, "group": group, "mod": {"row": row, "key": key}})

    roles = {}
    for role, label, unit, group, sec, lab in ROLES:
        hit = next(((r, k) for r, s, l, k in keyed if re.search(sec, s) and re.search(lab, l)), None)
        if hit:
            roles[role] = hit
        elif role == "rev":
            raise SystemExit("model-street: MOD has no Revenue row in its INCOME STATEMENT section; the tab "
                             "compares everything against it. Check the row label in the model.")
        else:
            notes.append(f"MOD has no {label} row ({lab} in {sec}); that line is left out.")
    fcf = [(r, k) for r, s, l, k in keyed if re.search(r"free cash flow$", l)]
    fcf_sbc = [(r, k) for r, s, l, k in keyed if re.search(r"^fcf after sbc$", l)]
    # 1. revenue and its growth
    add("rev", "Revenue", "level", "Income statement", *roles["rev"])
    for role, name, lid, label, unit, group in ANALYSIS:
        if role in roles:
            try:
                add(lid, label, unit, group, mm.analysis(roles[role][1], name), f"{roles[role][1]} :: {name}")
            except KeyError:
                notes.append(f"MOD has no '{name}' row under {roles[role][1]}; {label} is left out.")
        if role == "rev":
            # 2. the forecast plan's revenue identity and driver rows, then the organic-growth KPIs
            for key in plan_factor_keys(plan):
                if key in mm.keys:
                    add("f-" + slug(key.split(" | ", 1)[-1]), key.split(" | ", 1)[-1], "level", "Revenue build", mm.keys[key], key)
                else:
                    notes.append(f"forecast plan factor '{key}' is not a MOD row any more; left out.")
            for key in plan_driver_keys(plan):
                lab = key.split(" | ", 1)[-1]
                if key in mm.keys and re.search(r"growth|margin", lab, re.I):
                    add("d-" + slug(lab), lab, "pct", "Drivers", mm.keys[key], key)
            for r, s, l, k in keyed:
                if s.startswith("key operating metrics") and "organic" in l:
                    add("k-" + slug(k.split(" | ", 1)[-1]), k.split(" | ", 1)[-1], "pct", "Organic growth", r, k)
    # 3. the rest of the statements
    for role, label, unit, group, sec, lab in ROLES:
        if role in roles and role != "rev":
            add(role, label, unit, group, *roles[role])
    if fcf:
        add("fcf", "Free cash flow", "level", "Cash flow", *fcf[-1])
    else:
        notes.append("MOD has no Free cash flow row; left out.")
    if fcf_sbc:
        add("fcf_sbc", "FCF after SBC", "level", "Cash flow", *fcf_sbc[-1])
    return lines, notes


def plan_factor_keys(plan):
    if not plan:
        return []
    return [f["key"] for t in (plan.get("revenue_identity") or {}).get("terms", []) for f in t.get("factors", []) if f.get("key")]


def plan_driver_keys(plan):
    if not plan:
        return []
    return [k for d in plan.get("drivers", []) for k in d.get("rows", [])]


# ------------------------------------------------------------------------------------------------ matching
def tokens(label):
    t = label.lower().replace("’", "'")
    for a, b in SYN["aliases"].items():
        t = re.sub(r"(?<![a-z])" + re.escape(a) + r"(?![a-z])", b, t)
    toks = re.findall(r"[a-z0-9&+']+", t)
    out = set()
    for w in toks:
        if w in SYN["stop"] or w == "organic":
            continue
        if len(w) > 3 and w.endswith("s") and not w.endswith("ss"):
            w = w[:-1]
        out.add(w)
    return out


def jaccard(a, b):
    return len(a & b) / len(a | b) if a or b else 0.0


def is_growthy(label):
    return bool(re.search(r"growth|organic|margin|improvement|impact|y/y|yoy|%", label.lower()))


def margin_kinds(label):
    low = label.lower()
    return {k for k in MARGIN_KINDS if re.search(r"\b" + k + r"\b", low)} if "margin" in low else set()


def match_vendor(line, vendor, override=None):
    """{label, row, match, values, cells, high?, low?} or {label: None, candidates: [...]}.
    Order: the override; the role's synonym patterns, first pattern that fits exactly one row of the right unit wins;
    then token overlap for company-specific rows (segments, drivers, organic growth)."""
    series = vendor["series"]
    if override:
        hit = next((k for k in series if k.lower() == str(override).lower()), None)
        if hit:
            return _entry(series[hit], hit, "override")
        return {"label": None, "candidates": [], "note": f"override '{override}' is not a row in {vendor['name']}"}
    pats = SYN["roles"].get(line["id"], {})
    multi = []
    for pat in pats.get("generic", []) + pats.get(vendor["id"], []):
        rx = re.compile(pat)
        hits = [k for k, s in series.items() if rx.search(norm_label(k)) and s["unit"] in UNIT_OK[line["unit"]]]
        if len(hits) == 1:
            return _entry(series[hits[0]], hits[0], "synonym")
        multi += [h for h in hits if h not in multi]
    if pats:
        return {"label": None, "candidates": [[h, 1.0] for h in multi[:3]], "note": "several rows fit the synonyms" if multi else "no row fits the synonyms"}
    # company-specific rows: same unit family; organic-ness, growth-ness, constant-currency and margin kind must agree
    low = line["label"].lower()
    want_org, want_cc = "organic" in low, bool(re.search(r"\bcc\b|constant currency", low))
    line_g = line["unit"] == "pct" or is_growthy(line["label"])
    mk, lt = margin_kinds(line["label"]), tokens(line["label"])
    scored = []
    for k, s in series.items():
        if s["unit"] not in UNIT_OK[line["unit"]]:
            continue
        kl = k.lower()
        if (is_growthy(k) or s["unit"] == "pct") != line_g or ("organic" in kl) != want_org:
            continue
        if bool(re.search(r"\bcc\b|constant currency", kl)) != want_cc or margin_kinds(k) != mk:
            continue
        if line["group"] == "Revenue build" and not re.search(r"revenue|sales|turnover", kl):
            continue
        vt = tokens(k)
        sc = 1.0 if not lt and not vt else jaccard(lt, vt)      # a plain total against a plain total scores 1
        if sc > 0:
            scored.append((sc, k))
    scored.sort(key=lambda x: (-x[0], len(x[1]), x[1]))
    if scored and scored[0][0] >= ACCEPT:
        if len(scored) == 1 or scored[1][0] < scored[0][0]:
            return _entry(series[scored[0][1]], scored[0][1], f"tokens {scored[0][0]:.2f}")
        if tokens(scored[0][1]) == tokens(scored[1][1]):     # the same words, one label plainer: take the plainest
            return _entry(series[scored[0][1]], scored[0][1], f"tokens {scored[0][0]:.2f} (plainest of {sum(1 for x in scored if x[0] == scored[0][0])} alike)")
    return {"label": None, "candidates": [[k, round(sc, 2)] for sc, k in scored[:3]]}


def _entry(s, label, how):
    e = {"label": label, "row": s["row"], "match": how, "values": dict(s["values"]), "cells": dict(s["cells"])}
    for k in ("high", "low"):
        if s.get(k):
            e[k] = dict(s[k])
    return e


# ------------------------------------------------------------------------------------------------ compare
def mod_unit_scale(model, row):
    """Vendor levels are in millions; MOD's Units column on the revenue row says what MOD is in."""
    import openpyxl
    wb = openpyxl.load_workbook(model, read_only=True)
    try:
        c = next(wb["MOD"].iter_rows(min_row=row, max_row=row, min_col=3, max_col=3, values_only=True))[0]
    finally:
        wb.close()
    u = re.sub(r"[^a-z0-9]", "", str(c or "").lower().replace("$", "").replace("usd", "").strip())
    return SCALE.get(u, 1.0), str(c or "").strip()


def periods_of(mm):
    qs = [p for p in mm.order if mm.is_q(p)]
    ys = [p for p in mm.order if re.fullmatch(r"\d{4}E?", p)]
    return {"quarters": mm.forecast_quarters()[:N_Q], "years": mm.forecast_years()[:N_Y],
            "actual_quarters": [p for p in qs if not p.endswith("E")][-N_AQ:],
            "actual_years": [p for p in ys if not p.endswith("E")][-N_AY:]}


def load_vendors(files, notes):
    by, skipped, order = {}, [], []
    for f in files:
        try:
            v = VD.read(f)
        except Exception as e:                                   # a damaged workbook is reported, never fatal
            skipped.append({"file": f, "why": f"unreadable: {e}"})
            continue
        if v is None:
            skipped.append({"file": f, "why": "not a vendor model export this skill reads (Canalyst model, Visible Alpha tear sheet or line-item monitor)"})
            continue
        if v["id"] in by:
            by[v["id"]] = VD.merge(by[v["id"]], v)
            notes.append(f"{v['name']}: merged {os.path.basename(f)} into the earlier file (first file wins on a shared label).")
        else:
            by[v["id"]] = v
            order.append(v["id"])
    return [by[i] for i in order], skipped


def compare(model, vendor_files, plan_path=None, overrides=None, ticker=None):
    mm = ModMap(model)
    plan = json.load(open(plan_path, encoding="utf-8")) if plan_path and os.path.exists(plan_path) else None
    notes = []
    if plan_path and plan is None:
        notes.append(f"no forecast plan at {plan_path}: only the statement lines and organic-growth KPIs are compared.")
    lines, mnotes = mod_lines(mm, plan)
    notes += mnotes
    vendors, skipped = load_vendors(vendor_files, notes)
    per = periods_of(mm)
    scale, unit_text = mod_unit_scale(model, lines[0]["mod"]["row"])
    if scale != 1.0:
        notes.append(f"MOD is in {unit_text}; vendor levels (millions) are scaled by {scale:g} to match.")
    all_p = per["quarters"] + per["years"] + per["actual_quarters"] + per["actual_years"]
    unmapped = {v["id"]: [] for v in vendors}
    for ln in lines:
        ln["mod"]["col_of"] = {p: mm.col(p) for p in all_p}
        ln["vendors"] = {}
        for v in vendors:
            ov = ((overrides or {}).get(ln["id"]) or {}).get(v["id"])
            m = match_vendor(ln, v, ov)
            if m.get("label") is None:
                unmapped[v["id"]].append(ln["id"])
                ln["vendors"][v["id"]] = m
                continue
            vals, cells = {}, {}
            for p in all_p:
                n = P.norm(p)
                if n in m["values"]:
                    val = m["values"][n]
                    vals[p] = val * scale if ln["unit"] == "level" else val
                    cells[p] = m["cells"].get(n)
            hi = {p: m["high"][P.norm(p)] * (scale if ln["unit"] == "level" else 1) for p in all_p if P.norm(p) in m.get("high", {})}
            lo = {p: m["low"][P.norm(p)] * (scale if ln["unit"] == "level" else 1) for p in all_p if P.norm(p) in m.get("low", {})}
            if ln["id"] in SIGN_CONVENTION:
                ms = mod_typed_sign(model, ln["mod"]["row"],
                                    [ln["mod"]["col_of"].get(p) for p in per["actual_quarters"] + per["actual_years"]])
                vs = _sign(list(vals.values()))
                if ms and vs and ms != vs:          # same quantity, opposite convention: show it in MOD's
                    vals = {p: -x for p, x in vals.items()}
                    hi, lo = {p: -x for p, x in lo.items()}, {p: -x for p, x in hi.items()}
                    notes.append(f"{v['name']}: {ln['label']} is positive in the vendor file and negative in MOD (an "
                                 "outflow); the vendor's figures are shown with MOD's sign so the Δ compares amounts.")
                    sign_flipped = True
                else:
                    sign_flipped = False
            else:
                sign_flipped = False
            e = {"label": m["label"], "row": m["row"], "match": m["match"], "values": vals, "cells": cells}
            if sign_flipped:
                e["sign_flipped"] = True
            if hi:
                e["high"] = hi
            if lo:
                e["low"] = lo
            ln["vendors"][v["id"]] = e
    for v in vendors:
        if v.get("duplicates"):
            notes.append(f"{v['name']}: {len(v['duplicates'])} labels repeat in the file; the first row of each is used.")
    return {"ticker": ticker or os.path.basename(model).split("_")[0].upper(), "asof": dt.date.today().isoformat(),
            "model": model, "plan": plan_path if plan else None, "periods": per,
            "vendors": [{k: v.get(k) for k in ("id", "name", "kind", "file", "sheet", "asof", "last_actual")} | {"files": v.get("files")} for v in vendors],
            "lines": lines, "unmapped": unmapped, "skipped_files": skipped,
            "guidance": [g for v in vendors for g in (v.get("guidance") or [])], "notes": notes}


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("files", nargs="*")
    ap.add_argument("--model", required=True)
    ap.add_argument("--ticker")
    ap.add_argument("--plan")
    ap.add_argument("--overrides", help="JSON {line_id: {vendor_id: vendor label}} (build.py writes it from the tab's yellow cells)")
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    ov = json.load(open(a.overrides, encoding="utf-8")) if a.overrides and os.path.exists(a.overrides) else None
    out = compare(a.model, a.files, a.plan, ov, a.ticker)
    os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
    json.dump(out, open(a.out, "w", encoding="utf-8"), indent=1, default=str)
    summary = {"lines": len(out["lines"]), "vendors": [v["id"] for v in out["vendors"]],
               "mapped": {v["id"]: sum(1 for ln in out["lines"] if ln["vendors"].get(v["id"], {}).get("label")) for v in out["vendors"]},
               "unmapped": {k: len(v) for k, v in out["unmapped"].items()}, "skipped_files": out["skipped_files"], "notes": out["notes"]}
    print(json.dumps(summary, indent=1))


if __name__ == "__main__":
    main()
