"""Statement shapes first met at Carvana (CVNA). Each test is the real filing pattern."""
from extract import map_is, tot, IS_SUM, NONOP_ROLES

ROWS_2019 = [("Sales and operating revenues:", []), ("Used vehicle sales, net", [3420.601]), ("Wholesale vehicle sales", [267.586]),
             ("Other sales and revenues, including 59,677, 25,572, and 8,947, respectively, from related parties", [251.709]),
             ("Net sales and operating revenues", [3939.896]),
             ("Cost of sales, including 4,357, 4,772, and 3,004 , respectively, to related parties", [3433.482]),
             ("Gross profit", [506.414]),
             ("Selling, general and administrative expenses, including 13,869, 8,217, and 6,030, respectively, to related parties", [786.717]),
             ("Interest expense, including 1,331, 370, and 1,382, respectively, to related parties", [80.606]),
             ("Other expense, net", [3.73]), ("Net loss before income taxes", [-364.639]), ("Income tax provision", [0.0]),
             ("Net loss", [-364.639]), ("Net loss attributable to non-controlling interests", [-249.98]),
             ("Net loss attributable to Carvana Co.", [-114.659]),
             ("Net loss attributable to Class A common stockholders", [-114.659]),
             ("Net loss per share of Class A common stock, basic and diluted (1)", [-2.45]),
             ("Weighted-average shares of Class A common stock, basic and diluted (1)(2)", [46.847])]


def test_net_sales_and_operating_revenues_is_the_revenue_total():
    # CVNA (and any dealer that follows the same wording): 'Net sales and operating revenues' under the heading 'Sales
    # and operating revenues:' is the total of the three lines above it. It was read as a fourth revenue line, so
    # revenue doubled and gross profit did not tie in any of 39 filings.
    I, Ic = map_is(ROWS_2019, [])
    assert tot(I, "REV") == 3939.896 and tot(I, "COGS") == -3433.482
    assert abs(tot(I, "REV", "COGS") - Ic["GP"]) < 1e-6


def test_no_operating_income_line_and_no_cost_total_operating_income_is_gross_profit_less_the_operating_lines():
    # CVNA to 2023: gross profit, then SG&A, interest expense, other expense, then the pre-tax line. No operating income
    # line and no 'total operating expenses'. The filing failed with 'no operating income line found'. Operating
    # income is gross profit less the operating lines; interest and 'other expense, net' are non-operating, and the
    # two groups must add to the company's own pre-tax line.
    I, Ic = map_is(ROWS_2019, [])
    assert tot(I, "SGA") == -786.717 and tot(I, "INTEXP") == -80.606 and tot(I, "OTHINC") == -3.73
    assert abs(Ic["OI"] - (506.414 - 786.717)) < 1e-6 and Ic.get("OI_DERIVED")
    assert abs(tot(I, *IS_SUM) - Ic["OI"]) < 1e-6
    assert abs(Ic["OI"] + tot(I, *NONOP_ROLES) - Ic["PRETAX"]) < 1e-6
    assert Ic["NI"] == -364.639 and tot(I, "NCI_IS") == 249.98        # the loss given to non-controlling interests is added back


def test_with_an_operating_income_line_nothing_is_derived():
    # CVNA from 2024 prints 'Operating income (loss)': the printed line is used
    rows = [("Sales and operating revenues:", []), ("Retail vehicle sales, net", [14537.0]), ("Wholesale sales and revenues", [4052.0]),
            ("Other sales and revenues", [1733.0]), ("Net sales and operating revenues", [20322.0]), ("Cost of sales", [16130.0]),
            ("Gross profit", [4192.0]), ("Selling, general and administrative expenses", [2308.0]), ("Other operating expense, net", [3.0]),
            ("Operating income (loss)", [1881.0]), ("Interest expense, net", [505.0]), ("Loss (gain) on debt extinguishment", [16.0]),
            ("Other expense (income), net", [2250.0]), ("Net (loss) income before income taxes", [-890.0]),
            ("Income tax (benefit) provision", [-2785.0]), ("Net income", [1895.0])]
    I, Ic = map_is(rows, [])
    assert Ic["OI"] == 1881.0 and not Ic.get("OI_DERIVED") and tot(I, "REV") == 20322.0 and abs(tot(I, *IS_SUM) - 1881.0) < 1e-6


