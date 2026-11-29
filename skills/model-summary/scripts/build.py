# skills/model-summary/scripts/build.py
"""Build the SUM tab into a copy of the user's model. SUM goes first (left of MOD); every number links to its home
tab; the yellow boxes are write-pitch's; a rerun keeps whatever was typed in them (found by label).

usage: python3 build.py --model M --work W --ticker T --out W/out.xlsx
Prints the report's facts as JSON. Writes W/layout.json and W/inputs_written.next.json (copyover.py promotes it)."""
import argparse
import datetime as dt
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.realpath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "..", "..", "..", "lib"))
import openpyxl  # noqa: E402

import adv as advmod  # noqa: E402
import layout  # noqa: E402
import links  # noqa: E402
from tabkit import W, changed_parts, move_first, resolve_values, tab_parts  # noqa: E402
from xlsx import CT, Package, Styles, comments_parts  # noqa: E402

TAB = "SUM"
OLD_BAND = 0.03          # the Street variance band's default before 2026-11-28 (now 5%); a rerun warns if it remains


def defaults(L):
    return {"Action": "=" + L["val"]["action"], "Buy price": "", "No-brainer price": "", layout.BAND: 0.05,
            layout.FLAG: 0.20, layout.BASIS: "auto", layout.FCF_FLAG: 0.10,
            "Mgmt contact": "", "Thesis Summary": "", "Trading Plan": "", "Valuation Thoughts": ""}


def read_existing(model):
    """{label: value now} for every yellow cell on the current SUM tab, and the retired ones (layout.LEGACY) so the
    build can say they are gone (None: no SUM tab)."""
    wb = openpyxl.load_workbook(model, read_only=True)
    try:
        if TAB not in wb.sheetnames:
            return None
        g = links.grid(wb[TAB])
    finally:
        wb.close()
    out = {}
    for (r, c), v in g.items():
        at = {**layout.INPUT_OFFSET, **layout.LEGACY}
        if isinstance(v, str) and v.strip() in at:
            dc, dr = at[v.strip()]
            out[v.strip()] = g.get((r + dr, c + dc))
    return out


def write_tab(pkg, w):
    """Replace SUM whole, put it first, attach the notes."""
    if TAB in [s[0] for s in pkg.sheets()]:
        pkg.remove_sheet(TAB)
    part = pkg.add_sheet(TAB, "")
    move_first(pkg, TAB)
    lrid = None
    if w.notes:
        pkg.content_default("vml", "application/vnd.openxmlformats-officedocument.vmlDrawing")
        ids = [int(x) for p, data in pkg.parts.items() if p.endswith(".vml")
               for d in re.findall(rb'<o:idmap v:ext="edit" data="([\d,\s]+)"', data) for x in re.findall(rb"\d+", d)]
        cn, vn = pkg.free("xl/comments{}.xml"), pkg.free("xl/drawings/vmlDrawing{}.vml")
        cx, vml = comments_parts(w.notes, max(ids + [0]) + 1)
        pkg.put(f"xl/comments{cn}.xml", cx)
        pkg.put(f"xl/drawings/vmlDrawing{vn}.vml", vml)
        lrid = pkg.attach(part, "vml", f"xl/drawings/vmlDrawing{vn}.vml")
        pkg.attach(part, "comments", f"xl/comments{cn}.xml", CT["comments"])
    pkg.put(part, w.sh.xml(None, lrid))
    return part


