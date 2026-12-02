"""The Street Models tab (/model-street) feeding the Consensus tab's variance table: its three "(key driver)" rows
become the first three revenue-identity lines, Consensus cells linking the Street Models tab's consensus column and
Internal cells linking MOD. One source of truth for the driver-level consensus (the Street Models tab, typed from the
vendor export with a note per cell); the Consensus tab only links it, so a rerun of either skill keeps them in step.

read_tab(model)              -> the Street Models tab's forecast block: columns by period and header, rows by label
key_driver_fill(model, lab)  -> {"rows": [{"label", "cons": {q/fy/fy1: formula}, "internal": {...}}], "vendor",
                                 "kind", "source": "compare.json" | "tab", "note"} or None when there is no tab
The lines come from <model dir>/_model_work/model-street/compare.json (the build's record, with each line's MOD cell);
without it, from the tab itself (the first three lines under its "Revenue build" group, Internal linking the tab's
Ours cell, which itself links MOD)."""
import json
import os
import re

import openpyxl

TAB = "Street Models"
REF = f"'{TAB}'"
PERIOD = re.compile(r"^(Q[1-4] \d{2}E?|\d{4}E?)$")
GROUP_FIRST = "revenue build"          # the identity's factor lines (model-street groups them so)
N_ROWS = 3                             # the variance table's "(key driver)" rows


def compare_path(model):
    return os.path.join(os.path.dirname(os.path.abspath(model)), "_model_work", "model-street", "compare.json")


def period_candidates(label):
    """The MOD-form labels a Consensus-tab period label may appear under: 'Q4 26' -> Q4 26E / Q4 26; 'FY 26' -> 2026E / 2026."""
    if not label:
        return []
    t = str(label).strip()
    m = re.match(r"^Q([1-4]) (\d{2})$", t)
    if m:
        return [f"Q{m.group(1)} {m.group(2)}E", f"Q{m.group(1)} {m.group(2)}"]
    m = re.match(r"^FY ?(\d{2}|\d{4})$", t)
    if m:
        y = int(m.group(1))
        y = y + 2000 if y < 100 else y
        return [f"{y}E", f"{y}"]
    return [t]


def read_tab(model):
    wb = openpyxl.load_workbook(model, read_only=True)
    try:
        if TAB not in wb.sheetnames:
            return None
        ws = wb[TAB]
        grid = [list(r) for r in ws.iter_rows(values_only=True)]
    finally:
        wb.close()
    band = next((i for i, r in enumerate(grid) if r and isinstance(r[0], str) and r[0].startswith("1. ")), None)
    if band is None:
        return None
    prow = hrow = None
    for i in range(band + 1, min(band + 6, len(grid))):
        r = grid[i]
        if prow is None and any(isinstance(v, str) and PERIOD.match(v.strip()) for v in r):
            prow = i
        elif prow is not None and any(isinstance(v, str) and v.strip() == "Line" for v in r[:3]):
            hrow = i
            break
    if prow is None or hrow is None:
        return None
    period_of, header_of, cur = {}, {}, None
    for j, v in enumerate(grid[prow]):
        if isinstance(v, str) and PERIOD.match(v.strip()):
            cur = v.strip()
        if cur and j < len(grid[hrow]) and grid[hrow][j] not in (None, ""):
            period_of[j + 1] = cur
            header_of[j + 1] = str(grid[hrow][j]).strip()
    rows, groups, units, group = {}, {}, {}, None
    for i in range(hrow + 1, len(grid)):
        r = grid[i]
        a = r[0] if r else None
        if isinstance(a, str) and re.match(r"^[2-9]\. ", a):
            break
        lab = r[1] if len(r) > 1 else None
        if not isinstance(lab, str) or not lab.strip():
            continue
        has_cells = any(v not in (None, "") for v in r[2:])
        if not has_cells:
            group = lab.strip()
            continue
        if lab.strip() not in rows:
            rows[lab.strip()] = i + 1
            groups[lab.strip()] = group
            units[lab.strip()] = str(r[2]).strip() if len(r) > 2 and r[2] not in (None, "") else ""
    return {"period_of": period_of, "header_of": header_of, "rows": rows, "groups": groups, "units": units,
            "headers": sorted(set(header_of.values()), key=list(header_of.values()).index)}