def test_vehicle_inventory_is_inventory_and_dealer_facilities_and_unsecured_notes_are_debt():
    # CVNA's balance sheet: 'Vehicle inventory' (2.4 billion, the largest current asset) went to Other Current Assets,
    # so the model had no inventory row; 'Floor plan facility' / 'Short-term revolving facilities' went to Other
    # Current Liabilities and 'Senior unsecured notes' to Other Long-Term Liabilities, so debt was understated.
    from extract import map_bs
    rows = [("ASSETS", []), ("Current assets:", []), ("Cash and cash equivalents", [78.861]), ("Vehicle inventory", [412.243]),
            ("Other current assets", [23.582]), ("Total current assets", [514.686]), ("Property and equipment, net", [296.840]),
            ("Other assets", [8.474]), ("Total assets", [820.000]),
            ("LIABILITIES & STOCKHOLDERS' EQUITY", []), ("Current liabilities:", []),
            ("Accounts payable and accrued liabilities", [117.524]), ("Floor plan facility", [196.963]),
            ("Short-term revolving facilities", [58.000]), ("Current portion of long-term debt", [9.133]),
            ("Total current liabilities", [381.620]), ("Long-term debt, excluding current portion", [74.228]),
            ("Senior unsecured notes", [342.869]), ("Other liabilities", [1.283]), ("Total liabilities", [800.000]),
            ("Total stockholders' equity", [20.000]), ("Total liabilities & stockholders' equity", [820.000])]
    B, Bc = map_bs(rows, [])
    assert tot(B, "INV") == 412.243 and tot(B, "OCA") == 23.582
    assert tot(B, "CURDEBT") == 196.963 + 58.0 + 9.133 and not B.get("OCL")
    assert tot(B, "LTDEBT") == 74.228 + 342.869 and tot(B, "OTHLTL") == 1.283


def test_dealer_cash_flow_lines_go_to_inventory_debt_and_stock():
    # CVNA's cash flow: 'Vehicle inventory' under the changes in assets and liabilities is the inventory line; proceeds
    # from and payments on the floor plan / short-term revolving facilities are debt; IPO proceeds and proceeds from
    # equity-based compensation plans are stock issued. All of these were in an 'Other' row.
    from extract import map_cf
    rows = [("Cash Flows from Operating Activities:", []), ("Net loss", [-100.0]),
            ("Adjustments to reconcile net loss to net cash used in operating activities:", []),
            ("Depreciation and amortization expense", [20.0]), ("Other changes in assets and liabilities:", []),
            ("Vehicle inventory", [-734.0]), ("Accounts receivable", [49.0]), ("Net cash used in operating activities", [-765.0]),
            ("Cash Flows from Investing Activities:", []), ("Purchases of property and equipment", [-147.0]),
            ("Net cash used in investing activities", [-147.0]),
            ("Cash Flows from Financing Activities:", []), ("Proceeds from short-term revolving facilities", [4018.0]),
            ("Payments on short-term revolving facilities", [-4026.0]), ("Proceeds from floor plan facility", [900.0]),
            ("Payments on floor plan facility", [-850.0]), ("Net proceeds from initial public offering", [206.0]),
            ("Proceeds from equity-based compensation plans", [48.0]),
            ("Tax withholdings related to restricted stock units", [-30.0]),
            ("Net cash provided by financing activities", [266.0]),
            ("Net decrease in cash, cash equivalents, and restricted cash", [-646.0])]
    C, Cc = map_cf(rows, [])
    assert tot(C, "W_INV") == -734.0
    assert tot(C, "DEBT") == 4018.0 - 4026.0 + 900.0 - 850.0
    assert tot(C, "STOCK") == 206.0 + 48.0 - 30.0 and not C.get("OTHFIN")


def test_a_related_party_aside_inside_a_label_is_not_part_of_the_line_name():
    # CVNA labels carry the related-party amounts: 'Other sales and revenues, including 347, 200, and 145,
    # respectively, from related parties'. The amounts change every filing, so one line became 60 different labels in
    # the mapping report, and a rule looking at how a label ends ('..., net') could not see it.
    from mdtables import _rows
    lines = ["| Other sales and revenues, including $347, $200, and $145, respectively, from related parties |  | 1,733 |  |",
             "| Cost of sales, including $14, $9, and $5, respectively, to related parties |  | 16,130 |  |",
             "| Interest expense, including $333 to related parties |  | 80 |  |",
             "| Other current assets, including $5 and $4, respectively, due from related parties |  | 168 |  |",
             "| Operating lease right-of-use assets, including $6 and $13, respectively, from leases with related parties |  | 443 |  |",
             "| Revenue from related parties |  | 12 |  |"]
    labels = [lab for lab, _ in _rows(lines, 0, 1.0, 1.0, 0)[0]]
    assert labels == ["Other sales and revenues", "Cost of sales", "Interest expense", "Other current assets",
                      "Operating lease right-of-use assets", "Revenue from related parties"]   # a line that IS the related-party amount keeps its name


