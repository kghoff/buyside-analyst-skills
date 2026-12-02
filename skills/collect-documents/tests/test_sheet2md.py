"""sheet2md.py: a spreadsheet dropped in Sellside Research becomes Markdown the agents can cite line by line."""
import json
import os
import subprocess
import sys

import openpyxl
import pytest

HERE = os.path.dirname(os.path.realpath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "scripts"))
import sheet2md as S  # noqa: E402


def book(path, sheets):
    wb = openpyxl.Workbook()
    wb.remove(wb.active)
    for title, rows in sheets:
        ws = wb.create_sheet(title)
        for r in rows:
            ws.append(r)
    wb.save(path)
    return str(path)


# why: a vendor grid puts "Price / Earnings" once over five period columns; without carrying it across, four
# columns would be headed only "NTM" / "FY-2026" and a reader could not tell P/E from EPS
def test_group_header_is_carried_across_its_columns(tmp_path):
    p = book(tmp_path / "grid.xlsx", [("Grid", [
        ["Ticker", None, "ABT"],
        [None, None, "Price / Earnings", None, "EPS", None],
        ["Company", "Ticker", "NTM", "FY-2026", "NTM", "FY-2026"],
        ["Alpha Co", "AAA", 17.76, 18.94, 5.9, 5.53],
        ["Beta Co", "BBB", 32.05, 44.21, 3.25, 2.35],
    ])])
    md = S.to_markdown(p)
    assert "| Company | Ticker | Price / Earnings NTM | Price / Earnings FY-2026 | EPS NTM | EPS FY-2026 |" in md
    assert "| Alpha Co | AAA | 17.76 | 18.94 | 5.9 | 5.53 |" in md
    assert "- Ticker: ABT" in md


# why: a tear sheet runs 600 lines in sections; each section must keep its own header so a cited line reads alone
def test_section_labels_start_a_new_table_with_the_header_repeated(tmp_path):
    p = book(tmp_path / "t.xlsx", [("Sheet", [
        ["Line item", "Units", "1Q-26", "2Q-26E"],
        ["Segments"],
        ["Nutrition sales", "$M", 2017, 2144.4],
        ["Income statement"],
        ["Total revenue", "$M", 11164, 12593.1],
        ["EPS - Diluted", "$Abs", 1.15, 1.3140],
    ])])
    md = S.to_markdown(p)
    assert md.count("| Line item | Units | 1Q-26 | 2Q-26E |") == 2
    assert "#### Segments" in md and "#### Income statement" in md
    assert "| Nutrition sales | $M | 2,017 | 2,144.4 |" in md
    assert "| EPS - Diluted | $Abs | 1.15 | 1.31 |" in md


# why: model-consensus's supplement.py reads an aggregator page by these exact header words; a vendor's own column
# names ("Broker", "Last Change", "Analyst Rating") would be invisible to it
def test_broker_table_is_rewritten_in_the_words_the_consensus_skill_reads(tmp_path):
    p = book(tmp_path / "tp.xlsx", [("Targets", [
        ["Target Price & Ratings"],
        ["Date", "2026-12-02"],
        [None, "Broker", "Analyst", "Last Change", "Consensus Status", "Analyst Rating", "Normalized Rating", "Target Price", "Current Implied Return", "Rating Action"],
        [None, "Bank A", "A. Analyst", "2026-12-01", "Current", "Outperform", "Buy", 124, 18.26, "Reiterate"],
        [None, "Company Announcements", "10Q", "2026-11-04", None, None, None, None, None, None],
        [None, "Bank B", "B. Analyst", "2026-10-02", "Not Current", "Buy", "Buy", 127, 21.13, None],
        [None, "Average", None, None, None, None, None, 125.5, 19.7, None],
        [None, "Median", None, None, None, None, None, 125.5, 19.7, None],
    ])])
    md = S.to_markdown(p)
    assert "| Firm | Analyst | Date | Consensus Status | Rating | Normalized Rating | Price Target | Implied return % | Action |" in md
    assert "| Bank A | A. Analyst | 2026-12-01 | Current | Outperform | Buy | 124 | 18.26 | Reiterate |" in md
    assert "Company Announcements" not in md.split("### Targets")[0]        # no rating: not an action
    assert "| Mean target | 125.5 |" in md and "| Median target | 125.5 |" in md
    assert md.index("### Broker ratings") < md.index("### Targets")         # the normalised copy comes first


