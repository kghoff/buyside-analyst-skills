# skills/model-earnings-before/scripts/context.py
"""Everything the earnings-analyst agent and build.py read: context.json (values and the formulas that make them),
context.md (the same for the agent, in one pass) and rowmap.md (MOD's row keys, to cite cells).

Facts only: the quarter being reported and its report date (Yahoo's when the print is still ahead, else estimated),
the model checks (checks.py), base rates and sigma (rates.py), links to Multiples / Consensus / Filings Charts
(links.py), the Street's spread and the current guide (links.dispersion, guide.py; R-150, R-160), Yahoo's implied move and last 4 surprises, code's answers (the valuation-and-performance set-up row, the
blow-up flags), the documents since the last print (docs.py) and the forecast to freeze.

usage: python3 context.py --model M --work W --ticker T [--values RECALCULATED.xlsx] [--research DIR]
       [--forecast-plan PATH] [--today YYYY-MM-DD] [--street-compare PATH]
(without --values, M is recalculated in LibreOffice into W/values first; --research defaults to
<research_dir>/<T>; --forecast-plan to <model dir>/_model_work/forecast/forecast_plan.json)"""
import argparse
import datetime as dt
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.realpath(__file__)))
import openpyxl  # noqa: E402
from openpyxl.utils import column_index_from_string as ci  # noqa: E402

import checks  # noqa: E402
import valbasis  # noqa: E402
import docs  # noqa: E402
import earnmath as em  # noqa: E402
import guide  # noqa: E402
import links  # noqa: E402
import periods as P  # noqa: E402
import rates  # noqa: E402
from modmap import ModMap  # noqa: E402

REQUIRED = {"MOD": "model-historicals", "Px Data": "model-price-history", "Px Events": "model-price-history",
            "Multiples": "model-multiples"}
OPTIONAL = {"Consensus": "model-consensus", "Valuation": "model-valuation", "Filings Charts": "research-filings"}
TAB = "Earnings"


def house(wb):
    """The rule's thresholds: the house defaults, or on a rerun the numbers the user keeps in band 8 of the Earnings
    tab (found by their column-A label, value in column B; text is ignored). Returns (thresholds, keys from the tab)."""
    H, mine = dict(em.HOUSE), []
    if TAB not in wb.sheetnames:
        return H, mine
    by = {lab: k for k, lab in em.HOUSE_LABEL.items()}
    for row in wb[TAB].iter_rows(min_row=1, max_col=2):
        a = getattr(row[0], "value", None)
        k = by.get(str(a).strip()) if a is not None else None
        v = row[1].value if len(row) > 1 else None
        if k and em._n(v):
            H[k] = v
            mine.append(k)
    return H, mine


def orientation(wb, warnings):
    """The seat the preview is written for (R-262): the house default (neither, the three-year holder) or, on a
    rerun, what the user typed in band 8 of the Earnings tab; a word that is not offense / defense / neither falls
    back to the default, with a warning."""
    out = {"value": em.HOUSE_ORIENTATION, "source": "house default"}
    if TAB not in wb.sheetnames:
        return out
    for row in wb[TAB].iter_rows(min_row=1, max_col=2):
        a = getattr(row[0], "value", None)
        if a is not None and str(a).strip() == em.ORIENT_LABEL:
            v = str(row[1].value if len(row) > 1 and row[1].value is not None else "").strip().lower()
            if v in em.ORIENTATIONS:
                return {"value": v, "source": "the user's Earnings tab (band 8)"}
            warnings.append(f"Band 8's orientation holds {row[1].value!r}, not offense / defense / neither: the "
                            f"preview uses the house default, {em.HOUSE_ORIENTATION}.")
    return out


def drivers(mm, plan_path, warnings):
    """The forecast plan's revenue-identity factors with a MOD row (at most 3), as model-dcf reads them."""
    if not plan_path or not os.path.exists(plan_path):
        warnings.append("No forecast plan found, so the key-driver rows are left out of the model checks and the "
                        "variance grid (rerun /model-forecast to add them).")
        return []
    out = []
    for t in (json.load(open(plan_path)).get("revenue_identity") or {}).get("terms", []):
        for f in t.get("factors", []):
            try:
                out.append({"name": f.get("name") or f["key"].split(" | ")[-1], "key": f["key"], "row": mm.row(f["key"])})
            except KeyError:
                warnings.append(f"The forecast plan's driver {f['key']!r} has no MOD row; left out.")
    return out[:3]