def test_an_empty_shell_balance_sheet_is_not_the_companys_balance_sheet():
    # CVNA's first 10-Q (before its IPO closed) prints the new holding company's balance sheet first: 'Total assets —',
    # 'Total stockholder's equity —', nothing else. It was taken as the start of the balance sheet and the operating
    # company's real one, further down under its own heading and its own '(In thousands)', was appended to it in the
    # wrong unit, with every asset landing in liabilities.
    from mdtables import find_tables
    shell = ["CARVANA CO.", "", "CONSOLIDATED BALANCE SHEETS", "", "(Unaudited)", "",
             "|  | March 31, 2017 |  | December 31, 2016 |", "| --- | --- | --- | --- |", "| ASSETS |  |  |  |",
             "| Total assets | $ | — |  |  | $ | — |  |", "| Commitments and contingencies |  |  |  |", "| STOCKHOLDER'S EQUITY |  |  |  |",
             "| Common stock $0.001 par value per share, 1,000 shares authorized, none issued or outstanding | $ | — |  |  | $ | — |  |",
             "| Total stockholder's equity | $ | — |  |  | $ | — |  |", "", "", "", "", "", "NOTES TO CONSOLIDATED BALANCE SHEETS", "",
             "| • | a note in a one-row table |", "| --- | --- |", "", "", "", "", ""]
    real = ["CONDENSED CONSOLIDATED BALANCE SHEETS", "", "(Unaudited)", "", "(In thousands, except units)", "",
            "|  | March 31, 2017 |  | December 31, 2016 |", "| --- | --- | --- | --- |", "| ASSETS |  |  |  |", "| Current assets: |  |  |  |",
            "| Cash and cash equivalents | $ | 8,307 |  |  | $ | 39,184 |  |", "| Restricted cash | 11,488 |  | 10,266 |",
            "| Accounts receivable, net | 8,023 |  | 5,692 |", "| Vehicle inventory | 199,882 |  | 185,506 |",
            "| Other current assets | 37,473 |  | 34,593 |", "| Total current assets | 265,173 |  | 275,241 |",
            "| Property and equipment, net | 80,974 |  | 60,592 |", "| Other assets | 2,856 |  | — |", "| Total assets | $ | 349,003 |  |  | $ | 335,833 |  |",
            "| LIABILITIES & MEMBERS' DEFICIT |  |  |  |", "| Current liabilities: |  |  |  |",
            "| Accounts payable and accrued liabilities | 33,460 |  | 30,048 |", "| Floor plan facility | 189,736 |  | 165,313 |",
            "| Total current liabilities | 223,196 |  | 195,361 |", "| Notes payable | 26,823 |  | 5,461 |", "| Total liabilities | 250,019 |  | 200,822 |",
            "| Total members' equity | 98,984 |  | 135,011 |", "| Total liabilities & members' equity | $ | 349,003 |  |  | $ | 335,833 |  |"]
    t = find_tables("\n".join(shell + real))
    labels = [lab for lab, _ in t["BS"]]
    assert ("Cash and cash equivalents", [8.307, 39.184]) in t["BS"] and t["_units"]["BS"] == "thousands"
    assert "Total stockholder's equity" not in labels and "•" not in labels
    assert labels.count("Total assets") == 1


