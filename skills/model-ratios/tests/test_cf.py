"""Growth shading on MOD (R-143): the book shades growth cells green when growth accelerates and red when it
decelerates, because over the years the shading tracks the multiple. The rules are live conditional formats (they
follow the numbers as actuals and the forecast change), found by row label, and a rerun replaces only this skill's
own rules, never the user's."""
import re
import zipfile

import openpyxl
from openpyxl.formatting.rule import CellIsRule
from openpyxl.formula.translate import Translator
from openpyxl.styles import PatternFill

import cf
from analyze import run

# fixture columns: 2021 D-G quarters, H FY, I spacer | 2022 J-N, O | 2023 P-T, U | 2024 V-Y (Q3/Q4 24E), Z 2024E, AA |
# AB 2025E (annual-only: no quarters)


def shading(path):
    """{(row, col): {"up": comparison cell, "down": comparison cell}} for this skill's rules: each rule compares the
    cell with the one k columns left on its own row (COLUMN()-k)."""
    ws = openpyxl.load_workbook(path)["MOD"]
    out = {}
    for rng in ws.conditional_formatting:
        for rule in rng.rules:
            f = rule.formula[0]
            if cf.MARK not in f:
                continue
            m = re.search(r"COLUMN\(\)\)([<>])INDEX\(\$1:\$1048576,ROW\(\),COLUMN\(\)-(\d+)\)\)$", f)
            assert m, f
            for cr in rng.sqref.ranges:
                for row in range(cr.min_row, cr.max_row + 1):
                    for col in range(cr.min_col, cr.max_col + 1):
                        prev = f"{openpyxl.utils.get_column_letter(col - int(m.group(2)))}{row}"
                        out.setdefault((row, col), {})["up" if m.group(1) == ">" else "down"] = prev
    return out


def rows_labelled(path, labels):
    ws = openpyxl.load_workbook(path)["MOD"]
    return {r for r in range(1, ws.max_row + 1) if ws.cell(r, 2).value in labels}


def test_quarters_compare_with_the_previous_quarter_and_years_with_the_previous_year(mod_path, tmp_path):
    # "accelerating" = this period's growth above the period before's: Q2 21 vs Q1 21, Q1 22 vs Q4 21 (skipping the FY
    # and spacer columns), FY 2022 vs FY 2021
    run(mod_path, str(tmp_path / "work"))
    s = shading(mod_path)
    assert s[(5, 5)] == {"up": "D5", "down": "D5"}            # Q2 21 % yoy vs Q1 21
    assert s[(5, 10)] == {"up": "G5", "down": "G5"}           # Q1 22 vs Q4 21
    assert s[(5, 14)] == {"up": "H5", "down": "H5"}           # FY 2022 vs FY 2021
    assert s[(5, 25)] == {"up": "X5", "down": "X5"}           # Q4 24E vs Q3 24E: the forecast is shaded too
    assert s[(5, 26)] == {"up": "T5", "down": "T5"}           # 2024E vs 2023
    assert (5, 4) not in s and (5, 8) not in s                # Q1 21 / FY 2021: nothing earlier to compare with
    assert (5, 9) not in s                                    # spacer column


def test_every_growth_row_is_shaded_and_no_other_row(mod_path, tmp_path):
    run(mod_path, str(tmp_path / "work"))
    s = shading(mod_path)
    assert {r for r, _ in s} == rows_labelled(mod_path, {"% yoy", "% 2 year"})
    assert len({r for r, _ in s}) > 10


def test_annual_only_years_stay_unshaded_so_add_quarters_can_extend_the_rules(mod_path, tmp_path):
    # model-forecast's add_quarters rebuilds annual-only years (2025E, column AB) into quarter blocks and stops on a
    # format over them it doesn't recognise; it extends ranges that end in the last year with quarters
    run(mod_path, str(tmp_path / "work"))
    assert max(c for _, c in shading(mod_path)) == 26


