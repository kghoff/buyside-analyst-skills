"""R-110: the subject's P/E and EV/EBITDA history price EPS and EBITDA with stock compensation kept as a cost.
subject.eps_pick / ebitda_pick follow valbasis (the bridges /model-kpis built), never an assumption:
- software-like (both bridges add SBC back): the two "(SBC as a cost)" rows;
- DXCM-like (only Adjusted EBITDA adds SBC back): non-GAAP EPS as is, EBITDA from the "(SBC as a cost)" row;
- an older model without the rows: the non-GAAP rows as before, with warnings in the build notes;
- Px Data on GAAP: GAAP EPS and operating income + D&A (SBC already a cost).
Comps stay on Yahoo's (the Street's) basis, labelled; that is not tested here."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "scripts"))
import subject as S  # noqa: E402  (model-valuation's copy of model-multiples' subject.py)
import valbasis  # noqa: E402

R = {"eps_gaap": 3, "oi": 90, "da": 91}


def lines(sbc_in_ni, sbc_rows):
    """MOD column A / B as valbasis reads it, with the NON-GAAP METRICS layout /model-kpis writes."""
    spec = [("INCOME STATEMENT", ""), ("", "Revenue"), ("", "EPS, diluted"), ("", ""), ("NON-GAAP METRICS", ""),
            ("", ""), ("", "GAAP Net Income"), ("", "(+/-) Amortization of Intangibles")]
    spec += [("", "(+/-) Stock-Based Compensation")] if sbc_in_ni else []
    spec += [("", "Non-GAAP Net Income"), ("", ""), ("", "GAAP Net Income"), ("", "(+/-) D&A"), ("", "(+/-) SBC"),
             ("", "Adjusted EBITDA")]
    spec += [("", "Adjusted EBITDA (SBC as a cost)")] if sbc_rows else []
    spec += [("", ""), ("", "Non-GAAP Net Income"), ("", "Non-GAAP Diluted Shares"), ("", "Non-GAAP EPS, Diluted")]
    spec += [("", "Non-GAAP EPS (SBC as a cost)")] if sbc_rows and sbc_in_ni else []
    spec += [("", ""), ("BALANCE SHEET", "")]
    return [(i, a, b) for i, (a, b) in enumerate(spec, 1)]


def row(L, label):
    return next(r for r, _, b in L if b == label)


def test_software_like_uses_both_sbc_as_a_cost_rows():
    L = lines(True, True); vb = valbasis.choose(L)
    assert S.eps_pick(R, "ng", vb) == (row(L, "Non-GAAP EPS (SBC as a cost)"), "non-GAAP, SBC as a cost")
    assert S.ebitda_pick(R, "ng", vb) == ([row(L, "Adjusted EBITDA (SBC as a cost)")], "adjusted EBITDA, SBC as a cost")


def test_dxcm_like_keeps_non_gaap_eps_and_lowers_ebitda():
    L = lines(False, True); vb = valbasis.choose(L)
    assert S.eps_pick(R, "ng", vb) == (row(L, "Non-GAAP EPS, Diluted"), "non-GAAP, SBC as a cost")
    assert S.ebitda_pick(R, "ng", vb)[0] == [row(L, "Adjusted EBITDA (SBC as a cost)")]
    assert not any("Rerun /model-kpis" in n for n in S.basis_notes("ng", vb))


def test_older_model_falls_back_with_warnings():
    L = lines(True, False); vb = valbasis.choose(L)
    assert S.eps_pick(R, "ng", vb) == (row(L, "Non-GAAP EPS, Diluted"), "non-GAAP, SBC added back")
    assert S.ebitda_pick(R, "ng", vb) == ([row(L, "Adjusted EBITDA")], "adjusted EBITDA, SBC added back")
    assert sum("Rerun /model-kpis" in n for n in S.basis_notes("ng", vb)) == 2


def test_gaap_basis_is_gaap_eps_and_oi_plus_da():
    vb = valbasis.choose(lines(True, True))
    assert S.eps_pick(R, "gaap", vb) == (3, "GAAP")
    assert S.ebitda_pick(R, "gaap", vb) == ([90, 91], "EBITDA = operating income + D&A")


def test_dxcm_reference_model_prices_non_gaap_eps_and_warns_on_ebitda():
    """The DXCM reference model predates the rows: non-GAAP EPS (no SBC in its net income bridge) and Adjusted EBITDA
    kept, with the warning to rerun /model-kpis (its EBITDA bridge adds SBC back)."""
    import metrics
    from conftest import REFERENCE
    from modmap import ModMap
    mm = ModMap(REFERENCE)
    vb = S.val_basis(REFERENCE)
    rows, warns, texts = metrics._rows(mm, "ng", vb)
    keys = {r: k for k, r in mm.keys.items()}
    assert keys[rows["eps"][0]] == "NON-GAAP METRICS | Non-GAAP EPS, Diluted"
    assert keys[rows["ebitda"][0]] == "NON-GAAP METRICS | Adjusted EBITDA"
    assert texts == {"eps": "non-GAAP, SBC as a cost", "ebitda": "adjusted EBITDA, SBC added back"}
    assert any("Adjusted EBITDA bridge adds stock compensation back" in w for w in warns)
