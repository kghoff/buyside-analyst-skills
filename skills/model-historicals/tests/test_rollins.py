"""Statement shapes first met at Rollins (ROL). Before this rule none of its 43 filings could be read.
The statements are in thousands, which the parser turns into millions (1,000 thousand is 1.0)."""
from mdtables import find_tables


def statement(title, rows):
    body = "\n".join(f"| {lab} | " + " | ".join(f"{v:,}" for v in vals) + " |" if vals else f"| {lab} |  |" for lab, vals in rows)
    return f"{title}\n\nRollins, Inc. and Subsidiaries\n\n(in thousands except share information)\n\n|  | December 31,2025 |  | December 31,2024 |\n| --- | --- | --- | --- |\n{body}\n\n\n"


BS = [("ASSETS", []), ("Cash and cash equivalents", [100, 90]), ("Trade receivables", [200, 180]),
      ("Total current assets", [300, 270]), ("Goodwill", [700, 600]), ("Total assets", [1000, 870]),
      ("LIABILITIES", []), ("Accounts payable", [50, 40]), ("Total current liabilities", [50, 40]),
      ("Long-term debt", [450, 430]), ("Total liabilities", [500, 470]), ("Total stockholders’ equity", [500, 400]),
      ("Total liabilities and stockholders’ equity", [1000, 870])]


def test_a_statement_of_financial_position_is_the_balance_sheet():
    # ROL titles its balance sheet 'CONSOLIDATED STATEMENTS OF FINANCIAL POSITION' (10-K) and 'CONDENSED CONSOLIDATED
    # STATEMENTS OF FINANCIAL POSITION' (10-Q); the parser knew only 'balance sheet(s)', so every filing lacked one
    for title in ("CONSOLIDATED STATEMENTS OF FINANCIAL POSITION", "CONDENSED CONSOLIDATED STATEMENTS OF FINANCIAL POSITION",
                  "Consolidated Statement of Financial Condition"):
        t = find_tables(statement(title, BS))
        assert "BS" in t and dict(t["BS"])["Total assets"][0] == 1.0, title


def test_the_table_of_contents_line_is_not_taken_for_the_statement():
    # the 10-Q's table of contents lists the same title with a page number; the real statement follows later
    toc = "|  | CONDENSED CONSOLIDATED STATEMENTS OF FINANCIAL POSITION | 3 |\n\n"
    t = find_tables(toc + statement("CONDENSED CONSOLIDATED STATEMENTS OF FINANCIAL POSITION", BS))
    assert dict(t["BS"])["Total assets"][0] == 1.0