def test_fills_only_soft_green_and_red_never_the_font(mod_path, tmp_path):
    # MOD's font colours carry meaning (blue typed, black formula, green link): the shading must not touch them
    run(mod_path, str(tmp_path / "work"))
    ws = openpyxl.load_workbook(mod_path)["MOD"]
    fills = set()
    for rng in ws.conditional_formatting:
        for rule in rng.rules:
            if cf.MARK in rule.formula[0]:
                assert rule.dxf.font is None
                fills.add((re.search(r"\)([<>])INDEX", rule.formula[0]).group(1) == ">", rule.dxf.fill.bgColor.rgb))
    assert fills == {(True, cf.GREEN), (False, cf.RED)}


def test_a_rerun_replaces_only_its_own_rules_and_keeps_the_users(mod_path, tmp_path):
    wb = openpyxl.load_workbook(mod_path)
    wb["MOD"].conditional_formatting.add("D4:H4", CellIsRule(operator="greaterThan", formula=["100"],
                                                             fill=PatternFill("solid", bgColor="FFFFFF00")))
    wb.save(mod_path)                                          # a synthetic fixture, never a user's model
    run(mod_path, str(tmp_path / "work"))
    first = shading(mod_path)
    xml1 = zipfile.ZipFile(mod_path).read("xl/styles.xml").decode()
    assert run(mod_path, str(tmp_path / "work"), replace=True)["code"] == 0
    assert shading(mod_path) == first                          # rebuilt, not doubled
    xml2 = zipfile.ZipFile(mod_path).read("xl/styles.xml").decode()
    assert xml2.count("<dxf>") == xml1.count("<dxf>")         # the dxfs are reused, styles.xml doesn't grow
    ws = openpyxl.load_workbook(mod_path)["MOD"]
    user = [(str(r.sqref), rule.formula) for r in ws.conditional_formatting for rule in r.rules if cf.MARK not in rule.formula[0]]
    assert user == [("D4:H4", ["100"])]


def test_the_rules_are_rebuilt_on_the_rows_carrying_the_label(mod_path, tmp_path):
    # rows move (a rerun with another FCF line, a /model-kpis section): the rules are found by label, not row number
    run(mod_path, str(tmp_path / "work"))
    wb = openpyxl.load_workbook(mod_path)
    ws = wb["MOD"]
    ws.insert_rows(3, 2)                                       # a fixture edit: everything moves down 2 rows
    wb.save(mod_path)
    run(mod_path, str(tmp_path / "work"), replace=True)
    assert {r for r, _ in shading(mod_path)} == rows_labelled(mod_path, {"% yoy", "% 2 year"})


def test_the_formulas_name_no_row_so_a_later_row_move_cannot_misalign_them(mod_path, tmp_path):
    # safe_save (every skill's copy) shifts a conditional format's range on a row move but not its formula text:
    # /model-kpis inserts its section above the balance sheet after this skill, so "E60>D60" would end up testing
    # the rows its range left behind
    run(mod_path, str(tmp_path / "work"))
    ws = openpyxl.load_workbook(mod_path)["MOD"]
    fs = {rule.formula[0] for rng in ws.conditional_formatting for rule in rng.rules}
    assert fs and all(not re.search(r"[A-Z]\$?\d", f.replace("$1:$1048576", "")) for f in fs), fs


def test_only_mod_and_styles_change_when_the_shading_is_written(mod_path, tmp_path):
    # the user's file: every other part byte for byte the same
    wb = openpyxl.load_workbook(mod_path)
    wb.create_sheet("Other")["A1"] = "=MOD!D4"
    wb["MOD"]["B3"] = "% yoy"                                  # one growth row (a fixture edit)
    wb.save(mod_path)
    before = {n: zipfile.ZipFile(mod_path).read(n) for n in zipfile.ZipFile(mod_path).namelist()}
    cf.fix(mod_path, cf.plan(openpyxl.load_workbook(mod_path)["MOD"]))
    after = {n: zipfile.ZipFile(mod_path).read(n) for n in zipfile.ZipFile(mod_path).namelist()}
    assert set(after) == set(before)
    assert sorted(n for n in before if before[n] != after[n]) == ["xl/styles.xml", "xl/worksheets/sheet1.xml"]