def mod_block(mm, g, rows, ck, drv):
    """The MOD periods, columns and values the variance grid links to: the quarter, the same quarter a year ago,
    the fiscal year, the year before and the year after."""
    fys = [p for p in mm.order if re.fullmatch(r"\d{4}E?", p)]
    i = fys.index(ck["fy"])
    per = {"q": ck["quarter"], "q_ly": mm.pyq(ck["quarter"]), "fy": ck["fy"],
           "fy_ly": fys[i - 1] if i else None, "fy1": fys[i + 1] if i + 1 < len(fys) else None}
    used = sorted(set(rows.values()) | {d["row"] for d in drv})
    vals = {}
    for r in used:
        vals[str(r)] = {}
        for k, p in per.items():
            v = g.get((r, ci(mm.col(p)))) if p else None
            vals[str(r)][k] = v if em._n(v) else (0.0 if v is None and p else None)
    return {"periods": per, "cols": {k: mm.col(p) for k, p in per.items() if p}, "rows": rows,
            "drivers": [{"name": d["name"], "row": d["row"]} for d in drv], "vals": vals}


def frozen(mm, g, q, fy):
    out = []
    for row, key, unit in mm.lines:
        vq, vf = g.get((row, ci(mm.col(q)))), g.get((row, ci(mm.col(fy))))
        out.append({"label": key, "row": row, "unit": unit, "q": vq if em._n(vq) else None,
                    "fy": vf if em._n(vf) else None})
    return out


def eps_basis(mm, g, rows, fy, cons):
    """R-905, say which E: our grid EPS is MOD's GAAP diluted line; Yahoo's mean is usually adjusted. The Street's
    basis is read from the evidence, as model-summary does: its current-year mean against our GAAP and our non-GAAP
    EPS for that year, whichever is closer. status: same / differ / unknown (no non-GAAP EPS row or no mean)."""
    out = {"ours": "GAAP diluted", "street": "unknown (Yahoo's mean, usually adjusted)", "status": "unknown"}
    street = (cons.get("eps_fy") or {}).get("value")
    val = lambda k: g.get((rows[k], ci(mm.col(fy)))) if k in rows else None   # noqa: E731
    gaap, ng = val("eps"), val("eps_ng")
    if not (em._n(street) and em._n(gaap) and em._n(ng)):
        return out
    if abs(street - ng) < abs(street - gaap):
        return {**out, "street": "non-GAAP (adjusted)", "status": "differ", "evidence": {"street": street,
                "gaap": gaap, "non_gaap": ng, "fy": fy}}
    return {**out, "street": "GAAP", "status": "same", "evidence": {"street": street, "gaap": gaap, "non_gaap": ng,
                                                                    "fy": fy}}


def street(disp, gd):
    """R-150 / R-160: the spread around each consensus mean (earnmath.dispersion on links.dispersion's cells) and
    where each current guide sits against the matching mean (earnmath.guide_position, in implied sigmas)."""
    val = lambda x: (x or {}).get("value")   # noqa: E731
    rows = []
    for k in links.SPREAD_KEYS:
        d = disp.get(k)
        if d:
            rows.append({"key": k, **d, "math": em.dispersion(val(d["mean"]), val(d["low"]), val(d["high"]),
                                                              val(d["n"]), [b["value"] for b in d["brokers"]])})
    by = {r["key"]: r for r in rows}
    for g in gd["guides"]:
        d = by.get(g["cons"])
        g["position"] = (em.guide_position(val(d["mean"]), g["low"], g["high"], d["math"]["sigma"]) if d
                         else None)
    return {"dispersion": rows, "guide": gd}


