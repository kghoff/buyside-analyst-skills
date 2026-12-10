"""Reconciliation layout first met at WEX: adjusted net income is walked in alternating '$ | per diluted share'
columns, one table for the quarter and another for the year, from 'Net income attributable to shareholders' to
'Adjusted net income attributable to shareholders'. Read as plain columns, a per-share figure became a period's
dollar amount (Q1 23 'stock-based compensation 0.63')."""
import json, os, subprocess, sys

import openpyxl

from ng_extract import interleaved_tables, interleaved_candidates, interleaved_shares

SCRIPTS = os.path.join(os.path.dirname(__file__), "..", "scripts")
S = {"path": "Press Releases/_md/2025 Q4 TEST release 2026-02-04.md", "type": "release"}

Q4 = """Reconciliation of GAAP Net Income Attributable to Shareholders to Non-GAAP Adjusted Net Income Attributable to Shareholders

|  | Three Months Ended December 31, |
| --- | --- |
|  | 2025 |  | 2024 |
|  |  |  | per diluted share |  |  |  | per diluted share |
| Net income attributable to shareholders | $ | 84.3 |  |  | $ | 2.41 |  |  | $ | 63.9 |  |  | $ | 1.60 |  |
| Net foreign currency (gain) loss | (3.1) |  |  | (0.09) |  |  | 16.4 |  |  | 0.42 |  |
| Acquisition-related intangible amortization | 46.9 |  |  | 1.34 |  |  | 49.9 |  |  | 1.25 |  |
| Stock-based compensation | 23.1 |  |  | 0.66 |  |  | 22.1 |  |  | 0.55 |  |
| Impairment charge | 9.9 |  |  | 0.28 |  |  | — |  |  | — |  |
| Tax related items | (17.4) |  |  | (0.49) |  |  | (9.4) |  |  | (0.25) |  |
| Adjusted net income attributable to shareholders | $ | 143.7 |  |  | $ | 4.11 |  |  | $ | 142.9 |  |  | $ | 3.57 |  |

|  | Year Ended December 31, |
| --- | --- |
|  | 2025 |  | 2024 |
|  |  |  | per diluted share |  |  |  | per diluted share |
| Net income attributable to shareholders | $ | 304.1 |  |  | $ | 8.47 |  |  | $ | 309.6 |  |  | $ | 7.50 |  |
| Acquisition-related intangible amortization | 191.9 |  |  | 5.35 |  |  | 201.8 |  |  | 4.89 |  |
| Tax related items | 82.0 |  |  | 2.28 |  |  | 119.6 |  |  | 2.89 |  |
| Adjusted net income attributable to shareholders | $ | 578.0 |  |  | $ | 16.10 |  |  | $ | 631.0 |  |  | $ | 15.28 |  |
"""


def test_dollar_and_per_diluted_share_columns_are_read_by_position_with_the_tables_own_period():
    assert len(interleaved_tables(Q4)) == 2
    cands, unresolved = interleaved_candidates(Q4, S, "Q4 25")
    ni = {(c["period"], c["basis"]): c for c in cands if c["metric"] == "non-gaap net income"}
    assert set(ni) == {("Q4 25", "3M"), ("Q4 24", "3M"), ("FY 25", "FY"), ("FY 24", "FY")}      # the caption names each table's period
    q = ni[("Q4 25", "3M")]
    assert q["start"] == 84.3 and q["end"] == 143.7 and q["vintage"] == "current"
    assert abs(q["start"] + sum(v for _, v, _ in q["items"]) - q["end"]) < 0.05               # dollars only, no per-share cell
    assert ("Impairment charge", 0.0) in [(lab, v) for lab, v, _ in ni[("Q4 24", "3M")]["items"]]   # a dash keeps its place
    assert ni[("FY 25", "FY")]["start"] == 304.1 and ni[("FY 24", "FY")]["end"] == 631.0


def test_the_per_share_cell_of_the_total_is_the_reported_adjusted_eps():
    cands, _ = interleaved_candidates(Q4, S, "Q4 25")
    eps = {(c["period"], c["basis"]): c["value"] for c in cands if c["metric"] == "reported non-gaap eps"}
    assert eps == {("Q4 25", "3M"): 4.11, ("Q4 24", "3M"): 3.57, ("FY 25", "FY"): 16.10, ("FY 24", "FY"): 15.28}


