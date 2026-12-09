"""Statement shapes first met at Nvidia (NVDA, fiscal year ends late January). Each test is the real filing pattern;
before these rules 41 of NVDA's 42 filings failed to tie on pre-tax income."""
from extract import map_is, tot, IS_SUM, NONOP_ROLES


def is_rows(pretax_label, tax_label="Income tax expense (benefit)"):
    # NVDA 2024 10-K, Consolidated Statements of Income (first column, $ millions)
    return [["Revenue", [60922.0]], ["Cost of revenue", [16621.0]], ["Gross profit", [44301.0]],
            ["Operating expenses", []],
            ["Research and development", [8675.0]], ["Sales, general and administrative", [2654.0]],
            ["Acquisition termination cost", [0.0]],
            ["Total operating expenses", [11329.0]], ["Operating income", [32972.0]],
            ["Interest income", [866.0]], ["Interest expense", [-257.0]], ["Other, net", [237.0]],
            ["Other income (expense), net", [846.0]],
            [pretax_label, [33818.0]], [tax_label, [4058.0]], ["Net income", [29760.0]],
            ["Net income per share:", []], ["Basic", [12.05]], ["Diluted", [11.93]],
            ["Weighted average shares used in per share computation:", []], ["Basic", [2469.0]], ["Diluted", [2494.0]]]


def test_income_before_income_tax_is_the_pretax_line():
    # NVDA calls its pre-tax line 'Income before income tax' (2018-2027), 'Income before income tax expense' (2017-2018)
    # and 'Income before income tax expense (benefit)' (Q3 2017): 'tax', never 'taxes'. None was recognised, so the tax
    # line was read as one more non-operating item, net income stood in for pre-tax income and every filing failed its
    # pre-tax tie; the model would have shown no tax at all.
    for label in ("Income before income tax", "Income before income tax expense", "Income before income tax expense (benefit)"):
        out, chk = map_is(is_rows(label), [])
        assert chk["PRETAX"] == chk["PRETAX_USED"] == 33818, label
        assert chk["TAX_RAW"] == 4058 and tot(out, "TAX") == -4058, label
        assert tot(out, *IS_SUM) == chk["OI"] == 32972, label
        assert chk["OI"] + tot(out, *NONOP_ROLES) == 33818, label          # operating income + non-operating = pre-tax
        assert not [lab for items in out.values() for lab, _, _ in items if "tax expense" in lab.lower() and "Income tax (expense)" not in lab], label


def test_the_non_operating_subtotal_is_not_counted_with_its_parts():
    # NVDA 2019-2025: 'Other income (expense), net' (846) is the subtotal of Interest income (866), Interest expense
    # (257) and 'Other, net' (237) printed above it. Counted as a fourth item it would double non-operating income.
    out, chk = map_is(is_rows("Income before income tax"), [])
    assert tot(out, "INTINC") == 866 and tot(out, "INTEXP") == -257 and tot(out, "OTHINC") == 237
    assert tot(out, *NONOP_ROLES) == 846
    # NVDA 2021 10-K (whole millions, so the tie-out allows 3 units of rounding): with the subtotal (123) counted, flipping
    # signs gave -57 - 184 - 4 + 123 = -122 against the reported -123, close enough to pass as rounding. The filing
    # "tied" with interest income negative and a made-up 123 of other income.
    rows = [["Revenue", [16675.0]], ["Cost of revenue", [6279.0]], ["Gross profit", [10396.0]],
            ["Research and development", [3924.0]], ["Sales, general and administrative", [1940.0]],
            ["Total operating expenses", [5864.0]], ["Income from operations", [4532.0]],
            ["Interest income", [57.0]], ["Interest expense", [-184.0]], ["Other, net", [4.0]],
            ["Other income (expense), net", [-123.0]],
            ["Income before income tax", [4409.0]], ["Income tax expense", [77.0]], ["Net income", [4332.0]]]
    out, chk = map_is(rows, [], 3.15, 0.15)
    assert tot(out, "INTINC") == 57 and tot(out, "INTEXP") == -184 and tot(out, "OTHINC") == 4


def test_sales_general_and_administrative_is_sga():
    # NVDA names the line 'Sales, general and administrative' (not 'Selling, ...'). It matched only the 'general and
    # administrative' rule, so the whole of SG&A sat in the G&A row with Sales & Marketing and SG&A empty, tagged
    # 'primary' and so never listed for review.
    out, chk = map_is(is_rows("Income before income tax"), [])
    assert tot(out, "SGA") == -2654 and not out.get("GA")