def street_models(path, quarter, fy, mod_grid):
    """/model-street's compare.json (the Street Models tab's data), read for the quarter being reported and its fiscal
    year: the consensus vendor's mean, low and high on every line it maps, the spread (range over the mean on a level
    or per-share line, bps on a growth or margin line), our own MOD value and where it sits in the range. Street data
    is the expectations bar (R-163); a wide spread is a debate, a narrow one is a bar (R-150). One house's estimate
    (a vendor model) rides along as context, never as the bar. {status: ok | missing | no_consensus, ...}."""
    if not path or not os.path.exists(path):
        return {"status": "missing", "path": path, "rows": {}, "vendor": None}
    C = json.load(open(path, encoding="utf-8"))
    cons = [v for v in C.get("vendors", []) if v.get("kind") == "consensus"]
    est = [v for v in C.get("vendors", []) if v.get("kind") == "estimate"]
    if not cons:
        return {"status": "no_consensus", "path": path, "rows": {}, "vendor": None,
                "vendors": [v.get("name") for v in C.get("vendors", [])]}
    vid, eid = cons[0]["id"], (est[0]["id"] if est else None)
    rows = {"quarter": [], "fy": []}
    for line in C.get("lines", []):
        ent = (line.get("vendors") or {}).get(vid) or {}
        if not ent.get("label"):
            continue
        for key, period in (("quarter", quarter), ("fy", fy)):
            mean = (ent.get("values") or {}).get(period)
            if not em._n(mean):
                continue
            hi, lo = (ent.get("high") or {}).get(period), (ent.get("low") or {}).get(period)
            col = (line.get("mod") or {}).get("col_of", {}).get(period)
            ours = mod_grid.get((line["mod"]["row"], ci(col))) if col else None
            pct = line["unit"] == "pct"
            spread = None
            if em._n(hi) and em._n(lo):
                spread = (hi - lo) * 1e4 if pct else ((hi - lo) / abs(mean) if mean else None)
            where = None
            if em._n(ours) and em._n(hi) and em._n(lo):
                where = "below" if ours < lo else "above" if ours > hi else "inside"
            vs = None
            if em._n(ours):
                vs = (ours - mean) * 1e4 if pct else (ours / mean - 1 if mean else None)
            e = ((line.get("vendors") or {}).get(eid) or {}).get("values", {}).get(period) if eid else None
            rows[key].append({"line": line["label"], "unit": line["unit"], "period": period, "mean": mean,
                              "high": hi if em._n(hi) else None, "low": lo if em._n(lo) else None, "spread": spread,
                              "ours": ours if em._n(ours) else None, "where": where, "vs_mean": vs,
                              "estimate": e if em._n(e) else None,
                              "cell": (ent.get("cells") or {}).get(period), "mod_row": line["mod"]["row"]})
    return {"status": "ok", "path": path, "vendor": cons[0]["name"], "asof": cons[0].get("asof"),
            "estimate_vendor": est[0]["name"] if est else None, "rows": rows,
            "file": os.path.basename(cons[0].get("file") or "")}


def _guide_kind(text):
    low = str(text or "").lower()
    if "eps" in low or "earnings per share" in low:
        return "eps"
    if "margin" in low:
        return "margin"
    if "organic" in low or "comparable" in low or "constant" in low:
        return "organic growth"
    if "revenue" in low or "sales" in low:
        return "revenue"
    return "other"