# why: an add-in export looks like data but every cell is a live formula; converting it would file an empty document
def test_refuses_a_workbook_of_formulas_without_values(tmp_path):
    wb = openpyxl.Workbook()
    ws = wb.active
    ws["A1"] = "Total revenue"
    ws["B1"] = "=VENDORDATA(\"X\",\"rev\")"
    ws["B2"] = "=VENDORDATA(\"X\",\"eps\")"
    p = str(tmp_path / "addin.xlsx")
    wb.save(p)
    with pytest.raises(SystemExit, match="formulas with no stored values"):
        S.to_markdown(p)
    assert "re-export as values" in S.peek(p)["note"]


def test_csv_is_one_table(tmp_path):
    p = tmp_path / "e.csv"
    p.write_text("Metric,FY-2026,FY-2027\nRevenue,49979.4,53623.4\nEPS,5.52,5.93\n", encoding="utf-8")
    md = S.to_markdown(str(p))
    assert "| Metric | FY-2026 | FY-2027 |" in md and "| Revenue | 49,979.4 | 53,623.4 |" in md


# why: the manifest is the source of truth for every skill downstream; convert must add the Markdown twin there and
# keep the human rendering in step, exactly as the PDF converter does
def test_convert_writes_the_markdown_twin_and_updates_the_manifest(tmp_path):
    d = tmp_path / "T"
    tier = d / "Sellside Research" / "_Street Data"
    tier.mkdir(parents=True)
    label = "2026-12-02 Vendor consensus data - EPS grid"
    book(tier / f"{label}.xlsx", [("Est", [["Metric", "FY-2026", "FY-2027"], ["EPS", 5.52, 5.93], ["Revenue", 49979, 53623]])])
    man = {"ticker": "T", "items": {"sell:v": {"category": "Sellside Research", "label": label, "status": "found", "firm": "Vendor",
                                              "type": "consensus data", "tier": 6, "files": [f"Sellside Research/_Street Data/{label}.xlsx"]}}}
    (d / "_manifest.json").write_text(json.dumps(man), encoding="utf-8")
    assert S.pending(str(d))[0]["id"] == "sell:v"
    r = S.convert(str(d), "sell:v")
    md = tier / "_md" / f"{label}.md"
    assert md.exists() and r["md"] == f"Sellside Research/_Street Data/_md/{label}.md"
    assert md.read_text(encoding="utf-8").startswith(f"# {label}")
    m2 = json.loads((d / "_manifest.json").read_text(encoding="utf-8"))
    assert m2["items"]["sell:v"]["files"][-1] == r["md"]
    assert "sheet2md.py" in m2["items"]["sell:v"]["note"]
    assert "EPS grid" in (d / "_manifest.md").read_text(encoding="utf-8")
    assert S.pending(str(d)) == []


def test_cli_peek_prints_json(tmp_path):
    p = book(tmp_path / "x.xlsx", [("A", [["Ticker", "ABT"], ["Revenue", 1, 2]]), ("B", [["x"]])])
    out = subprocess.run([sys.executable, os.path.join(HERE, "..", "scripts", "sheet2md.py"), "peek", p], capture_output=True, text=True, check=True)
    j = json.loads(out.stdout)
    assert j["sheets"] == ["A", "B"] and j["firstLines"][0] == "Ticker | ABT"


def test_oversized_sheet_becomes_a_note_not_a_table(tmp_path):
    # Why: a reader agent gets whole files; a vendor model's 1,400-row tab would swamp its group. The data stays in
    # the spreadsheet, which model-street reads; the Markdown says so instead of printing it.
    import openpyxl
    import sheet2md
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Model"
    for r in range(1, sheet2md.MAX_ROWS + 5):
        ws.cell(row=r, column=1, value=f"line {r}")
        ws.cell(row=r, column=2, value=r)
    wb.create_sheet("Summary").append(["Revenue", 100])
    p = tmp_path / "big.xlsx"
    wb.save(p)
    md = sheet2md.to_markdown(str(p), title="big")
    assert "Sheet not converted" in md and "line 300" not in md
    assert "Revenue: 100" in md
