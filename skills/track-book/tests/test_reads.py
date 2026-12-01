"""Model numbers are read by label, never by cell address: a model rebuilt with a row added must still give the
right number, and a label that is missing must give None (a blank cell with a reason), never a neighbour's value."""
import datetime as dt

import reads
from conftest import short_grid, sum_grid


def test_sum_values_by_label():
    v = reads.sum_values(sum_grid())
    assert v["price_then"] == 82.51 and v["price_date"] == "2026-11-30"
    assert (v["target3"], v["reward_px"], v["risk_px"], v["blended_rr"]) == (122.29, 100.0, 70.0, 1.8)
    assert v["fcf_ps"] == 2.10 and v["fcf_after_sbc"] is True and v["adv_m"] == 343.07


def test_sum_rows_moved_down_are_still_found():
    g = [[None] * 5 for _ in range(3)] + sum_grid()
    assert reads.sum_values(g)["target3"] == 122.29


def test_sum_without_fcf_after_sbc_says_so():
    v = reads.sum_values(sum_grid(sbc=False))
    assert v["fcf_after_sbc"] is False and v["fcf_ps"] == 2.10


def test_missing_label_is_none():
    g = sum_grid()
    g[45][1] = "Something else"                      # the Risk price row
    assert reads.sum_values(g)["risk_px"] is None


def test_short_values_take_the_first_price_row():
    v = reads.short_values(short_grid())
    assert v == {"price_then": 30.0, "reward_px": 21.0, "risk_case": 0.25, "irr": 0.03}


def test_no_grid_gives_all_none():
    assert set(reads.sum_values(None).values()) == {None}
    assert set(reads.short_values(None).values()) == {None}


def test_every_label_read_is_written_by_its_home_tab():
    # a label renamed in model-summary or model-short would otherwise turn every name's cells silently blank
    import os
    repo = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
    src = lambda rel: open(os.path.join(repo, rel)).read()                     # noqa: E731
    summary, short = src("skills/model-summary/scripts/layout.py"), src("skills/model-short/scripts/build.py")
    for lab in [*reads.SUM_LABELS.values(), "Price (date beside it)"]:
        assert f'"{lab}"' in summary, f"SUM label {lab!r} not in model-summary's layout.py"
    for lab in reads.SHORT_LABELS.values():
        assert f'"{lab}"' in short, f"Short Check label {lab!r} not in model-short's build.py"
