"""The Street-basis check compares consensus EPS with the company's own non-GAAP EPS. MOD's NON-GAAP METRICS section
also holds 'Non-GAAP Net Income for Diluted EPS' (a net income figure, in millions) and, since 2026-11-28, model-kpis'
'Non-GAAP EPS (SBC as a cost)' (our valuation basis, not the company's). Picking either would compare the Street's EPS
with the wrong number and misjudge the basis."""
import types

import checks


def test_eps_ng_is_the_companys_own_non_gaap_eps_row():
    keys = {"INCOME STATEMENT | Revenue": 5, "INCOME STATEMENT | Operating Income": 10,
            "INCOME STATEMENT | Net Income": 20, "INCOME STATEMENT | EPS, diluted": 22,
            "NON-GAAP METRICS | Non-GAAP Net Income": 40,
            "NON-GAAP METRICS | Non-GAAP Net Income for Diluted EPS": 43,
            "NON-GAAP METRICS | Non-GAAP Diluted Shares": 44,
            "NON-GAAP METRICS | Non-GAAP EPS, Diluted": 45,
            "NON-GAAP METRICS | Non-GAAP EPS (SBC as a cost)": 47}
    rows = checks.find_rows(types.SimpleNamespace(keys=keys))
    rows = rows[0] if isinstance(rows, tuple) else rows
    assert rows["eps_ng"] == 45