def build(model, work, ticker, out, research_dir, fetch=advmod.yahoo, today=None):
    if os.path.abspath(out) == os.path.abspath(model):
        raise SystemExit("model-summary: --out must be a copy, not the model itself.")
    os.makedirs(work, exist_ok=True)
    L = links.collect(model)
    A = advmod.adv(model, L["mult"]["adv"], research_dir, ticker, work, fetch)
    p = os.path.join(work, "inputs_written.json")
    written = json.load(open(p)) if os.path.exists(p) else None
    existing = read_existing(model)
    warnings = []
    if existing is not None and written is None:
        warnings.append("There is no inputs_written.json (the record of what the last build wrote), so every yellow "
                        "cell that differs from the default is treated as typed by you or write-pitch.")
    used, users = resolve_values(existing, written, defaults(L))
    if existing and layout.MBAND in existing:
        warnings.append(f"The old yellow '{layout.MBAND}' cell (it held {existing[layout.MBAND]!r}) is gone: margins "
                        "now show in bps, unshaded; only levels (EPS, revenue, EBITDA, FCF) are shaded.")
    if layout.BAND in users and written is None and isinstance(used[layout.BAND], (int, float)) \
            and abs(used[layout.BAND] - OLD_BAND) < 1e-12:
        warnings.append("The Street variance band holds 3%, the old default, and there is no record of who typed it, "
                        "so it is kept. The house band is now 5%: type 0.05 there (or your own) and rerun.")
    if not L["mod"]["fcf_after_sbc"]:
        warnings.append("MOD has no 'FCF after SBC' row, so SUM's NTM FCF and FCF yield use the plain FCF row (SBC "
                        "added back; it runs high) and the 10% cheap flag is off. Rerun /model-ratios to add the row.")
    L["street_basis"] = sb = links.street_basis(L, model, work, used[layout.BASIS], warnings)
    St = L["street"]
    if "gm" in St["metrics"] and not L["mod"]["rows"]["gp"]:
        warnings.append("The Street has a gross margin but MOD has no Gross Profit row, so SUM skips it.")
        del St["metrics"]["gm"]
    for h in St["unmapped"]:
        warnings.append(f"The Consensus tab has a '{h}' column SUM has no mapping for (links.STREET_MAP), so it is "
                        "skipped. Add it to the table to compare it.")

    pkg = Package(model)
    st = Styles(pkg.text("xl/styles.xml"))
    old = tab_parts(pkg, TAB)
    w = W(st, users)
    R = layout.lay_out(w, L, A, used, ticker, today or dt.date.today())
    w.sh.comments = w.notes
    w.sh.widths.update({1: 2, 2: 52, 3: 14, 4: 13, 5: 38, **{k: 11 for k in range(6, 15)}, 15: 2, 16: 34,
                        **{k: 11 for k in range(17, 22)}, 22: 2, **{k: 11 for k in range(23, 28)}})
    part = write_tab(pkg, w)
    pkg.put("xl/styles.xml", st.render())
    pkg.finish()
    pkg.save(out)
    import notebox
    notebox.fix(out, out, since=model)
    bad = changed_parts(model, out, old | tab_parts(Package(out), TAB) | {part})
    if bad:
        os.remove(out)
        raise SystemExit("model-summary: the build changed parts it must not touch: " + ", ".join(bad))

    fy = [y for y in L["mod"]["years"] if y.endswith("E")]
    src = ("the Consensus tab's latest snapshot " + St["snapshot"]) if St["source"] == "consensus" else \
        "the Multiples forward table (no Consensus tab estimates found)"
    names = {k: nm for k, _, nm in links.STREET_MAP.values()}
    for key in ["eps", "rev"] + [k for k in St["metrics"] if k not in ("eps", "rev")]:
        miss = [y for y in fy if y not in St["metrics"].get(key, {})]
        if miss:
            warnings.append(f"No Street {names[key]} from {src} for " + ", ".join(miss) + ": those Street cells "
                            "show n/a.")
    pos = L["val"].get("position")
    if pos and str(pos["value"]).strip().lower() == "short":
        warnings.append("Valuation is set to a short; SUM's % returns and their colours are long-side math. Read "
                        "them inverted.")
    if "Action" in users:
        warnings.append(f"Action holds {used['Action']!r}, typed over Valuation's verdict; it no longer follows "
                        "Valuation. Clear the cell and rerun to link it again.")
    json.dump({"refs": R, "kinds": w.kinds, "notes": w.notes, "inputs": w.inputs, "users": sorted(users),
               "irr_years": L["val"]["irr"]["years"]["ref"], "warnings": warnings},
              open(os.path.join(work, "layout.json"), "w"), indent=0, default=str)
    json.dump({lab: {"value": v, "user": lab in users} for lab, v in used.items()},
              open(os.path.join(work, "inputs_written.next.json"), "w"), indent=1, default=str)
    return {"tab": TAB, "primary": L["val"]["kind"], "ntm_quarters": L["mod"]["ntm_quarters"],
            "years": L["mod"]["years"],
            "street": {"source": St["source"], "snapshot": St["snapshot"],
                       "eps_years": sorted(St["metrics"].get("eps", {})), "rev_years": sorted(St["metrics"].get("rev", {})),
                       "metrics": {k: sorted(v) for k, v in St["metrics"].items()}, "unmapped": St["unmapped"]},
            "street_basis": {k: sb[k] for k in ("chosen", "source", "evidence")},
            "ebitda": "adjusted" if L["mod"].get("ebitda_adj") else "GAAP (operating income + D&A)",
            "tree": [b["name"] for b in L["val"]["tree"]], "ladder_rungs": len(L["val"]["ladder"]),
            "adv": {"route": A["route"], "note": A["note"]}, "users_kept": sorted(users),
            "action_follows_valuation": "Action" not in users, "warnings": warnings}


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--model", required=True)
    ap.add_argument("--work", required=True)
    ap.add_argument("--ticker", required=True)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    import settings
    print(json.dumps(build(a.model, a.work, a.ticker.upper(), a.out, settings.research_dir()), indent=1, default=str))


if __name__ == "__main__":
    main()
