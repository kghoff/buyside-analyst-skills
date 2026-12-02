"""Step 0 - check that the street research can run, and plan the sell-side reader groups.

usage: python3 p2preflight.py --ticker T [--src DIR] [--as-of YYYY-MM-DD]
Prints JSON {status: ok|warn|unfiled|stop, missing: [{what, fix}], newer_docs, sellside, groups, src, out}.
unfiled = an original (PDF, screenshot, spreadsheet) in Sellside Research/ the manifest doesn't list yet: the skill
files and converts it with collect-documents' steps, then reruns. stop = no folder, no filings research report, or a
sell-side report without markdown. warn = company documents newer than the filings research's as-of date, or no sell-side reports (web only).
Writes <src>/Street Research/_work/run.json."""
import argparse, datetime, glob, json, os, re, sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.realpath(__file__)), "..", "..", "..", "lib"))
import settings  # noqa: E402
from p2common import COMPANY_NEWS, SELLSIDE, doc_date, load, p1_dir, phase_dir, save, sellside_items, work_dir

ORIGINALS = {"pdf", "png", "jpg", "jpeg", "xlsx", "xlsm", "csv"}   # what collect-documents' intake files (any case)
GROUP_WORDS = 15000
GROUP_FILES = 4


EXPERT_TIER = 2


def _chunks(items):
    out, cur, words = [], [], 0
    for it in items:
        if cur and (len(cur) >= GROUP_FILES or words + it["words"] > GROUP_WORDS):
            out.append(cur)
            cur, words = [], 0
        cur.append(it["label"])
        words += it["words"]
    if cur:
        out.append(cur)
    return out


def groups(items):
    """Reader groups. Expert calls (tier 2) are interviews, not research: a different reader prompt weighs the
    operator's vantage point and incentives, so they never share a group with reports. kind tells SKILL.md which
    prompt to dispatch; ids stay s1.. for reports (older work folders keep their names) and e1.. for expert calls."""
    reports = [it for it in items if it.get("tier") != EXPERT_TIER]
    experts = [it for it in items if it.get("tier") == EXPERT_TIER]
    return ([{"id": f"s{i + 1}", "kind": "sellside", "labels": g} for i, g in enumerate(_chunks(reports))]
            + [{"id": f"e{i + 1}", "kind": "expert", "labels": g} for i, g in enumerate(_chunks(experts))])


def phase1_as_of(sections):
    cover = os.path.join(sections, "00-cover.md")
    text = open(cover, encoding="utf-8").read() if os.path.exists(cover) else ""
    m = re.search(r"as of (\d{4}-\d{2}-\d{2})", text)
    return m.group(1) if m else None


def run(ticker, src, as_of):
    if not os.path.isdir(src):
        return {"status": "stop", "missing": [{"what": f"folder {src}", "fix": f"Run /collect-documents {ticker} first."}]}
    reports = sorted(glob.glob(os.path.join(p1_dir(src), "*Filings Research Report.md")))
    sections = os.path.join(p1_dir(src), "sections")
    if not reports or not os.path.isdir(sections):
        return {"status": "stop", "missing": [{"what": "filings research report",
                                                "fix": f"Run /research-filings {ticker} first; research-street starts from it."}]}
    items, missing = sellside_items(src), []
    m0 = load(os.path.join(src, "_manifest.json"), {}) or {}
    registered = {os.path.basename(f) for it in (m0.get("items") or {}).values() if it.get("category") == SELLSIDE
                  for f in (it.get("files") or [])}
    # any original the intake files (PDF, screenshot, spreadsheet) at the root or in a tier folder, not yet registered
    dropped = [p for p in glob.glob(os.path.join(src, SELLSIDE, "*")) + glob.glob(os.path.join(src, SELLSIDE, "*", "*"))
               if os.path.isfile(p) and os.path.splitext(p)[1].lstrip(".").lower() in ORIGINALS]
    new_files = sorted(os.path.basename(p) for p in dropped if os.path.basename(p) not in registered)
    if new_files:                                        # the skill files them itself (collect-documents' step 4 and 5), then reruns
        return {"status": "unfiled", "files": new_files,
                "missing": [{"what": "sell-side files not filed yet: " + ", ".join(new_files),
                             "fix": f"File and convert them (collect-documents' steps 4 and 5 for {ticker}), then rerun preflight."}]}
    for it in items:
        path = os.path.join(src, it["md"]) if it["md"] else None
        if not path or not os.path.exists(path):
            missing.append({"what": f"Markdown copy of {it['label']}",
                            "fix": f"Run /collect-documents {ticker}; its step 4 converts the sell-side PDFs."})
        else:
            it["words"] = len(open(path, encoding="utf-8").read().split())
    if missing:
        return {"status": "stop", "missing": missing}
    p1_as_of = phase1_as_of(sections)
    m = load(os.path.join(src, "_manifest.json"), {}) or {}
    newer = sorted(it["label"] for iid, it in (m.get("items") or {}).items()
                   if it.get("category") in COMPANY_NEWS and it.get("status") == "found" and p1_as_of
                   and (doc_date(iid, it["label"]) or "") > p1_as_of)
    run_json = {"ticker": ticker, "src": src, "as_of": as_of, "phase1_report": reports[-1],
                "phase1_sections": sections, "phase1_as_of": p1_as_of, "sellside": items,
                "groups": groups(items), "newer_docs": newer}
    save(os.path.join(work_dir(src), "run.json"), run_json)
    return {"status": "warn" if newer or not items else "ok", "missing": [], "newer_docs": newer,
            "sellside": len(items), "groups": len(run_json["groups"]), "src": src, "out": phase_dir(src)}


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--ticker", required=True)
    ap.add_argument("--src")
    ap.add_argument("--as-of", default=datetime.date.today().isoformat())
    a = ap.parse_args()
    src = a.src or os.path.join(settings.research_dir(), a.ticker.upper())
    print(json.dumps(run(a.ticker.upper(), src, a.as_of), indent=1))