def _col(n):
    from openpyxl.utils import get_column_letter
    return get_column_letter(n)


def _vendor_col(tab, vendor_name, period):
    for c, p in tab["period_of"].items():
        if p == period and tab["header_of"].get(c) == vendor_name:
            return _col(c)
    return None


def key_driver_fill(model, lab):
    tab = read_tab(model)
    if not tab:
        return None
    cmp_path = compare_path(model)
    comp = json.load(open(cmp_path, encoding="utf-8")) if os.path.exists(cmp_path) else None
    vendors = (comp or {}).get("vendors") or []
    cons = next((v for v in vendors if v.get("kind") == "consensus"), None)
    est = next((v for v in vendors if v.get("kind") != "consensus"), None)
    if cons:
        vendor, kind = cons["name"], "consensus"
    elif est:
        vendor, kind = est["name"], "estimate"
    else:                                      # no record: a column that says consensus, else the first vendor column
        others = [h for h in tab["headers"] if h not in ("Ours", "Line", "Unit") and not h.startswith("Δ")]
        if not others:
            return None
        named = [h for h in others if "consensus" in h.lower()]
        vendor, kind = (named[0], "consensus") if named else (others[0], "vendor")
    if comp:
        lines = [L for L in comp.get("lines", []) if (L.get("group") or "").lower() == GROUP_FIRST][:N_ROWS]
        vid = (cons or est or {}).get("id")
    else:
        lines = [{"label": l, "mod": None} for l, g in tab["groups"].items() if (g or "").lower() == GROUP_FIRST][:N_ROWS]
        vid = None
    out = []
    for L in lines:
        label = L["label"]
        trow = tab["rows"].get(label)
        if trow is None:
            continue
        if comp and not ((L.get("vendors") or {}).get(vid) or {}).get("label"):
            continue                           # the vendor has no line for it: nothing to link
        cons_f, int_f = {}, {}
        for key in ("q", "fy", "fy1"):
            period = next((p for p in period_candidates(lab.get(key)) if p in tab["period_of"].values()), None)
            if not period:
                continue
            vc = _vendor_col(tab, vendor, period)
            if vc:
                cons_f[key] = f"{REF}!${vc}${trow}"
            mod = L.get("mod") or {}
            mcol = (mod.get("col_of") or {}).get(period) if mod else None
            if mcol and mod.get("row"):
                int_f[key] = f"MOD!${mcol}${mod['row']}"
            else:
                oc = _vendor_col(tab, "Ours", period)
                if oc:
                    int_f[key] = f"{REF}!${oc}${trow}"
        if cons_f or int_f:
            unit = L.get("unit") if comp else {"$m": "level", "%": "pct"}.get(tab["units"].get(label, "").lower(), "per_share" if "/" in tab["units"].get(label, "") else "level")
            out.append({"label": label, "cons": cons_f, "internal": int_f, "unit": unit or "level"})
    if not out:
        return None
    note = (f"Key-driver rows link the Street Models tab: Consensus = its '{vendor}' column"
            + ("" if kind == "consensus" else f" ({kind}: no consensus export was filed, so this is one house's estimate, not the Street's)")
            + "; Internal = MOD. Rerun /model-street after a new vendor export; type over a label to make the row yours.")
    return {"rows": out, "vendor": vendor, "kind": kind, "source": "compare.json" if comp else "tab", "note": note}


# ---------------------------------------------------------------------------------------------------------------
# The six standard rows of the variance table (Revenue, Revenue growth, Gross margin, Operating margin, FCF, EPS):
# Internal links MOD (the forecast); Consensus links this tab's own Yahoo mean row for revenue and EPS, computes
# revenue growth from consensus revenue over last year's actual in MOD, and takes gross margin, operating margin and
# FCF from the Street Models tab's consensus column when that tab exists (Yahoo has none of those). Margins and EPS
# pair on the Street's basis: non-GAAP when both MOD and the vendor carry it, else GAAP, said in the row's note.
STANDARD = ["Revenue", "Revenue growth", "Gross margin", "Operating margin", "FCF", "EPS"]
# the Street Models tab's labels for the lines we need (model-street names them so)
TAB_LABELS = {"rev": "Revenue", "gp": "Gross profit", "gp_ng": "Non-GAAP gross profit", "oi": "Operating income",
              "oi_ng": "Non-GAAP operating income", "fcf": "Free cash flow"}