def vendor_guidance(path, guides, quarter, fy):
    """The guidance log a vendor model carries (compare.json `guidance`, Canalyst's Guidance tab: every forward guide
    with low / high / mid, its period and the release it came from), kept beside the guidance trail the readers built
    from the documents, for this quarter and fiscal year. Flags a guide in one and not the other, by (kind, period):
    the readers may have missed a release, or the vendor may carry a guide our documents never printed."""
    if not path or not os.path.exists(path):
        return {"status": "missing", "rows": [], "flags": []}
    C = json.load(open(path, encoding="utf-8"))
    want = {P.norm(quarter), P.norm(fy)}
    rows = []
    for g in C.get("guidance") or []:
        per = P.norm(g.get("period")) or g.get("period")
        if per in want:
            rows.append({**g, "period": per, "kind": _guide_kind(g.get("item"))})
    rows.sort(key=lambda r: (r.get("date") or ""), reverse=True)
    ours = {(_guide_kind(f"{g.get('title', '')} {g.get('key', '')} {g.get('cons', '')}"), P.norm(g.get("period")) or g.get("period"))
            for g in guides}
    theirs = {(r["kind"], r["period"]) for r in rows}
    flags = [f"{k} for {p}: in the readers' guidance trail, not in the vendor's log" for k, p in sorted(ours - theirs)]
    flags += [f"{k} for {p}: in the vendor's log, not in the readers' guidance trail (a release the readers may have missed)"
              for k, p in sorted(theirs - ours)]
    return {"status": "ok" if rows else "none for this quarter or year", "rows": rows, "flags": flags,
            "vendor": next((v.get("name") for v in C.get("vendors", []) if v.get("kind") == "estimate"), None)}


def _earn(work):
    p = os.path.join(work, "earnings.json")
    return json.load(open(p)) if os.path.exists(p) else {"error": "fetch_earnings.mjs was not run"}


def _research(ticker, research):
    if research:
        return research
    sys.path.insert(0, os.path.join(os.path.dirname(os.path.realpath(__file__)), "..", "..", "..", "lib"))
    import settings
    return os.path.join(settings.research_dir(), ticker)


