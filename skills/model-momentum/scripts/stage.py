# skills/model-momentum/scripts/stage.py
"""What later work exists for the ticker, and the read-only cross-check flags (spec 4.4). Reads the model and the
ticker folder; writes nothing. A flag names the skill to rerun: this skill never changes another skill's tab.

usage (from build.py): detect(model_path, ticker, research_dir, result) -> {"line": str, "flags": [str]}"""
import glob
import os

import openpyxl

VAL_VERDICT = "Overall verdict"      # model-valuation's A3 label: "Overall verdict (the agent's call: Buy / Hold / Sell)"
SHORT_VERDICT = "Verdict (the rule)"  # model-short's A5 label, value in B5


def _cell(ws, label):
    """The value right of the first column-A cell that starts with label, or None."""
    for row in ws.iter_rows(min_col=1, max_col=2, values_only=True):
        if isinstance(row[0], str) and row[0].strip().startswith(label):
            return row[1]
    return None


def _pitch_call(pitch_dir):
    """The call in the newest pitch's Markdown: write-pitch opens it with '**Call: Long. Action: ...**'."""
    for path in sorted(glob.glob(os.path.join(pitch_dir, "*.md")), reverse=True):
        with open(path, encoding="utf-8") as f:
            first = f.readline().strip().strip("*").strip()
        if first.startswith("Call:"):
            return first[5:].split(".")[0].strip()
    return None


def detect(model_path, ticker, research_dir, result):
    folder = os.path.join(research_dir, ticker)
    pitch_dir = os.path.join(folder, "Pitch")
    has_model = bool(model_path) and os.path.exists(model_path)
    sheets, val, short = [], None, None
    if has_model:
        wb = openpyxl.load_workbook(model_path, read_only=True, data_only=True)
        try:
            sheets = wb.sheetnames
            val = _cell(wb["Valuation"], VAL_VERDICT) if "Valuation" in sheets else None
            short = _cell(wb["Short Check"], SHORT_VERDICT) if "Short Check" in sheets else None
        finally:
            wb.close()
    report = glob.glob(os.path.join(folder, "Filings Research", "*Filings Research Report.pdf"))
    line = ("pitched" if os.path.isdir(pitch_dir) else "short-checked" if "Short Check" in sheets
            else "valued" if "Valuation" in sheets else "research done" if report
            else "model only" if has_model else "no model")

    ov = result["overlay"]
    flags = []
    if str(val).strip().lower() == "buy" and ov["long"] == "wait or pair":
        flags.append("Valuation says Buy; the group is all against the long (R-055: wait or pair). Rerun "
                     "/model-valuation with the Momentum tab in place, or write the decoupling case.")
    if str(short).strip().lower() in ("alpha short", "filler short") and ov["short"] == "confirmed":
        flags.append("Short Check calls it a short in a confirmed neighborhood (R-056). Rerun /model-short: it now "
                     "reads this tab.")
    if os.path.isdir(pitch_dir) and _pitch_call(pitch_dir) == "Long" and ov["long"] == "wait or pair":
        flags.append("The pitch is a Long; the overlay says wait. Rerun /write-pitch.")
    return {"line": line, "flags": flags}