def test_a_six_month_table_is_not_the_quarters():
    text = Q4.replace("Year Ended December 31,", "Six Months Ended June 30,").replace("Three Months Ended December 31,", "Three Months Ended June 30,")
    cands, _ = interleaved_candidates(text, dict(S, path="Press Releases/_md/2025 Q2 TEST release 2025-07-23.md"), "Q2 25")
    assert {(c["period"], c["basis"]) for c in cands if c["metric"] == "non-gaap net income"} == {("Q2 25", "3M"), ("Q2 24", "3M")}


def test_the_unit_line_above_the_table_scales_dollars_but_not_per_share():
    # WEX to 2022: '(in thousands, except per share data)' above the table, header cells 'per dilutedshare'
    text = ("(in thousands, except per share data)\n\n|  | Three months ended December 31, |\n| --- | --- |\n|  | 2017 |  | 2016 |\n"
            "|  |  |  | per dilutedshare |  |  |  | per dilutedshare |\n"
            "| Net earnings attributable to shareholders | $ | 79,804 |  |  | $ | 1.85 |  |  | $ | 5,288 |  |  | $ | 0.12 |  |\n"
            "| Tax related items | (15,333 | ) |  | (0.36 | ) |  | 49,881 |  |  | 1.16 |  |\n"
            "| Adjusted net income attributable to shareholders | $ | 64,471 |  |  | $ | 1.49 |  |  | $ | 55,169 |  |  | $ | 1.28 |  |\n")
    cands, _ = interleaved_candidates(text, dict(S, path="Press Releases/_md/2017 Q4 TEST release 2018-02-21.md"), "Q4 17")
    c = next(c for c in cands if c["metric"] == "non-gaap net income" and c["period"] == "Q4 17")
    assert c["start"] == 79.804 and c["end"] == 64.471 and c["items"][0][1] == -15.333
    assert next(c["value"] for c in cands if c["metric"] == "reported non-gaap eps" and c["period"] == "Q4 17") == 1.49


def test_the_gaap_diluted_count_under_a_weighted_average_heading_stands_in_for_the_adjusted_count():
    # the company prints no share count for adjusted EPS; the income statement in the same release prints
    # 'Weighted average common shares outstanding:' / 'Basic' / 'Diluted'
    text = ("| Net income attributable to shareholders per share: |  |  |  |\n| Basic | $ | 2.45 |  |  | $ | 1.62 |  |\n| Diluted | $ | 2.41 |  |  | $ | 1.60 |  |\n"
            "| Weighted average common shares outstanding: |  |  |  |\n| Basic | 34.4 |  |  | 39.4 |  |\n| Diluted | 35.0 |  |  | 40.0 |  |\n")
    sh = interleaved_shares(text, S, "Q4 25")
    assert [(c["period"], c["value"]) for c in sh][:2] == [("Q4 25", 35.0), ("Q4 24", 40.0)]


def test_a_walk_from_the_shareholders_net_income_that_the_model_does_not_carry_is_off_basis(tmp_path):
    # a comparative column restated after the period was filed starts from a net income the model does not have. With
    # no way to tie it to the model's net income (less the minority share), it must be marked as off the model's basis,
    # not left unchecked: unchecked columns are used when nothing better exists.
    wb = openpyxl.Workbook(); ws = wb.active; ws.title = "MOD"
    for i, h in enumerate(["Q1 24", "Q2 24", "Q3 24", "Q4 24", 2024, None, "Q1 25", "Q2 25", "Q3 25", "Q4 25", 2025]): ws.cell(1, 3 + i, h)
    ws["A2"] = "INCOME STATEMENT"; ws["B5"] = "Net Income"; ws.cell(5, 3, 60.0); ws.cell(5, 9, 100.0); ws["A8"] = "BALANCE SHEET"
    m = str(tmp_path / "TEST_model.xlsx"); wb.save(m)
    src = tmp_path / "src" / "Press Releases" / "_md"; src.mkdir(parents=True)
    (src / "2025 Q1 TEST release 2025-04-30.md").write_text(
        "| (In millions) | 2025 |  | 2024 |\n| --- | --- | --- | --- |\n"
        "| Net income (loss) attributable to TEST stockholders (GAAP) | $ | 100.0 |  |  | $ | 50.0 |  |\n"
        "| Restructuring and other charges (income) | 10.0 |  |  | 5.0 |  |\n"
        "| Adjusted after-tax earnings attributable to TEST stockholders (non-GAAP) | $ | 110.0 |  |  | $ | 55.0 |  |\n")
    w = str(tmp_path / "w")
    subprocess.run([sys.executable, os.path.join(SCRIPTS, "ng_extract.py"), "--src", str(tmp_path / "src"), "--model", m, "--work", w], check=True, capture_output=True)
    C = {c["period"]: c for c in json.load(open(os.path.join(w, "candidates.json")))["candidates"] if c["metric"] == "non-gaap net income"}
    assert C["Q1 25"]["start_matches_model"] is True          # 100.0 is the model's net income (no minority share)
    assert C["Q1 24"]["start_matches_model"] is False         # the model has 60.0 for Q1 24; this column starts from 50.0


