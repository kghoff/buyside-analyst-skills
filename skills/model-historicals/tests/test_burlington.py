"""Statement shapes first met at Burlington Stores (BURL). Each test is the real filing pattern."""
from extract import map_is, map_bs, tot, IS_SUM, NONOP_ROLES
from mdtables import find_tables

IS_ROWS = [("REVENUES:", []), ("Net sales", [11549.607]), ("Other revenue", [17.303]), ("Total revenue", [11566.910]),
           ("COSTS AND EXPENSES:", []), ("Cost of sales", [6486.922]),
           ("Selling, general and administrative expenses", [3817.180]), ("Costs related to debt amendments", [0.112]),
           ("Depreciation and amortization", [417.871]), ("Impairment charges - long-lived assets", [9.857]),
           ("Other income - net", [-31.287]), ("Loss on extinguishment of debt", [1.412]), ("Interest income", [-20.904]),
           ("Interest expense", [71.041]), ("Total costs and expenses", [10752.204]),
           ("Income before income tax expense", [814.706]), ("Income tax expense", [205.965]), ("Net income", [608.741]),
           ("Net income per common share:", []), ("Common stock - basic", [9.69]), ("Common stock - diluted", [9.51]),
           ("Weighted average number of common shares:", []), ("Common stock - basic", [62.984]),
           ("Common stock - diluted", [64.126])]


def test_interest_and_debt_extinguishment_inside_total_costs_are_not_operating_costs():
    # BURL prints no operating income line: interest expense, interest income, the loss on extinguishment of debt and
    # other income all sit inside 'Total costs and expenses'. They were read as operating costs, so the model's
    # operating income equalled pre-tax income, its interest expense row was empty (interest coverage, NOPAT and EBITDA
    # all wrong) and four lines sat in Other Operating Expense.
    I, Ic = map_is(IS_ROWS, [])
    assert tot(I, "INTEXP") == -71.041 and tot(I, "INTINC") == 20.904 and tot(I, "DEBTEXT") == -1.412
    assert tot(I, "OTHINC") == 31.287
    nonop = 31.287 - 1.412 + 20.904 - 71.041
    assert abs(Ic["OI"] - (814.706 - nonop)) < 1e-6 and abs(tot(I, *IS_SUM) - Ic["OI"]) < 1e-6
    assert abs(Ic["OI"] + tot(I, *NONOP_ROLES) - Ic["PRETAX"]) < 1e-6
    assert [r[0] for r in I["OTHOPEX"]] == ["Costs related to debt amendments"]      # a cost the company does not call interest stays operating
    assert tot(I, "COGS") == -6486.922 and tot(I, "ISDA") == -417.871


def test_share_and_eps_rows_named_by_class_under_their_heading_are_read():
    # BURL: under 'Net income per common share:' and 'Weighted average number of common shares:' the rows are
    # 'Common stock - basic' / 'Common stock - diluted'. Rows had to START with basic / diluted, so no filing had a
    # share count or EPS and every one failed.
    I, Ic = map_is(IS_ROWS, [])
    assert (Ic["EPSB"], Ic["EPSD"], Ic["SB"], Ic["SD"]) == (9.69, 9.51, 62.984, 64.126)


