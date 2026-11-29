"""The rows other skills read by label (shared contract, 2026-11-28):

- "FCF after SBC" (R-110): the house never adds SBC back in a cash-flow number used for valuation. CFO adds SBC back as
  a non-cash charge, so FCF overstates the cash owners keep; FCF yield, P/FCF and the Short Check conversion tick read
  this row instead. It must sit in FREE CASH FLOW under exactly this label and be FCF minus the cash-flow SBC add-back.
- "Capex / D&A" (R-087): above 1 the company is growing its asset base, about 1 maintaining it, persistently below 1
  under-investing. A positive ratio, so a reader can compare it to 1 without minding capex's negative sign.
- Net share change (R-111): buybacks are judged by what happens to the diluted share count after SBC, not by dollars spent.
- Tangible ROIC (R-069): the same NOPAT over invested capital without goodwill and intangibles, so an acquirer's
  return on the business it runs shows beside its return on what it paid."""
import openpyxl
import pytest
from openpyxl.utils import get_column_letter as L

from analyze import run
from evaluate import Book
from verify import check


def find(ws, label, col=2, after=1):
    return next(r for r in range(after, ws.max_row + 1) if ws.cell(r, col).value == label)


@pytest.fixture
def built(mod_path, tmp_path):
    work = str(tmp_path / "work")
    assert run(mod_path, work)["code"] == 0
    wb = openpyxl.load_workbook(mod_path)
    return wb["MOD"], Book(wb), work


def val(b, r, c):
    return b.value("MOD", f"{c}{r}")


def test_fcf_after_sbc_takes_the_sbc_add_back_out_of_fcf(built):
    ws, b, _ = built
    fcf_sec = find(ws, "FREE CASH FLOW", col=1)
    r = find(ws, "FCF after SBC", after=fcf_sec)
    fcf, sbc = find(ws, "(+/-) Free Cash Flow", after=fcf_sec), find(ws, "(+) SBC")
    for c in ("J", "N", "V"):                                   # a quarter, a full year, the latest actual quarter
        assert val(b, sbc, c) > 0                               # the fixture's add-back is positive, as filed
        assert val(b, r, c) == pytest.approx(val(b, fcf, c) - val(b, sbc, c))
        assert val(b, r, c) < val(b, fcf, c)                    # SBC is a cost: after-SBC FCF is the smaller number
    assert ws.cell(r + 1, 2).value == "% margin"                # margin like FCF's own
    rev = find(ws, "Revenue:")
    assert val(b, r + 1, "J") == pytest.approx(val(b, r, "J") / val(b, rev, "J"))


def test_capex_to_da_is_a_positive_ratio(built):
    ws, b, _ = built
    r = find(ws, "Capex / D&A", after=find(ws, "FREE CASH FLOW", col=1))
    capex, da = find(ws, "(-) CapEx (Purchase of PP&E)"), find(ws, "(+) Depreciation & Amortization")
    for c in ("J", "N"):
        assert val(b, capex, c) < 0 < val(b, r, c)
        assert val(b, r, c) == pytest.approx(-val(b, capex, c) / val(b, da, c))


def test_net_share_change_is_diluted_shares_yoy(built):
    ws, b, _ = built
    r = find(ws, "Net share change (diluted shares, % yoy)", after=find(ws, "FREE CASH FLOW", col=1))
    sd = find(ws, "Shares, diluted")
    assert val(b, r, "J") == pytest.approx(val(b, sd, "J") / val(b, sd, "D") - 1)   # Q1 22 vs Q1 21
    assert ws[f"D{r}"].value is None                                                # no year-ago quarter yet


def test_tangible_roic_leaves_goodwill_and_intangibles_out(built):
    ws, b, _ = built
    roic = find(ws, "ROIC, ROE, ROA", col=1)
    ic_a, ic_t = find(ws, "Invested Capital (asset based)"), find(ws, "Invested Capital (tangible, ex goodwill & intangibles)")
    gwi = find(ws, "Goodwill & Intangibles")
    assert roic < ic_t
    assert val(b, ic_t, "J") == pytest.approx(val(b, ic_a, "J") - val(b, gwi, "J"))
    rt, ra = find(ws, "ROIC tangible (Invested Cap Avg) TTM"), find(ws, "ROIC asset (Invested Cap Avg) TTM")
    nopat, avg_t = find(ws, "TTM NOPAT"), find(ws, "Invested Cap Avg (tangible)")
    assert val(b, rt, "V") == pytest.approx(val(b, nopat, "V") / val(b, avg_t, "V"))
    assert val(b, rt, "V") > val(b, ra, "V")                    # less capital, same NOPAT


def test_verify_checks_the_new_rows(built, mod_path):
    ws, _, work = built
    assert check(mod_path, work)[0] == []
    for lab in ("FCF after SBC", "Capex / D&A", "Net share change (diluted shares, % yoy)",
                "ROIC tangible (Invested Cap Avg) TTM"):
        wb = openpyxl.load_workbook(mod_path); ws = wb["MOD"]
        r = find(ws, lab)
        keep = ws[f"P{r}"].value
        ws[f"P{r}"] = "=1"
        wb.save(mod_path)
        assert any(f"P{r}" in f for f in check(mod_path, work)[0]), lab
        wb = openpyxl.load_workbook(mod_path); wb["MOD"][f"P{r}"] = keep; wb.save(mod_path)


def test_no_sbc_row_shows_na_and_says_so_rather_than_passing_fcf_off_as_after_sbc(mod_path, tmp_path):
    # a model with no SBC line must not quietly show FCF under the "FCF after SBC" label
    wb = openpyxl.load_workbook(mod_path); wb["MOD"]["B73"] = None; wb.save(mod_path)
    work = str(tmp_path / "work")
    res = run(mod_path, work)
    wb = openpyxl.load_workbook(mod_path); ws, b = wb["MOD"], Book(wb)
    r = find(ws, "FCF after SBC")
    assert val(b, r, "J") == "n.a."
    assert any(t == "Missing row" and w == "FCF_SBC" for t, w, _ in res["log"])
    assert check(mod_path, work)[0] == []