OLD = """| Exhibit 1Reconciliation of Non-GAAP Measures(in thousands, except per share data)(unaudited) |
| --- |
| Reconciliation of GAAP Net (Loss) Income Attributable to Shareholders to Adjusted Net Income Attributable to Shareholders |
|  | Three Months Ended March 31, |
|  | 2021 |  | 2020 |
|  |  |  | per diluted share |  |  |  | per diluted share |
| Net loss attributable to shareholders | $ | (2,565 | ) |  | $ | (0.06 | ) |  | $ | (16,256 | ) |  | $ | (0.37 | ) |
| Unrealized (gain) loss on financial instruments | (7,033 | ) |  | (0.16 | ) |  | 32,047 |  |  | 0.74 |  |
| Acquisition–related intangible amortization | 42,454 |  |  | 0.96 |  |  | 42,538 |  |  | 0.98 |  |
| Tax related items | 48,418 |  |  | 1.09 |  |  | 21,355 |  |  | 0.48 |  |
| Dilutive impact of stock awards1 | — |  |  | (0.04 | ) |  | — |  |  | (0.02 | ) |
| Adjusted net income attributable to shareholders | $ | 81,274 |  |  | $ | 1.79 |  |  | $ | 79,684 |  |  | $ | 1.81 |  |

Some sentence between the two tables.

|  | Year ended December 31, |
| --- | --- |
|  | 2021 |  | 2020 |
|  |  |  | per diluted share |  |  |  | per diluted share |
| Net income (loss) attributable to shareholders | $ | 136 |  |  | $ | 0.00 |  |  | $ | (243,638 | ) |  | $ | (5.56 | ) |
| Tax related items | 409,864 |  |  | 9.14 |  |  | 510,638 |  |  | 11.63 |  |
| Adjusted net income attributable to shareholders | $ | 410,000 |  |  | $ | 9.14 |  |  | $ | 267,000 |  |  | $ | 6.07 |  |
"""


def test_a_loss_start_row_and_negatives_split_over_two_cells_are_read():
    # WEX 2021: the start row is 'Net loss attributable to shareholders' and a negative is printed '(2,565 | )'
    cands, unresolved = interleaved_candidates(OLD, dict(S, path="Press Releases/_md/2021 Q1 TEST release 2021-04-29.md"), "Q1 21")
    ni = {c["period"]: c for c in cands if c["metric"] == "non-gaap net income"}
    assert ni["Q1 21"]["start"] == -2.565 and ni["Q1 21"]["end"] == 81.274 and ni["Q1 20"]["start"] == -16.256
    assert abs(ni["Q1 21"]["start"] + sum(v for _, v, _ in ni["Q1 21"]["items"]) - 81.274) < 0.001
    assert ("Dilutive impact of stock awards1", 0.0) in [(lab, v) for lab, v, _ in ni["Q1 21"]["items"]] or \
        not any("Dilutive" in lab for lab, _, _ in ni["Q1 21"]["items"])       # a per-share-only line carries no dollars
    assert next(c["value"] for c in cands if c["metric"] == "reported non-gaap eps" and c["period"] == "Q1 21") == 1.79


def test_a_later_table_with_no_unit_line_of_its_own_keeps_the_units_stated_above():
    # the year table follows the quarter table with no '(in thousands)' of its own: it read 168,295.0 for FY 18
    cands, _ = interleaved_candidates(OLD, dict(S, path="Press Releases/_md/2021 Q4 TEST release 2022-02-10.md"), "Q4 21")
    fy = next(c for c in cands if c["metric"] == "non-gaap net income" and c["period"] == "FY 21")
    assert fy["start"] == 0.136 and fy["end"] == 410.0
    assert next(c["value"] for c in cands if c["metric"] == "reported non-gaap eps" and c["period"] == "FY 20") == 6.07