def run(model, work, ticker, values=None, research=None, forecast_plan=None, today=None, street_compare=None):
    os.makedirs(work, exist_ok=True)
    today = today or dt.date.today().isoformat()
    if values is None:
        import lo
        values = lo.recalc(model, os.path.join(work, "values"))
    wb = openpyxl.load_workbook(values, read_only=True, data_only=True)
    for tab, skill in REQUIRED.items():
        if tab not in wb.sheetnames:
            raise SystemExit(f"model-earnings-before: the model has no {tab} tab. Run /{skill} first.")
    missing = [f"{t} (/{s})" for t, s in OPTIONAL.items() if t not in wb.sheetnames]
    H, from_tab = house(wb)
    g = {t: checks.grid(wb[t]) for t in (*REQUIRED, *[t for t in OPTIONAL if t in wb.sheetnames])}
    warnings = []
    orient = orientation(wb, warnings)
    mm = ModMap(values)
    rows = checks.find_rows(mm)
    vb = valbasis.choose(valbasis.lines(wb["MOD"]))["eps"]   # the print R/R prices the valuation EPS (R-110)
    wb.close()                                                 # read-only keeps the file open (Windows locks it)
    if vb["row"] is not None:
        rows["eps_val"] = vb["row"]
    if vb["warning"]:
        warnings.append(vb["warning"])
    plan_path = forecast_plan or os.path.join(os.path.dirname(os.path.abspath(model)), "_model_work", "forecast",
                                              "forecast_plan.json")
    drv = drivers(mm, plan_path, warnings)
    ck = checks.run(mm, g["MOD"], rows, drv)
    ck["ntm_eps"].update(basis="GAAP diluted" if vb["row"] is None else vb["text"], why=vb["why"])
    done = rates.release(g["Px Events"], ck["quarter"])
    if done and done[0].isoformat() <= today:
        warnings.append(f"MOD's first forecast quarter, {ck['quarter']}, was already reported on "
                        f"{done[0].isoformat()}: enter its actuals in MOD before previewing the next print")
    P = rates.px_data(g["Px Data"], ticker)
    pr = rates.prints(g["Px Events"], P, ticker)
    last = pr[0] if pr else None
    rt = {"prints": pr, "stats": em.base_stats([x["move"] for x in pr]), "vol": rates.vol(P),
          "rel": rates.rel_since(P, last), "close_range": rates.rng(P, "close"), "date_range": rates.rng(P, "date")}
    lk = {"multiples": links.multiples(g["Multiples"]),
          "consensus": links.consensus(g["Consensus"]) if "Consensus" in g else {}}
    guide_trail = links.guidance(g["Filings Charts"]) if "Filings Charts" in g else []
    ck["consensus_hockey"] = None
    rq = lk["consensus"].get("rev_q")
    h = checks.consensus_quarter(mm, g["MOD"], rows, ck["quarter"], rq)
    if h:
        ck["consensus_hockey"] = {"name": "Revenue: consensus quarter", "ref": rq["ref"], "cells": h}
    basis = eps_basis(mm, g["MOD"], rows, ck["fy"], lk["consensus"])
    if basis["status"] != "same":
        warnings.append(f"EPS basis: ours is {basis['ours']} (MOD), the Street's is {basis['street']}; the EPS "
                        "variance mixes bases" + (" (R-905)." if basis["status"] == "differ" else
                                                   " unless the Street reports GAAP (R-905)."))

    y = _earn(work)
    if y.get("error") or not em._n(y.get("price")):
        warnings.append(f"Yahoo failed ({y.get('error', 'no price')}): price from Px Data's last close, no implied "
                        "move, no surprise history.")
        lc = rates.last_close(P)
        price = {"value": lc["close"], "source": f"Px Data last close, {lc['date']}"}
        y = {"surprises": [], "implied_move": None, "earnings_date": None}
    else:
        price = {"value": y["price"], "source": f"Yahoo Finance, {y['asof']}"}
    ed = (y.get("earnings_date") or "")[:10]
    if ed and ed > today:
        report = {"value": ed, "estimated": False, "source": f"Yahoo Finance, {y.get('asof')}"}
        implied = y.get("implied_move")
    else:
        est = rates.next_date(g["Px Events"], ck["quarter"])
        report = {"value": est["value"] if est else None, "estimated": True,
                  "source": (f"estimated: last year's release ({est['base']}, {est['from']}) + 52 weeks" if est
                             else "unknown: Yahoo has no date yet and Px Events has no release for last year's quarter")}
        implied = None
        if y.get("implied_move") is not None:
            warnings.append("Yahoo's implied move was dropped: its earnings date is not ahead of today, so the "
                            "straddle holds no print.")
    days = ((dt.date.fromisoformat(report["value"]) - dt.date.fromisoformat(today)).days
            if report["value"] else None)
    pe_pct = lk["multiples"].get("pe_pct", {}).get("value")
    b = ck["blowup"]
    code = {"setup": {"value_perf": em.setup_code(pe_pct, rt["rel"]["value"], H)},
            "blowups": em.blowups(b["margin_range"]["value"], b["ttm_ni"]["value"], b["ttm_fcf"]["value"],
                                  b["cash"]["value"], pe_pct, H)}
    root = _research(ticker, research)
    st = street(links.dispersion(g["Consensus"]) if "Consensus" in g else {},
                guide.current(root, ck["fy"], ck["quarter"], today))
    cpath = street_compare or os.path.join(os.path.dirname(os.path.abspath(model)), "_model_work", "model-street",
                                           "compare.json")
    sm = street_models(cpath, ck["quarter"], ck["fy"], g["MOD"])
    vg = vendor_guidance(cpath, st["guide"]["guides"], ck["quarter"], ck["fy"])
    new_docs = docs.since(root, last["event_date"]) if last else []      # from the release day, not the reaction
    if not new_docs:
        warnings.append("No documents dated on or after the last print: rerun /collect-documents, or drop the "
                        "latest broker previews into Sellside Research, then rerun this step.")
    ctx = {"ticker": ticker, "today": today, "values": os.path.abspath(values), "research": root,
           "price": price, "quarter": ck["quarter"], "fy": ck["fy"], "report_date": report, "days_to_print": days,
           "checks": ck, "mod": mod_block(mm, g["MOD"], rows, ck, drv), "rates": rt, "links": lk, "guidance": guide_trail,
           "yahoo": {"implied_move": implied, "surprises": y.get("surprises") or [], "straddle": y.get("straddle")},
           "code": code, "street": st, "street_models": sm, "vendor_guidance": vg, "house": H, "house_from_tab": from_tab, "orientation": orient, "eps_basis": basis,"last_print": last["date"] if last else None,
           "last_release": last["event_date"] if last else None, "new_docs": new_docs,
           "frozen": frozen(mm, g["MOD"], ck["quarter"], ck["fy"]), "missing": missing, "warnings": warnings}
    json.dump(ctx, open(os.path.join(work, "context.json"), "w"), indent=1, default=str)
    open(os.path.join(work, "context.md"), "w").write(_md(ctx))
    import modmap
    modmap.rowmap(values, os.path.join(work, "rowmap.md"))
    return ctx


