# tests/test_snapshots.py
import json
import os

import pytest

import snapshots
from conftest import snap


def trend(period, end, eps, rev, n=10):
    return {"period": period, "endDate": end,
            "earningsEstimate": {"avg": eps, "low": eps - 0.1, "high": eps + 0.1, "numberOfAnalysts": n},
            "revenueEstimate": {"avg": rev * 1e6, "low": (rev - 10) * 1e6, "high": (rev + 10) * 1e6, "numberOfAnalysts": n + 1},
            "epsRevisions": {"upLast30days": 2, "downLast30days": 5}}


SNAP = {"asof": "2026-11-12", "ticker": "X",
        "yahoo": {"trend": [trend("0q", "2026-12-31", 0.7, 1384), trend("+1q", "2027-03-31", 0.6, 1300),
                            trend("0y", "2026-12-31", 2.7, 5228), trend("+1y", "2027-12-31", 3.1, 5775)],
                  "recommendation": [{"period": "0m", "strongBuy": 4, "buy": 22, "hold": 3, "sell": 0, "strongSell": 1}],
                  "financial": {"targetMeanPrice": 98.6, "targetHighPrice": 120, "targetLowPrice": 79, "numberOfAnalystOpinions": 26}},
        "nasdaq": {"forecast": {"quarterlyForecast": {"rows": [
            {"fiscalEnd": "Dec 2026", "consensusEPSForecast": 0.71, "highEPSForecast": 0.76, "lowEPSForecast": 0.67, "noOfEstimates": 10},
            {"fiscalEnd": "Jun 2027", "consensusEPSForecast": "$0.80", "highEPSForecast": 0.9, "lowEPSForecast": 0.7, "noOfEstimates": 5}]}}}}


def test_consensus_uses_the_model_periods_and_millions():
    c = snapshots.consensus(SNAP, 12)
    assert c["labels"] == {"q": "Q4 26", "fy": "FY 26", "fy1": "FY 27"}
    assert c["eps"]["fy1"] == pytest.approx({"mean": 3.1, "low": 3.0, "high": 3.2, "n": 10})
    assert c["rev"]["q"]["mean"] == 1384 and c["rev"]["q"]["n"] == 11
    assert c["pt"] == {"mean": 98.6, "high": 120, "low": 79, "n": 26}


def test_rows_add_nasdaq_only_for_periods_yahoo_lacks():
    rows = snapshots.rows(SNAP, 12)
    labels = [r["period"] for r in rows]
    assert labels == ["Q4 26", "Q1 27", "FY 26", "FY 27", "Q2 27"]
    nas = rows[-1]
    assert nas["source"].startswith("Nasdaq") and nas["eps_mean"] == 0.80 and nas["rev_mean"] is None
    assert rows[0]["buy"] == 26 and rows[0]["hold"] == 3 and rows[0]["sell"] == 1
    assert rows[0]["up30"] == 2 and rows[0]["down30"] == 5 and rows[0]["mean_pt"] == 98.6


def _with_nasdaq(q_rows=(), y_rows=()):
    s = json.loads(json.dumps(SNAP))
    s["nasdaq"]["forecast"] = {"quarterlyForecast": {"rows": list(q_rows)}, "yearlyForecast": {"rows": list(y_rows)}}
    return s


def _nrow(end, eps, n=4):
    return {"fiscalEnd": end, "consensusEPSForecast": eps, "highEPSForecast": eps, "lowEPSForecast": eps, "noOfEstimates": n}


def test_nasdaq_on_yahoos_basis_keeps_its_extra_periods():
    s = _with_nasdaq(y_rows=[_nrow("Dec 2026", 2.75), _nrow("Dec 2027", 3.05), _nrow("Dec 2028", 3.6)])
    nb = snapshots.nasdaq_basis(s, 12)
    assert nb["ok"] is True and nb["worst"] == pytest.approx(0.0185, abs=1e-3)
    assert [p for p, _, _ in nb["pairs"]] == ["FY 26", "FY 27"]
    assert "FY 28" in [r["period"] for r in snapshots.rows(s, 12)]


