# skills/write-pitch/scripts/build_sheet.py
"""The two-page pitch sheet (.docx) the user rehearses with. Page 1: ticker / call / action / price, the 20-second
pitch, the 3-minute script, the napkin. Page 2: the hardest questions, what to know cold, the catalyst calendar
(date, event, up, down, R/R = up / |down|; up and down are our estimates), the ways to win and the pre-mortem.
usage: python3 build_sheet.py --plan pitch_plan.json --out XYZ_pitch_sheet.docx"""
import argparse
import os
import sys

from docx import Document
from docx.enum.text import WD_BREAK
from docx.oxml.ns import qn
from docx.shared import Inches
from docx.shared import Pt

sys.path.insert(0, os.path.dirname(os.path.realpath(__file__)))   # run with python3 -I
from common import catalyst_rr  # noqa: E402
from common import load  # noqa: E402
from common import pct_move  # noqa: E402
from fill import fill  # noqa: E402
from fill import label  # noqa: E402

FONT = "Arial"


def _style(doc):
    for name in ("Normal", "List Number", "List Bullet"):
        st = doc.styles[name]
        st.font.name = FONT
        st.font.size = Pt(8.5)
        st.element.rPr.rFonts.set(qn("w:eastAsia"), FONT)
        st.paragraph_format.space_after = Pt(1)
        st.paragraph_format.space_before = Pt(0)
        st.paragraph_format.line_spacing = 1.0
    sec = doc.sections[0]
    sec.left_margin = sec.right_margin = Inches(0.45)
    sec.top_margin = sec.bottom_margin = Inches(0.45)


def _head(doc, text, size=11):
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(4)
    p.paragraph_format.keep_with_next = True
    r = p.add_run(text)
    r.bold = True
    r.font.size = Pt(size)
    r.font.name = FONT
    return p


def build(plan, out):
    n = plan["numbers"]
    f = lambda t: fill(t, n)  # noqa: E731
    sheet = plan["pitch_sheet"]
    doc = Document()
    _style(doc)
    _head(doc, f"{plan['ticker']}  |  {plan['call']}  |  {f(plan['action'])}  |  {n['price']['shown']}", 16)
    _head(doc, "20-second pitch")
    doc.add_paragraph(f(plan["pitch_20s"]))
    _head(doc, "3-minute script")
    for step in sheet["script_3min"]:
        doc.add_paragraph(f(step), style="List Number")
    _head(doc, "On a napkin")
    for item in sheet["napkin"]:
        doc.add_paragraph(f(item), style="List Bullet")
    doc.paragraphs[-1].add_run().add_break(WD_BREAK.PAGE)   # break inside the last napkin line: no empty paragraph
    _head(doc, "The hardest questions")
    for qa in sheet["hard_questions"]:
        doc.add_paragraph().add_run(f(qa["q"])).bold = True
        doc.add_paragraph(f(qa["a"]))
    _head(doc, "Know cold")
    p = doc.add_paragraph()             # one run-on line, not a line per key: page 2 also holds the calendar and more
    for j, key in enumerate(sheet["know_cold"]):
        p.add_run(("   " if j else "") + f"{label(key)}: ").bold = True
        p.add_run(str(n[key]["shown"]))
    cat = next((s for s in plan.get("slides", []) if s.get("type") == "catalysts"), {})
    if cat.get("calendar"):
        _head(doc, "Catalyst calendar (up and down are our estimates)")
        rows = [["Date", "Event", "Up (our estimate)", "Down (our estimate)", "R/R"]]
        rows += [[e["date"], f(e["event"]), pct_move(e["up"]), pct_move(e["down"]),
                  f"{catalyst_rr(e['up'], e['down']):.1f}x"] for e in cat["calendar"]]
        widths = (0.85, 4.25, 0.95, 1.05, 0.5)     # inches: 7.6 between the margins; the event column takes the rest
        t = doc.add_table(rows=len(rows), cols=5)
        t.style = "Table Grid"
        t.autofit = False
        for c, w in enumerate(widths):
            t.columns[c].width = Inches(w)
        for k, (r, vals) in enumerate(zip(t.rows, rows)):
            for c, (cell, v) in enumerate(zip(r.cells, vals)):
                cell.width = Inches(widths[c])          # Word reads the cell widths, LibreOffice the column widths
                cell.text = v
                cell.paragraphs[0].paragraph_format.space_after = Pt(0)
                if k == 0:
                    cell.paragraphs[0].runs[0].bold = True
    if plan.get("ways_to_win"):
        _head(doc, "Ways to win")
        for w in plan["ways_to_win"]:
            doc.add_paragraph(f(w["how"]), style="List Bullet")
    if plan.get("stress_test"):
        _head(doc, "What kills it (the pre-mortem)")
        for x in plan["stress_test"]:
            p = doc.add_paragraph(style="List Bullet")
            p.add_run(f"{f(x['what_kills_it'])} ").bold = True
            p.add_run(f"({x['probability']:.0%}, our estimate). Tell-tale: {f(x['tell_tale'])}")
    os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
    doc.save(out)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--plan", required=True)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    print(build(load(a.plan), a.out))


if __name__ == "__main__":
    main()
