"""Statement shapes first met at Universal Health Services (UHS). Every 10-Q tied on the first read; no 10-K did: the
annual balance sheet lists property and equipment by class under a heading and prints its subtotals without labels.
Each test is the real filing pattern."""
from extract import map_bs, tot, CA, NCA

# UHS 2024 10-K, balance sheet assets (first column, $ thousands as printed)
ASSETS = [("Assets", []), ("Current assets:", []), ("Cash and cash equivalents", [125983]),
          ("Accounts receivable, net", [2177751]), ("Supplies", [220940]), ("Other current assets", [291614]),
          ("Total current assets", [2816288]),
          ("Property and Equipment", []), ("Land", [745706]), ("Buildings and improvements", [7671206]),
          ("Equipment", [3260350]), ("Property under finance lease", [125018]), ("", [11802280]),
          ("Accumulated depreciation", [-6071058]), ("", [5731222]), ("Construction-in-progress", [841003]),
          ("", [6572225]),
          ("Other assets:", []), ("Goodwill", [3932879]), ("Deferred income taxes", [118449]),
          ("Right of use assets-operating leases", [418719]), ("Deferred charges", [9404]), ("Other", [601785]),
          ("", [5081236]), ("Total Assets", [14469749]),
          ("Liabilities and Stockholders' Equity", []), ("Current liabilities:", []), ("Accounts payable", [632001]),
          ("Total current liabilities", [632001]), ("Long-term debt", [7171082]),
          ("Total stockholders' equity", [6666666]), ("Total Liabilities and Stockholders' Equity", [14469749])]


def test_a_property_block_with_unlabeled_subtotals_adds_up_to_net_property():
    # land, buildings, equipment and leased property, less accumulated depreciation, plus construction in progress:
    # the net is printed three times without a label, so there is no 'Property and equipment, net' line to take. The
    # whole block was dropped as 'gross parts of a net line' and total assets came out 6,572 short (net PP&E itself).
    B, Bc = map_bs(ASSETS, [])
    assert tot(B, "PPE") == 6572225
    assert tot(B, *CA, *NCA) == Bc["TA"] == 14469749
    assert tot(B, "GWI") == 3932879                     # the block ends at the next heading: goodwill is its own row


def test_a_property_block_that_prints_its_net_line_still_uses_only_that_line():
    # the usual layout (SCL, DXCM): parts under 'Property and equipment, at cost:', then a labeled net line. Only the
    # net line is the balance; adding the parts as well would count the assets twice.
    rows = [("Cash and cash equivalents", [100.0]), ("Total current assets", [100.0]),
            ("Property, plant and equipment, at cost:", []), ("Land", [50.0]), ("Buildings", [400.0]),
            ("Less: accumulated depreciation", [-150.0]), ("Property, plant and equipment, net", [300.0]),
            ("Goodwill", [80.0]), ("Total assets", [480.0]),
            ("Total current liabilities", [0.0]), ("Total stockholders' equity", [480.0]),
            ("Total liabilities and stockholders' equity", [480.0])]
    B, Bc = map_bs(rows, [])
    assert tot(B, "PPE") == 300.0 and tot(B, *CA, *NCA) == 480.0


def test_accumulated_depreciation_printed_as_a_positive_number_is_still_subtracted():
    # some filings print 'Less accumulated depreciation 6,071' without parentheses; in a block with no net line it
    # reduces property either way
    rows = [r if r[0] != "Accumulated depreciation" else ("Less accumulated depreciation", [6071058]) for r in ASSETS]
    B, Bc = map_bs(rows, [])
    assert tot(B, "PPE") == 6572225


def test_income_left_after_unvested_restricted_share_grants_is_the_eps_numerator():
    # UHS's EPS note: 'Less: Net income attributable to unvested restricted share grants (2,059)' and then 'Net income
    # attributable to UHS—basic and diluted 989,531', the amount EPS divides. Unread, the model divided all of the
    # shareholders' income by the shares and basic EPS came out 1 to 4 cents high in 14 periods (2021: 12.02 against 11.99).
    from extract import allocated_in_note
    note = "\n".join([
        "| Basic and diluted: |  |  |  |", "| Net Income |  | $ | 987,632 |  |  | $ | 952,790 |  |",
        "| Less: Net (income) loss attributable to noncontrolling interest |  |  | 3,958 |  |  |  | (8,837 | ) |",
        "| Less: Net income attributable to unvested restricted share grants |  |  | (2,059 | ) |  |  | (2,981 | ) |",
        "| Net income attributable to UHS—basic and diluted |  | $ | 989,531 |  |  | $ | 940,972 |  |",
        "| Weighted average number of common shares—basic |  |  | 82,519 |  |  |  | 85,061 |  |"])
    assert allocated_in_note(note, 0.001) == 989.531
    # a net income line that merely follows some other deduction is not the allocation
    other = note.replace("unvested restricted share grants", "preferred dividends")
    assert allocated_in_note(other, 0.001) is None
