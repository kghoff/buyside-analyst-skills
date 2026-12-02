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