def _md(c):
    L = [f"# {c['ticker']} earnings preview: context ({c['today']})", "",
         f"Quarter being reported: {c['quarter']} (fiscal year {c['fy']})",
         f"Report date: {c['report_date']['value']} ({c['report_date']['source']}); days to print: {c['days_to_print']}",
         f"Price: {c['price']['value']} ({c['price']['source']})",
         f"Last print (reaction day): {c['last_print']}; released {c['last_release']}",
         f"Missing optional tabs: {', '.join(c['missing']) or 'none'}",
         f"Orientation: {c['orientation']['value']} ({c['orientation']['source']}; R-262: neither / defense leads "
         "with the thesis checkpoint, and an add needs the offense case)",
         "Rule thresholds from the user's Earnings tab: " + (", ".join(f"{k} = {c['house'][k]}" for k in
                                                                        c["house_from_tab"]) or "none (house defaults)"),
         "", "## Warnings"]
    L += [f"- {w}" for w in c["warnings"]] or ["- none"]
    L += ["", "## Model checks (value ; formula)"]
    for m in c["checks"]["metrics"]:
        L.append(f"### {m['name']} (MOD row {m['row']})")
        L += [f"- {k}: {v['value'] if isinstance(v, dict) else v}" + (f" ; ={v['formula']}" if isinstance(v, dict) else "")
              for k, v in m["cells"].items()]
    h2 = c["checks"]["h2"]
    L += [f"- Second-half share of {c['fy']} revenue: {h2['share']['value']} (5-year average {h2['avg']['value']})",
          f"- NTM EPS ({', '.join(c['checks']['ntm_eps']['periods'])}; {c['checks']['ntm_eps'].get('basis', 'GAAP diluted')}, "
          f"the valuation EPS the print R/R uses): {c['checks']['ntm_eps']['value']}. {c['checks']['ntm_eps'].get('why', '')}",
          f"- Tax rate this quarter: {c['checks']['tax']['rate']['value']} (average of the last 20 actual quarters "
          f"{c['checks']['tax']['avg']['value']}; tax-driven beats don't move stocks, R-149)"]
    h = c["checks"].get("consensus_hockey")
    if h:
        L.append(f"- Hockey-stick test on the consensus quarter ({h['ref']}): " +
                 ", ".join(f"{k} {v['value'] if isinstance(v, dict) else v}" for k, v in h["cells"].items()))
    b = c["eps_basis"]
    L += [f"- EPS basis: ours {b['ours']}; the Street's {b['street']} ({b['status']}; R-905)", "",
          "## Base rates (newest first: date, day move, idio, run-up, drift)"]
    L += [f"- {p['date']}: {p['move']}, {p['idio']}, {p['run_up']}, {p['drift']} ({p['refs']['move']})"
          for p in c["rates"]["prints"]]
    L += [f"Stats: {json.dumps(c['rates']['stats'])}", f"Daily sigma: {c['rates']['vol']['value']}",
          f"Stock vs SPY since the last print: {c['rates']['rel']['value']}",
          f"Options-implied move: {c['yahoo']['implied_move']}",
          f"Last 4 EPS surprises (Yahoo): {json.dumps(c['yahoo']['surprises'])}", "", "## Links (cell = value)"]
    for grp in ("multiples", "consensus"):
        L += [f"- {grp}.{k}: {v['ref']} = {v['value']}" for k, v in c["links"][grp].items() if isinstance(v, dict)]
    L += ["", "## Guidance trail (Filings Charts)"]
    for bl in c["guidance"]:
        L.append(f"- {bl['title']}: habitual raiser {bl['habitual']}; " +
                 "; ".join(f"{r['year']} {r['vs_mid']['value']} ({r['vs_mid']['ref']})" for r in bl["rows"]))
    L += _street_md(c)
    L += _street_models_md(c)
    L += ["", "## Code's answers", json.dumps(c["code"]), "", "## House thresholds", json.dumps(c["house"]), "",
          "## Documents since the last print (read them all; cite file.md:line, relative to the research folder)"]
    L += [f"- {d['date']} | {d['category']} | {d['label']} | {d['md']}" for d in c["new_docs"]] or ["- none"]
    return "\n".join(L) + "\n"


