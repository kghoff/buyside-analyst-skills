"""A vendor's model lists the metrics the Street tracks. A line MOD already has is no lead; a line it lacks is a lead
to the filing that prints it, never a number to type from the vendor (the house rule on typed numbers)."""
import os

import openpyxl

import kpi_scan


def tear_sheet(path):
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Pre-Earning Consensus"
    periods = ["1Q-26", "2Q-26", "3Q-26", "4Q-26E", "FY-26E"]
    for j, p in enumerate(periods, start=5):
        ws.cell(row=4, column=j, value=p)
        ws.cell(row=5, column=j, value="VA Actuals" if not p.endswith("E") else "Consensus")
        ws.cell(row=6, column=j, value=None if not p.endswith("E") else "Current")
    ws["D6"] = "Units"
    rows = [("Total medical device sales", "$M", [70, 75, 80, 86, 312]),
            ("Total medical devices - Y/Y growth", "%", [10, 11, 12, 13, 12]),
            ("Pediatric nutrition sales - US", "$M", [500, 510, 520, 530, 2060]),
            ("Thin line", "$M", [1, None, None, None, None])]
    for i, (lab, unit, vals) in enumerate(rows, start=8):
        ws.cell(row=i, column=3, value=lab)
        ws.cell(row=i, column=4, value=unit)
        for j, v in enumerate(vals, start=5):
            if v is not None:
                ws.cell(row=i, column=j, value=v)
    k = wb.create_sheet("Key")
    k["C8"], k["D8"] = "Consensus Calculated", "19-Nov-2026"
    wb.save(path)


def test_vendor_lines_mod_lacks_become_leads_and_matched_or_thin_ones_do_not(tmp_path):
    d = tmp_path / "Sellside Research" / "_Street Data"
    d.mkdir(parents=True)
    tear_sheet(d / "2026-11-19 Visible Alpha preview - tear.xlsx")
    known = {"medical devices sales", "revenue", "gross profit"}        # MOD column-B labels, normalised
    leads = kpi_scan.street_leads(str(tmp_path), known)
    labels = [lab for _, lab, *_ in leads]
    assert "Pediatric nutrition sales - US" in labels                  # the Street models it; MOD has no such row
    assert "Total medical device sales" not in labels                  # MOD has it (same words)
    assert "Total medical devices - Y/Y growth" not in labels          # a growth variant of a line MOD has
    assert "Thin line" not in labels                                   # fewer than four periods: noise
    vendor, lab, unit, n, span = leads[0]
    assert vendor == "Visible Alpha consensus" and unit == "mm" and n == 5
