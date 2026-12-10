"""Statement shapes first met at NewMarket (NEU). Every one of its 43 filings failed the cash roll-forward for one
reason: the exchange-rate line is worded 'Effect of foreign exchange on cash and cash equivalents'."""
from extract import map_cf


def test_effect_of_foreign_exchange_is_the_exchange_rate_line():
    # NEU: 'Effect of foreign exchange on cash and cash equivalents'. Known wordings were 'Effect of exchange rate ...',
    # 'Effect of foreign currency ...' and 'Foreign currency effect ...'; this one was skipped, so beginning cash plus
    # the three activities missed ending cash by the exchange effect (1.376 in 2025) in every filing.
    rows = [("Cash and cash equivalents at beginning of year", [77.476]),
            ("Cash flows from operating activities:", []), ("Net income", [418.0]),
            ("Cash provided from (used in) operating activities", [568.967]),
            ("Cash provided from (used in) investing activities", [-291.084]),
            ("Cash provided from (used in) financing activities", [-279.137]),
            ("Effect of foreign exchange on cash and cash equivalents", [1.376]),
            ("Increase (decrease) in cash and cash equivalents", [0.122]),
            ("Cash and cash equivalents at end of year", [77.598])]
    C, Cc = map_cf(rows, [])
    assert Cc["FX"] == 1.376
    assert abs(Cc["BEG"] + Cc["CFO"] + Cc["CFI"] + Cc["CFF"] + Cc["FX"] - Cc["END"]) < 1e-6


def test_interest_and_financing_expenses_is_interest_expense():
    # NEU: 'Interest and financing expenses, net' (57.4 in 2024) sat in Other Income, so the model's interest expense
    # row was empty for a company with about $1 billion of debt and interest coverage could not be computed.
    from extract import map_is, tot
    rows = [("Net sales", [2786.558]), ("Cost of goods sold", [1900.212]), ("Gross profit", [886.346]),
            ("Selling, general, and administrative expenses", [171.412]), ("Research, development, and testing expenses", [124.898]),
            ("Operating profit", [590.036]), ("Interest and financing expenses, net", [57.366]),
            ("Other income (expense), net", [51.437]), ("Income before income tax expense", [584.107]),
            ("Income tax expense", [121.694]), ("Net income", [462.413])]
    I, Ic = map_is(rows, [])
    assert tot(I, "INTEXP") == -57.366 and tot(I, "OTHINC") == 51.437