def test_nasdaq_on_another_eps_basis_drops_its_extra_periods():
    # ServiceNow 2026-12-09: Zacks FY 26 2.11 vs Yahoo 3.95; its FY 28 (3.57) sat below Yahoo's FY 27 (4.79)
    s = _with_nasdaq(q_rows=[_nrow("Dec 2026", 0.4), _nrow("Jun 2027", 0.42)],
                     y_rows=[_nrow("Dec 2026", 1.5), _nrow("Dec 2027", 1.8), _nrow("Dec 2028", 2.3)])
    nb = snapshots.nasdaq_basis(s, 12)
    assert nb["ok"] is False and nb["worst"] > snapshots.NASDAQ_BASIS_TOL
    rows = snapshots.rows(s, 12)
    assert [r["period"] for r in rows] == ["Q4 26", "Q1 27", "FY 26", "FY 27"]
    assert all(r["source"] == "Yahoo" for r in rows)


def test_nasdaq_with_no_shared_period_is_unchecked_and_kept():
    s = _with_nasdaq(y_rows=[_nrow("Dec 2028", 3.6)])
    assert snapshots.nasdaq_basis(s, 12) == {"ok": None, "pairs": [], "worst": None}
    assert "FY 28" in [r["period"] for r in snapshots.rows(s, 12)]


def test_load_all_sorts_by_date_and_changes_compares_the_last_two(tmp_path):
    d = tmp_path / "snapshots"; d.mkdir()
    old = json.loads(json.dumps(SNAP)); old["asof"] = "2026-10-01"
    old["yahoo"]["trend"][3]["earningsEstimate"]["avg"] = 3.2
    old["yahoo"]["financial"]["targetMeanPrice"] = 95.0
    json.dump(SNAP, open(d / "2026-11-12.json", "w")); json.dump(old, open(d / "2026-10-01.json", "w"))
    allx = snapshots.load_all(str(tmp_path))
    assert [s["asof"] for s in allx] == ["2026-10-01", "2026-11-12"]
    ch = snapshots.changes(allx[-2], allx[-1], 12)
    assert any("FY 27 EPS" in x and "3.20" in x and "3.10" in x for x in ch)
    assert any("mean price target" in x for x in ch)


def test_real_snapshots_have_rows():
    for t in ("DXCM", "MDT"):
        assert snapshots.rows(snap(t), snapshots.periods.fye_month(snap(t)))


def test_duplicate_period_label_rows_are_skipped():
    s = snap("SENS")
    labels = [r["period"] for r in snapshots.rows(s, 12) if r["source"] == "Yahoo"]
    assert len(labels) == len(set(labels))
    assert snapshots.changes(s, s, 12) == []


def test_changes_survives_a_zero_previous_value():
    a = json.loads(json.dumps(SNAP)); b = json.loads(json.dumps(SNAP))
    a["yahoo"]["trend"][0]["earningsEstimate"]["avg"] = 0
    out = snapshots.changes(a, b, 12)
    assert any("0.00 → 0.70" in l and "%" not in l for l in out)


def test_num_reads_bracket_negatives():
    assert snapshots.num("($0.42)") == -0.42
    assert snapshots.num("(0.42)") == -0.42


# ---------------------------------------------------------------- G4.1 (2026-11-29): consensus revisions (R-152)
def _trend_snap(asof, fy0, fy1, lookback=True):
    """A snapshot with epsTrend on 0y / +1y: fy0 / fy1 = (current, 7, 30, 60, 90 days ago)."""
    s = json.loads(json.dumps(SNAP)); s["asof"] = asof
    for t, v in ((s["yahoo"]["trend"][2], fy0), (s["yahoo"]["trend"][3], fy1)):
        t["epsTrend"] = dict(zip(("current", "7daysAgo", "30daysAgo", "60daysAgo", "90daysAgo"), v))
        if not lookback:
            t["epsTrend"] = {"current": v[0]}
    return s