def _mod_rows(model):
    """{role: MOD row} by label within section (modrows' roles), leniently: a missing row is simply absent."""
    import modmap, modrows
    mm = modmap.ModMap(model)
    lines = [(r, k.split(" | ", 1)[0].lower(), modrows.norm(re.sub(r" #\d+$", "", k.split(" | ", 1)[1])))
             for k, r in mm.keys.items()]
    out = {}
    for name, sec, lab, _req in modrows.ROLES:
        hit = next((r for r, s, l in lines if re.search(sec, s) and re.search(lab, l)), None)
        if hit is not None:
            out[name] = hit
    fcf = [r for r, s, l in lines if re.search(modrows.FCF, l)]
    if fcf:
        out["fcf"] = fcf[-1]
    return mm, out


def _mod_col(mm, label):
    """The MOD column letter for a Consensus-tab period label ('Q4 26', 'FY 26'), with or without the E."""
    return next((mm.labels[c] for c in period_candidates(label) if c in mm.labels), None)


def _prior(label):
    """Last year's period label: 'Q4 26' -> 'Q4 25', 'FY 26' -> 'FY 25'."""
    m = re.match(r"^Q([1-4]) (\d{2})$", str(label or "").strip())
    if m:
        return f"Q{m.group(1)} {int(m.group(2)) - 1:02d}"
    m = re.match(r"^FY ?(\d{2}|\d{4})$", str(label or "").strip())
    if m:
        return f"FY {int(m.group(1)) - 1}"
    return None


def _cached(model, refs):
    """Cached values of MOD cells {key: 'COL<row>'} (None when the file has no cached value)."""
    wb = openpyxl.load_workbook(model, read_only=True, data_only=True)
    try:
        ws = wb["MOD"]
        return {k: ws[ref].value for k, ref in refs.items()}
    finally:
        wb.close()


def _consensus_vendor(tab, comp):
    vendors = (comp or {}).get("vendors") or []
    cons = next((v for v in vendors if v.get("kind") == "consensus"), None)
    if cons:
        return cons["name"], "consensus"
    others = [h for h in (tab or {}).get("headers", []) if h not in ("Ours", "Line", "Unit") and not h.startswith("Δ")]
    named = [h for h in others if "consensus" in h.lower()]
    return (named[0], "consensus") if named else (None, None)