def _f(v, nd=4):
    return f"{v:.{nd}g}" if em._n(v) else "n/a"


def _street_md(c):
    """The spread around each consensus mean and where the current guide sits (R-150, R-160)."""
    st = c.get("street") or {"dispersion": [], "guide": {"guides": [], "status": guide.NONE, "source": None}}
    L = ["", "## Street dispersion (Consensus tab; R-150, R-160: consensus is an average of a distribution)"]
    if not st["dispersion"]:
        L.append("- No Consensus tab mean / high / low rows: run /model-consensus.")
    for d in st["dispersion"]:
        m, ref = d["math"], lambda x: f"{x['value']} ({x['ref']})" if x else "n/a"   # noqa: E731
        L.append(f"- {d['head']}: mean {ref(d['mean'])}, low {ref(d['low'])}, high {ref(d['high'])}, "
                 f"# of estimates {ref(d['n'])}")
        if m["status"] != "ok":
            L.append(f"  - spread: {m['status']}")
        else:
            pc = lambda v: f"{v:.1%}" if em._n(v) else "n/a"   # noqa: E731
            L.append(f"  - range (high − low) {_f(m['range'])} = {pc(m['range_pct'])} of the mean; implied σ "
                     f"(range ÷ 4), approximate {_f(m['sigma'])} = {pc(m['sigma_pct'])} of the mean")
        bs = ", ".join(f"{b['firm']} {b['value']} ({b['ref']})" for b in d["brokers"]) or "none"
        L.append(f"  - σ from broker reports ({m['broker_n']}): " + (_f(m["broker_sigma"]) if m["broker_sigma"] is not None
                                                                     else em.FEW_BROKERS) + f"; reports: {bs}"
                 + (f"; stale, left out: {', '.join(d['stale'])}" if d["stale"] else ""))
    gd = st["guide"]
    L += ["", "## Current guide (latest range said by today; R-160)"]
    if not gd["guides"]:
        L.append(f"- {gd['status']}")
    else:
        L.append(f"- Source: {gd['source']}/*/guidance.csv (research-filings' readers and model-update's "
                 "update_<quarter> folders, filtered by model_handoff.json's guidance blocks)")
    for g in gd["guides"]:
        pr = f" (printed {g['printed'][0]}-{g['printed'][1]}, × {g['scale']})" if g["scale"] != 1 else ""
        line = (f"- {g['title']} {g['period']} ({g['basis']}): {g['low']:g}-{g['high']:g}{pr}, midpoint "
                f"{(g['low'] + g['high']) / 2:g}; {g['date']}, {'hard' if g['hard'] else 'soft'}, {g['source']} "
                f"[{g['file']}]")
        p = g.get("position")
        if not g["cons"]:
            line += "; no consensus mean to compare on the Consensus tab"
        elif not p:
            line += "; no consensus mean on the Consensus tab"
        else:
            mean = next(d["mean"]["value"] for d in st["dispersion"] if d["key"] == g["cons"])
            line += (f"; consensus mean {mean} is {p['where']} the guided range; (mean − midpoint) ÷ implied σ = "
                     f"{_f(p['z'], 3)}")
        L.append(line)
    return L


def _fmt(v, unit):
    if not em._n(v):
        return "n/a"
    if unit == "pct":
        return f"{v:.1%}"
    if unit == "per_share":
        return f"{v:.2f}"
    return f"{v:,.0f}" if abs(v) >= 1000 else f"{v:,.1f}"