def test_a_statement_with_no_tax_and_no_pre_tax_line_derives_operating_income_against_net_income():
    # CVNA's pre-IPO LLC statement: gross profit, SG&A, interest expense, 'Other expense (income), net', then 'Net
    # loss'. An LLC pays no income tax, so there is no pre-tax line and no tax line: the net loss is the pre-tax loss.
    rows = [("Sales and operating revenues:", []), ("Used vehicle sales, net", [148.382]), ("Wholesale vehicle sales", [5.726]),
            ("Other sales and revenues", [4.965]), ("Net sales and operating revenues", [159.073]), ("Cost of sales", [149.327]),
            ("Gross profit", [9.746]), ("Selling, general and administrative expenses", [45.908]), ("Interest expense", [2.059]),
            ("Other expense (income), net", [0.218]), ("Net loss", [-38.439]),
            ("Net loss attributable to Class A Unit holders, basic and diluted", [-45.700]),
            ("Net loss per Class A Unit, basic and diluted", [-0.44]),
            ("Weighted-average Class A Units outstanding, basic and diluted", [103.286])]
    I, Ic = map_is(rows, [])
    assert Ic["NI"] == -38.439 and abs(Ic["OI"] - (9.746 - 45.908)) < 1e-6 and Ic.get("OI_DERIVED")
    assert tot(I, "INTEXP") == -2.059 and tot(I, "OTHINC") == -0.218 and not I.get("OTHOPEX") and tot(I, "TAX") == 0
    assert abs(Ic["OI"] + tot(I, *NONOP_ROLES) - Ic["NI"]) < 1e-6
    assert (Ic["SB"], Ic["SD"]) == (103.286, 103.286) and Ic["EPSB"] == -0.44


def test_both_preferred_lines_come_off_net_income_to_common():
    # CVNA 2017-18: 'Less: dividends on Class A convertible preferred stock' AND 'Less: accretion of beneficial
    # conversion feature on Class A convertible preferred stock'. Only the last one was kept, so net loss to common was
    # short by the dividends and basic EPS missed in every 2018 filing.
    rows = [("Net sales and operating revenues", [858.870]), ("Cost of sales", [790.779]), ("Gross profit", [68.091]),
            ("Selling, general and administrative expenses", [223.400]), ("Interest expense", [7.659]), ("Other expense, net", [1.348]),
            ("Net loss before income taxes", [-164.316]), ("Income tax provision", [0.0]), ("Net loss", [-164.316]),
            ("Less: net loss attributable to non-controlling interests", [-101.475]), ("Net loss attributable to Carvana Co.", [-62.841]),
            ("Less: dividends on Class A convertible preferred stock", [0.413]),
            ("Less: accretion of beneficial conversion feature on Class A convertible preferred stock", [1.237]),
            ("Net loss attributable to Class A common stockholders", [-64.491]),
            ("Net loss per share of Class A common stock, basic and diluted", [-1.31]),
            ("Weighted-average shares of Class A common stock, basic and diluted", [15.241])]
    I, Ic = map_is(rows, [])
    assert tot(I, "NCI_IS") == 101.475 and abs(tot(I, "PREFDIV") - -(0.413 + 1.237)) < 1e-9
    assert abs(Ic["NI"] + tot(I, "NCI_IS", "PREFDIV") - -64.491) < 1e-6
    # the same two lines printed as negatives with no 'Less:' (the 2018 10-K's wording)
    rows2 = [(lab.replace("Less: ", "").capitalize() if lab.startswith("Less: d") or lab.startswith("Less: a") else lab,
              [-v[0]] if lab.startswith("Less: d") or lab.startswith("Less: a") else v) for lab, v in rows]
    I2, Ic2 = map_is(rows2, [])
    assert abs(tot(I2, "PREFDIV") - -(0.413 + 1.237)) < 1e-9


def test_a_q4_release_pre_tax_line_is_not_its_net_income():
    # CVNA Q4 25 release: 'Net (loss) income before income taxes (1,832)' sits above 'Net income 951'. The pre-tax line
    # was taken as the quarter's net income, so the check compared the model's 951 with -1,832.
    from mdtables import shares_from_release
    text = "\n".join(["| Net (loss) income before income taxes | (1,832) |  |  | 156 |  |",
                      "| Income tax (benefit) provision | (2,783) |  |  | (3) |  |",
                      "| Net income | 951 |  |  | 159 |  |",
                      "| Net income attributable to Carvana Co. | 857 |  |  | 79 |  |",
                      "| Weighted-average shares of Class A common stock outstanding - basic | 141,749 |  | 130,164 |",
                      "| Weighted-average shares of Class A common stock outstanding - diluted | 225,522 |  | 139,859 |"])
    sb, sd, ni = shares_from_release(text)
    assert ni[0] == 951 and sb[0] == 141749 and sd[0] == 225522