def test_revisions_show_yahoos_counts_as_printed_never_derived():
    # Revisions drive prices (R-152): the band shows direction (now vs 7 / 30 / 60 / 90 days ago) and how many
    # analysts moved up or down. Yahoo's 7-day and 30-day counts are not always nested (DXCM FY 26: up 14 in 7 days,
    # 12 in 30): showing them as printed is honest; deriving one from the other would invent a number.
    s = snap("DXCM")
    rv = {r["period"]: r for r in snapshots.revisions(s, 12)}
    assert list(rv) == ["Q4 26", "Q1 27", "FY 26", "FY 27"]
    fy = rv["FY 26"]
    assert fy["current"] == 2.70066 and fy["30daysAgo"] == 2.66466 and fy["90daysAgo"] == 2.66535
    assert (fy["upLast7days"], fy["upLast30days"], fy["downLast7Days"], fy["downLast30days"]) == (14, 12, 0, 1)
    assert fy["code"] == "0y" and rv["FY 27"]["code"] == "+1y"


def test_revision_history_dedupes_by_date_actual_snapshot_beats_lookback():
    # The latest snapshot's lookback points are dated snapshot date - n days; an actual snapshot on that same date is
    # what the Street printed that day, so it wins over Yahoo's later recollection of it.
    old = _trend_snap("2026-10-13", (2.60, 9, 9, 9, 9), (3.00, 9, 9, 9, 9))      # = 2026-11-12 minus 30 days
    new = _trend_snap("2026-11-12", (2.70, 2.69, 2.66, 2.65, 2.64), (3.10, 3.09, 3.05, 3.04, 3.03))
    h = snapshots.revision_history([old, new], 12)
    assert h["labels"] == ("FY 26", "FY 27") and h["skipped"] == 0
    pts = {p["date"]: p for p in h["points"]}
    assert list(pts) == sorted(pts)                                              # oldest first
    assert pts["2026-10-13"]["fy0"] == 2.60 and pts["2026-10-13"]["kind"] == "snapshot"
    assert pts["2026-11-05"]["fy0"] == 2.69 and pts["2026-11-05"]["kind"] == "7 days before 2026-11-12"
    assert pts["2026-08-14"]["fy1"] == 3.03                                     # 90 days back
    assert pts["2026-11-12"]["fy0"] == 2.70 and pts["2026-11-12"]["kind"] == "snapshot"
    assert len(pts) == 5                                                         # 2 snapshots + 4 lookbacks, one date shared


def test_revision_history_skips_snapshots_without_eps_trend_and_counts_them():
    bare = json.loads(json.dumps(SNAP)); bare["asof"] = "2026-06-01"            # an early fetch: no epsTrend
    new = _trend_snap("2026-11-12", (2.70, 2.69, 2.66, 2.65, 2.64), (3.10, 3.09, 3.05, 3.04, 3.03))
    h = snapshots.revision_history([bare, new], 12)
    assert h["skipped"] == 1 and "2026-06-01" not in {p["date"] for p in h["points"]}


def test_revision_history_follows_one_fiscal_year_across_the_year_roll():
    # A revision is a change in the SAME year's number. A snapshot taken before the year rolled has this year's
    # FY 27 as its +1y: plotting by Yahoo's period code would splice FY 26 into the FY 27 line at year-end.
    before = _trend_snap("2025-11-12", (2.40, 0, 0, 0, 0), (2.90, 0, 0, 0, 0), lookback=False)
    for t, end in zip(before["yahoo"]["trend"], ("2025-12-31", "2026-03-31", "2025-12-31", "2026-12-31")):
        t["endDate"] = end
    new = _trend_snap("2026-11-12", (2.70, 2.69, 2.66, 2.65, 2.64), (3.10, 3.09, 3.05, 3.04, 3.03))
    h = snapshots.revision_history([before, new], 12)
    p = next(x for x in h["points"] if x["date"] == "2025-11-12")
    assert p["fy0"] == 2.90 and p["fy1"] is None                                # FY 26 was then the +1y