def standard_fill(model, lab, mean_cells, fy_eps_mean=None):
    """The six standard rows: {label: {"cons": {q/fy/fy1: formula}, "internal": {...}, "unit", "note"}}, plus
    {"basis": {...}, "street": vendor name or None, "missing": [roles MOD lacks]}.
    lab = {"q": "Q4 26", "fy": "FY 26", "fy1": "FY 27"}; mean_cells = {"eps": {k: "J35"}, "rev": {k: "M35"}} on this
    tab; fy_eps_mean picks the EPS basis by evidence (the MOD EPS row whose cached FY value sits closest to the
    Street's; without cached values, non-GAAP when MOD has it). Formulas are written without the '='. The Revenue
    growth consensus formula uses the placeholder {REV} for the table's own consensus revenue cell of that period."""
    mm, R = _mod_rows(model)
    cols = {k: _mod_col(mm, lab.get(k)) for k in ("q", "fy", "fy1")}
    prior = {k: _mod_col(mm, _prior(lab.get(k))) for k in ("q", "fy", "fy1")}
    tab = read_tab(model)
    cmp_path = compare_path(model)
    comp = json.load(open(cmp_path, encoding="utf-8")) if os.path.exists(cmp_path) else None
    vendor, _kind = _consensus_vendor(tab, comp) if tab else (None, None)

    def mod(role, k):
        return f"MOD!${cols[k]}${R[role]}" if role in R and cols.get(k) else None

    def street(role, k):
        if not (tab and vendor):
            return None
        trow = tab["rows"].get(TAB_LABELS[role])
        col = next((_vendor_col(tab, vendor, p) for p in period_candidates(lab.get(k)) if _vendor_col(tab, vendor, p)), None)
        return f"{REF}!${col}${trow}" if trow and col else None

    # basis: non-GAAP where both sides have it
    gp_role = "gp_ng" if ("gp_ng" in R and any(street("gp_ng", k) for k in cols)) else "gp"
    oi_role = "oi_ng" if ("oi_ng" in R and any(street("oi_ng", k) for k in cols)) else "oi"
    eps_role = "eps_ng" if "eps_ng" in R else ("eps_gaap" if "eps_gaap" in R else None)
    eps_why = "non-GAAP (the Street's usual basis)" if eps_role == "eps_ng" else "GAAP (MOD has no non-GAAP EPS row)"
    if fy_eps_mean and "eps_ng" in R and "eps_gaap" in R and cols.get("fy"):
        v = _cached(model, {"ng": f"{cols['fy']}{R['eps_ng']}", "gaap": f"{cols['fy']}{R['eps_gaap']}"})
        if all(isinstance(x, (int, float)) for x in v.values()):
            pick = min(v, key=lambda x: abs(v[x] / fy_eps_mean - 1) if fy_eps_mean else 0)
            eps_role = "eps_ng" if pick == "ng" else "eps_gaap"
            eps_why = (f"{'non-GAAP' if pick == 'ng' else 'GAAP'}: MOD {lab['fy']} {v['ng']:.2f} non-GAAP / "
                       f"{v['gaap']:.2f} GAAP against the Street's {fy_eps_mean:.2f}")
    rows, missing = {}, [r for r in ("rev", "gp", "oi", "fcf", "eps_gaap") if r not in R]
    K = ("q", "fy", "fy1")
    rows["Revenue"] = {"unit": "level", "cons": {k: mean_cells["rev"][k] for k in K if mean_cells["rev"].get(k)},
                       "internal": {k: mod("rev", k) for k in K if mod("rev", k)},
                       "note": "Consensus: this tab's mean row (Yahoo). Internal: MOD revenue."}
    rows["Revenue growth"] = {"unit": "pct",
                              "cons": {k: f"IFERROR({{REV}}/MOD!${prior[k]}${R['rev']}-1,NA())" for k in K
                                       if mean_cells["rev"].get(k) and prior.get(k) and "rev" in R},
                              "internal": {k: f"IFERROR({mod('rev', k)}/MOD!${prior[k]}${R['rev']}-1,NA())" for k in K
                                           if mod("rev", k) and prior.get(k)},
                              "note": "Consensus revenue over last year's actual revenue in MOD; ours the same on MOD."}
    for label, role, base in (("Gross margin", gp_role, "rev"), ("Operating margin", oi_role, "rev")):
        rows[label] = {"unit": "pct",
                       "cons": {k: f"IFERROR({street(role, k)}/{street('rev', k)},NA())" for k in K
                                if street(role, k) and street("rev", k)},
                       "internal": {k: f"IFERROR({mod(role, k)}/{mod(base, k)},NA())" for k in K
                                    if mod(role, k) and mod(base, k)},
                       "note": (f"{'Non-GAAP' if role.endswith('_ng') else 'GAAP'} on both sides. Consensus: the Street "
                                f"Models tab's {vendor or 'consensus'} line over its revenue; ours: MOD.")}
    rows["FCF"] = {"unit": "level", "cons": {k: street("fcf", k) for k in K if street("fcf", k)},
                   "internal": {k: mod("fcf", k) for k in K if mod("fcf", k)},
                   "note": f"Consensus: the Street Models tab's {vendor or 'consensus'} free cash flow; ours: MOD's FCF row (SBC added back, as the Street defines it)."}
    rows["EPS"] = {"unit": "per_share", "cons": {k: mean_cells["eps"][k] for k in K if mean_cells["eps"].get(k)},
                   "internal": {k: mod(eps_role, k) for k in K if eps_role and mod(eps_role, k)},
                   "note": f"Consensus: this tab's mean row (Yahoo, the Street's basis). Internal: MOD {eps_why}."}
    return {"rows": rows, "basis": {"gm": gp_role, "om": oi_role, "eps": eps_role, "eps_why": eps_why},
            "street": vendor, "missing": missing}
