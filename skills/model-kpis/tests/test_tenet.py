"""Reconciliation shapes first met at Tenet Healthcare (THC). Its tables start from net income and list, under 'Less:',
the amounts being taken OUT, each in its income-statement sign, with running subtotals between them. Read as a walk
that adds its lines, none of 98 documents gave a reconciliation."""
from ng_extract import less_walk, drop_subtotals

# THC Q4 2024 release, Table #2, the quarter's column: 'Net income' 572 ... 'Adjusted EBITDA' 1,048
ITEMS = [("Income tax expense", -83.0, 1), ("Loss from early extinguishment of debt", 0.0, 2),
         ("Other non-operating income, net", 37.0, 3), ("Interest expense", -203.0, 4), ("Operating income", 821.0, 5),
         ("Litigation and investigation costs", -17.0, 6),
         ("Net gains on sales, consolidation and deconsolidation of facilities", 10.0, 7),
         ("Impairment and restructuring charges, and acquisition-related costs", -27.0, 8),
         ("Depreciation and amortization", -193.0, 9)]


def test_a_less_table_is_start_minus_its_lines():
    # 572 less (tax -83, other +37, interest -203) = 821, less (litigation -17, gains +10, impairment -27, D&A -193) = 1,048.
    # The model's bridge adds its rows, so each line comes back with its sign reversed: D&A +193, the gain -10.
    items = less_walk(572.0, ITEMS)
    assert 572.0 + sum(x for _, x, _ in items) == 1048.0
    assert ("Depreciation and amortization", 193.0, 9) in items
    assert ("Net gains on sales, consolidation and deconsolidation of facilities", -10.0, 7) in items


def test_a_running_subtotal_in_a_less_table_is_not_an_adjustment():
    # 'Operating income' 821 is where the walk stands after the first four lines, not an amount taken out
    assert not any(lab == "Operating income" for lab, _, _ in less_walk(572.0, ITEMS))


def test_a_table_that_adds_as_printed_is_not_a_less_table():
    # the usual layout (GAAP + add-backs = adjusted) must not also tie when read as a 'Less:' table, or signs would be
    # reversed on a coincidence: 100 + 10 + 5 = 115 as printed; as a Less table it gives 85
    items = [("Amortization of intangibles", 10.0, 1), ("Restructuring", 5.0, 2)]
    assert 100.0 + sum(x for _, x, _ in drop_subtotals(100.0, items)) == 115.0
    assert 100.0 + sum(x for _, x, _ in less_walk(100.0, items)) == 85.0


def _blocks(rows):
    from ng_extract import blocks
    return {k: [lab for _, lab, _ in rs] for k, rs in blocks([(i, lab, v) for i, (lab, v) in enumerate(rows)])}


def test_adjusted_ebitda_can_be_reached_from_operating_income():
    # THC Table #2 walks net income to common -> net income -> operating income -> Adjusted EBITDA. Each GAAP line
    # restarts the walk, and the last leg (operating income to Adjusted EBITDA) was thrown away because only a walk from
    # net income could end at EBITDA.
    b = _blocks([("Net income", [572.0]), ("Income tax expense", [-83.0]), ("Interest expense", [-166.0]),
                 ("Operating income", [821.0]), ("Litigation and investigation costs", [-17.0]),
                 ("Depreciation and amortization", [-210.0]), ("Adjusted EBITDA", [1048.0])])
    assert b["adjusted ebitda"] == ["Operating income", "Litigation and investigation costs", "Depreciation and amortization", "Adjusted EBITDA"]


def test_a_walk_from_operating_income_counts_only_when_it_starts_at_the_models_operating_income():
    # the guard on the rule above: SCL and VVV print 'Operating income ... Adjusted EBITDA' per segment. Read as the
    # company's bridge, a segment's 10.0 against the model's 53.8 marked the quarter's real figures as restated.
    from ng_extract import company_walk
    assert company_walk("adjusted ebitda", "operating income", 821.0, 821.0)
    assert not company_walk("adjusted ebitda", "operating income", 10.0, 53.8)
    assert not company_walk("adjusted ebitda", "operating income", 10.0, None)      # no model figure to match: not a candidate
    assert company_walk("adjusted ebitda", "net income", 572.0, 100.0)              # walks from net income are judged as before
    assert company_walk("non-gaap operating income", "operating income", 107.0, 50.0)


OUTLOOK = """Table #5 – Reconciliations of Outlook Net Income to Outlook Adjusted EBITDA

(Unaudited)

|  |  | FY 2025 |
| --- | --- | --- |
| (Dollars in millions) |  | Low |  | High |
| Net income | $ | 1,950 |  | $ | 2,145 |
| Less: |  |  |  |
| Income tax expense | (420) |  | (465) |
| Depreciation and amortization | (805) |  | (835) |
| Adjusted EBITDA | $ | 3,175 |  | $ | 3,445 |
"""


def test_a_low_high_table_is_guidance():
    # THC's outlook reconciliation has no sentence introducing it and no 'outlook' in its header cells: its columns are
    # 'Low' and 'High'. A reported figure is never a range.
    from ng_extract import low_high_lines
    assert {8, 10, 12} <= low_high_lines(OUTLOOK)


def test_a_guidance_table_is_not_a_reconciliation_of_results():
    # the outlook table was read as the quarter's own Adjusted EBITDA bridge (3,975 next to the reported 1,048), and
    # its mismatch with the model marked the quarter's real figures as restated
    from ng_extract import blocks, low_high_lines
    from mdtable import table_rows
    assert not [k for k, _ in blocks(table_rows(OUTLOOK), outlook=low_high_lines(OUTLOOK)) if k == "adjusted ebitda"]
    assert [k for k, _ in blocks(table_rows(OUTLOOK)) if k == "adjusted ebitda"]      # without the guidance lines it is a block


def test_a_less_table_needs_two_lines_and_an_exact_tie():
    # the guard on the Less rule (SCL): 'Net income 21.27 / Earnings per Diluted Share 0.93 / Adjusted net income 20.43'
    # is not a walk at all, but 21.27 - 0.93 lands within 0.1 of 20.43 and a rounding line closed the rest
    from ng_extract import is_less_walk
    assert not is_less_walk(21.27, [("Earnings per Diluted Share", 0.93, 41)], 20.432)
    assert not is_less_walk(100.0, [("A", 10.0, 1), ("B", 5.0, 2)], 85.1)           # 0.1 off: not exact
    assert is_less_walk(572.0, ITEMS, 1048.0)