def test_an_interleaved_walk_from_the_shareholders_share_starts_at_the_models_net_income(tmp_path):
    # WEX Q2 19: the walk starts from 13,807, after the minority share and the accretion of the redeemable
    # non-controlling interest; the model's net income is 31.851 and its minority row -18.044
    wb = openpyxl.Workbook(); ws = wb.active; ws.title = "MOD"
    for i, h in enumerate(["Q1 19", "Q2 19", "Q3 19", "Q4 19", 2019]): ws.cell(1, 3 + i, h)
    ws["A2"] = "INCOME STATEMENT"; ws["B5"] = "Net Income"; ws["B6"] = "(-) Net Income to Noncontrolling Interests"
    ws.cell(5, 4, 31.851); ws.cell(6, 4, -18.044); ws["A8"] = "BALANCE SHEET"
    m = str(tmp_path / "TEST_model.xlsx"); wb.save(m)
    src = tmp_path / "src" / "Press Releases" / "_md"; src.mkdir(parents=True)
    (src / "2019 Q2 TEST release 2019-08-01.md").write_text(
        "Reconciliation of non-GAAP measures\n\n| (in thousands, except per share data) |\n|  | Three Months Ended June 30, |\n|  | 2019 |  | 2018 |\n"
        "|  |  |  | per dilutedshare |  |  |  | per dilutedshare |\n"
        "| Net income attributable to shareholders | $ | 13,807 |  |  | $ | 0.32 |  |  | $ | 38,424 |  |  | $ | 0.88 |  |\n"
        "| Tax related items | 85,829 |  |  | 1.96 |  |  | 51,534 |  |  | 1.19 |  |\n"
        "| Adjusted net income attributable to shareholders | $ | 99,636 |  |  | $ | 2.28 |  |  | $ | 89,958 |  |  | $ | 2.07 |  |\n")
    w = str(tmp_path / "w")
    subprocess.run([sys.executable, os.path.join(SCRIPTS, "ng_extract.py"), "--src", str(tmp_path / "src"), "--model", m, "--work", w], check=True, capture_output=True)
    C = [c for c in json.load(open(os.path.join(w, "candidates.json")))["candidates"] if c["metric"] == "non-gaap net income" and c["period"] == "Q2 19"]
    assert len(C) == 1 and C[0]["start_matches_model"] is True and C[0]["start"] == 31.851 and C[0]["end"] == 99.636
    assert C[0]["items"][0][0].startswith("Net income attributable to noncontrolling interests") and abs(C[0]["items"][0][1] - -18.044) < 1e-6
    assert abs(C[0]["start"] + sum(v for _, v, _ in C[0]["items"]) - 99.636) < 0.001


def test_the_adjusted_eps_check_allows_for_a_release_printed_to_one_decimal():
    # WEX Q2 25: adjusted net income 136.2 over 34.4 million shares is 3.96; the release prints 3.95, worked from
    # unrounded figures. With both printed to 0.1, EPS can move by (EPS x 0.05 + 0.05) / shares = 0.007.
    from ng_verify import eps_share_tol
    assert abs(136.2 / 34.4 - 3.95) <= 0.0055 + eps_share_tol(136.2 / 34.4, 34.4)
    assert eps_share_tol(2.28, 43.761) == 0                       # a count printed to the thousand: to the cent
    assert abs(eps_share_tol(5.0, 203.0) - 5.0 * 0.5 / 203.0) < 1e-9   # whole millions (the existing rule) is unchanged
    assert abs(150.0 / 34.4 - 3.95) > 0.0055 + eps_share_tol(150.0 / 34.4, 34.4)   # a real miss still fails


def test_a_year_summed_from_quarters_is_checked_at_the_quarters_own_rounding():
    # WEX Mobility total volume, FY 23: the year is printed to 0.1 (84,721.2) but the four quarters come from a schedule
    # in whole millions and add to 84,722. The check allowed four half-units of the YEAR's precision (0.2) and called
    # 0.8 a model problem; four quarters each rounded to a whole unit can be 2.0 apart from their true sum.
    from kpi_check import fy_sum_tol
    fy = {"raw": "84,721.2", "scale": 1}
    qs = [{"raw": "21,015", "scale": 1}, {"raw": "21,900", "scale": 1}, {"raw": "21,507", "scale": 1}, {"raw": "20,300", "scale": 1}]
    assert abs(84722 - 84721.2) <= fy_sum_tol(fy, qs)
    fine = [{"raw": "105,423", "scale": 0.001}] * 4                # quarters printed to the thousand, in millions
    assert fy_sum_tol({"raw": "429,716", "scale": 0.001}, fine) < 0.003      # a 0.003 gap there is a real difference
    assert abs(fy_sum_tol({"raw": "12.5", "scale": 1}, []) - 0.2) < 1e-6     # quarters unknown: the old rule (4 half-units of the year)
