# skills/model-momentum/scripts/stage.py
"""What later work exists for the ticker, and the read-only cross-check flags (spec 4.4). Reads the model and the
ticker folder; writes nothing. A flag names the skill to rerun: this skill never changes another skill's tab.

Short Check's verdict (B5) is a formula: a model built by model-short and never recalculated has no stored value, so
it is read from model-short's own record of what the cell must recalculate to (_model_work/model-short/layout.json,
"expected"); failing that, a warning. Valuation's verdict (B3) is a yellow input, a typed value, so it always reads.

usage (from build.py): detect(model_path, ticker, research_dir, result) -> {"line", "flags": [str], "warnings": [str]}"""
import glob
import json
import os

import openpyxl

VAL_VERDICT = "Overall verdict"      # model-valuation's A3 label: "Overall verdict (the agent's call: Buy / Hold / Sell)"
SHORT_VERDICT = "Verdict (the rule)"  # model-short's A5 label, value in B5


def _cell(ws, label):
    """(the B-cell ref, its stored value) right of the first column-A cell that starts with label, or (None, None)."""
    for i, row in enumerate(ws.iter_rows(min_col=1, max_col=2, values_only=True), 1):
        if isinstance(row[0], str) and row[0].strip().startswith(label):
            return f"B{i}", row[1]
    return None, None


def _recorded(model_path, skill, ref):
    """What the skill's last build recorded the cell must recalculate to (its layout.json "expected"), or None."""
    p = os.path.join(os.path.dirname(os.path.abspath(model_path)), "_model_work", skill, "layout.json")
    try:
        return (json.load(open(p)).get("expected") or {}).get(ref)
    except (OSError, ValueError):
        return None


def _pitch_call(pitch_dir):
    """The call in the newest pitch's Markdown (by modified time): write-pitch opens it with '**Call: Long. ...**'."""
    for path in sorted(glob.glob(os.path.join(pitch_dir, "*.md")), key=os.path.getmtime, reverse=True):
        with open(path, encoding="utf-8") as f:
            first = f.readline().strip().strip("*").strip()
        if first.startswith("Call:"):
            return first[5:].split(".")[0].strip()
    return None


def detect(model_path, ticker, research_dir, result):
    folder = os.path.join(research_dir, ticker)
    pitch_dir = os.path.join(folder, "Pitch")
    has_model = bool(model_path) and os.path.exists(model_path)
    sheets, val, short, warnings = [], None, None, []
    if has_model:
        wb = openpyxl.load_workbook(model_path, read_only=True, data_only=True)
        try:
            sheets = wb.sheetnames
            val = _cell(wb["Valuation"], VAL_VERDICT)[1] if "Valuation" in sheets else None
            ref, short = _cell(wb["Short Check"], SHORT_VERDICT) if "Short Check" in sheets else (None, None)
        finally:
            wb.close()
        if ref and short in (None, ""):
            short = _recorded(model_path, "model-short", ref)
            if short in (None, ""):
                warnings.append("Short Check verdict not readable until the model is recalculated in Excel (open and "
                                "save it), so the R-056 cross-check against it was skipped.")
    report = glob.glob(os.path.join(folder, "Filings Research", "*Filings Research Report.pdf"))
    line = ("pitched" if os.path.isdir(pitch_dir) else "short-checked" if "Short Check" in sheets
            else "valued" if "Valuation" in sheets else "research done" if report
            else "model only" if has_model else "no model")

    ov, quad = result["overlay"], result["quadrant"]["quadrant"]
    flags = []
    if str(val).strip().lower() == "buy" and quad == "off menu":            # spec 4.4: a Buy in an off-menu group
        flags.append("Valuation says Buy in an off-menu group; "
                     + ("the group is all against the long (R-055: wait or pair)." if ov["long"] == "wait or pair" else
                        "the 3-month and the numbers are against it, the 12-1 still up (R-055: half size at most).")
                     + " Rerun /model-valuation with the Momentum tab in place, or write the decoupling case.")
    if str(short).strip().lower() in ("alpha short", "filler short") and ov["short"] == "confirmed":
        flags.append("Short Check calls it a short in a confirmed neighborhood (R-056). Rerun /model-short: it now "
                     "reads this tab.")
    if os.path.isdir(pitch_dir) and _pitch_call(pitch_dir) == "Long" and ov["long"] == "wait or pair":
        flags.append("The pitch is a Long; the overlay says wait. Rerun /write-pitch.")
    return {"line": line, "flags": flags, "warnings": warnings}