def _street_models_md(c):
    """Street dispersion by line (the Street Models tab's data) and the vendor's guidance log, when /model-street
    has run; one line saying so when it has not."""
    sm, vg = c.get("street_models") or {"status": "missing"}, c.get("vendor_guidance") or {"status": "missing"}
    L = ["", "## Street dispersion by line (Street Models tab, /model-street; R-150, R-160, R-163)"]
    if sm["status"] == "missing":
        L.append("- Not available: /model-street has not run on this model (no compare.json). Run it after the "
                 "forecast to see the Street's range on every line it maps.")
    elif sm["status"] == "no_consensus":
        L.append(f"- compare.json has no consensus vendor (only {', '.join(sm.get('vendors') or [])}): a vendor model "
                 "is one house's estimate, not the bar; nothing to read as dispersion.")
    else:
        L.append(f"- Source: {sm['vendor']} (consensus, as of {sm.get('asof')}; {sm.get('file')}), read through "
                 f"{os.path.basename(sm['path'])}. Spread = (high − low) ÷ mean on a level or per-share line, "
                 "high − low in bps on a growth or margin line. 'where' says where our MOD value sits in the "
                 "Street's range: a wide spread is a debate, a narrow one is a bar; our number outside the range "
                 "is a variant view that needs its evidence named." +
                 (f" The '{sm['estimate_vendor']}' column is one house's estimate, context only." if sm.get("estimate_vendor") else ""))
        for key, title in (("quarter", c["quarter"]), ("fy", c["fy"])):
            rows = sm["rows"].get(key) or []
            L.append(f"### {title}: {len(rows)} lines")
            for r in rows:
                u = r["unit"]
                sp = ("n/a" if r["spread"] is None else (f"{r['spread']:,.0f} bps" if u == "pct" else f"{r['spread']:.1%} of the mean"))
                vs = ("n/a" if r["vs_mean"] is None else (f"{r['vs_mean']:+,.0f} bps" if u == "pct" else f"{r['vs_mean']:+.1%}"))
                L.append(f"- {r['line']} ({u}): consensus {_fmt(r['mean'], u)}, low {_fmt(r['low'], u)}, high "
                         f"{_fmt(r['high'], u)}, spread {sp}; ours {_fmt(r['ours'], u)} (MOD row {r['mod_row']}), "
                         f"{r['where'] or 'n/a'} the range, ours vs mean {vs}"
                         + (f"; one house {_fmt(r['estimate'], u)}" if r.get("estimate") is not None else "")
                         + (f" [{r['cell']}]" if r.get("cell") else ""))
    L += ["", "## Vendor guidance log (a vendor model's Guidance tab, through compare.json), beside the readers' trail"]
    if vg["status"] == "missing":
        L.append("- Not available: no compare.json (see above).")
    else:
        L.append(f"- {vg.get('vendor') or 'vendor'}: {vg['status']}")
        for r in vg["rows"]:
            rng = " / ".join(f"{x:g}" for x in (r.get("low"), r.get("high"), r.get("mid")) if em._n(x))
            L.append(f"- {r['period']} {r.get('item')} ({r['kind']}): {rng or 'n/a'}; said {r.get('date')}, {r.get('source')}")
        for f in vg["flags"]:
            L.append(f"- FLAG: {f}")
    return L


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--model", required=True)
    ap.add_argument("--work", required=True)
    ap.add_argument("--ticker", required=True)
    ap.add_argument("--values")
    ap.add_argument("--research")
    ap.add_argument("--forecast-plan")
    ap.add_argument("--today")
    ap.add_argument("--street-compare", help="/model-street's compare.json (default: <model dir>/_model_work/model-street/compare.json)")
    a = ap.parse_args()
    c = run(a.model, a.work, a.ticker.upper(), a.values, a.research, a.forecast_plan, a.today, a.street_compare)
    print(json.dumps({"quarter": c["quarter"], "report_date": c["report_date"], "price": c["price"],
                      "code": c["code"], "new_docs": len(c["new_docs"]), "missing": c["missing"],
                      "warnings": c["warnings"]}, indent=1, default=str))


if __name__ == "__main__":
    main()