def test_statements_of_loss_income_is_an_income_statement_heading():
    # BURL fiscal 2020 (a loss year): 'CONDENSED CONSOLIDATED STATEMENTS OF (LOSS) INCOME'. The heading was not
    # known, so the 10-K and two 10-Qs had no income statement.
    body = ["| REVENUES: |  |  |", "| Net sales |  | $ | 797,996 |  |", "| Other revenue |  | 3,518 |  |", "| Total revenue |  | 801,514 |  |",
            "| COSTS AND EXPENSES: |  |  |", "| Cost of sales |  | 783,817 |  |", "| Selling, general and administrative expenses |  | 432,341 |  |",
            "| Costs related to debt issuances and amendments |  | 4,352 |  |", "| Depreciation and amortization |  | 54,360 |  |",
            "| Impairment charges - long-lived assets |  | 1,924 |  |", "| Other income - net |  | (1,996 | ) |",
            "| Interest expense |  | 14,693 |  |", "| Total costs and expenses |  | 1,289,491 |  |",
            "| Loss before income tax benefit |  | (487,977 | ) |", "| Income tax benefit |  | (154,249 | ) |", "| Net loss |  | $ | (333,728 | ) |"]
    for head in ("CONDENSED CONSOLIDATED STATEMENTS OF (LOSS) INCOME", "CONSOLIDATED STATEMENTS OF INCOME (LOSS)",
                 "CONSOLIDATED STATEMENTS OF (LOSS) EARNINGS"):
        t = find_tables("\n".join([head, "", "(All amounts in thousands, except per share data)", ""] + body), min_rows=12)
        assert ("Total revenue", [801.514]) in t["IS"], head


def test_tradenames_are_intangible_assets():
    # BURL: 'Tradenames' (238 million, an indefinite-lived intangible) went to Other Assets, outside goodwill and
    # intangibles and so outside invested capital
    rows = [("ASSETS", []), ("Current assets:", []), ("Cash and cash equivalents", [994.698]), ("Merchandise inventories", [1250.775]),
            ("Total current assets", [2245.473]), ("Property and equipment—net", [2364.221]), ("Operating lease assets", [3386.774]),
            ("Tradenames", [238.000]), ("Goodwill", [47.064]), ("Other assets", [88.468]), ("Total assets", [8370.000]),
            ("LIABILITIES AND STOCKHOLDERS' EQUITY", []), ("Current liabilities:", []), ("Accounts payable", [1038.014]),
            ("Total current liabilities", [1038.014]), ("Long term debt", [1537.000]), ("Total liabilities", [2575.014]),
            ("Total stockholders' equity", [5794.986]), ("Total liabilities and stockholders' equity", [8370.000])]
    B, Bc = map_bs(rows, [])
    assert tot(B, "GWI") == 238.0 + 47.064 and tot(B, "OTHA") == 88.468


def test_a_q4_release_that_prints_only_the_diluted_count_gives_that_count():
    # BURL releases print 'Weighted average common shares - diluted' and no basic count. A release needed both, so
    # nine Q4 diluted counts that are printed were thrown away. The printed diluted count is used; only the basic one
    # is derived (4 x FY - Q1 - Q2 - Q3), and only it is marked as derived.
    from extract import q4_counts
    from build import derived_note
    q = lambda sb, sd, ni: {"IS_chk": {"SB": sb, "SD": sd, "NI": ni}}
    periods = {"FY 24": q(63.634, 64.595, 503.639), "Q1 24": q(64.0, 64.9, 78.5), "Q2 24": q(63.8, 64.6, 73.8), "Q3 24": q(63.6, 64.4, 90.6)}
    q4 = {2024: {"SB": None, "SD": [64814.0, 64425.0], "NI": [260767.0, 227458.0], "file": "2024 Q4 BURL release.md"}}
    out = q4_counts(q4, periods)["Q4 24"]
    assert out["SD"] == 64.814 and out["NI"] == 260.767
    assert abs(out["SB"] - (4 * 63.634 - 64.0 - 63.8 - 63.6)) < 0.06 and out["derived"] == ["SB"]
    assert derived_note(periods, {"Q4 24": out}, "Q4 24", "SB").startswith("derived, not printed:")
    assert derived_note(periods, {"Q4 24": out}, "Q4 24", "SD") is None
    # a release with both counts is unchanged: nothing derived
    both = q4_counts({2024: {"SB": [63500.0], "SD": [64814.0], "NI": [260767.0], "file": "r.md"}}, periods)["Q4 24"]
    assert both["SB"] == 63.5 and both["SD"] == 64.814 and not both.get("derived")
