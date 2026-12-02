# tests/test_supplement.py: aggregator pages (Google Finance / Koyfin screenshots) as a broker-table supplement.
# Why: Yahoo's feed can miss covering brokers and lag a downgrade for months; a page the user files must be able to
# add a broker and overrule a stale Yahoo row, but never invent a firm or an older view.
from datetime import date

import firms
import supplement as SP

F = firms.Firms()
LABEL = "2026-11-25 Google Finance quant rating - Analyst ratings (screenshots)"

GOOGLE = """## Page 1
Based on 15 Wall Street analysts offering 12 month price targets for SFM in the last 3 months.

| | Price target |
|---|---|
| Highest | $85.00 (+59.41%) |
| Average | $59.08 (+10.80%) |
| Lowest | $45.00 (-15.60%) |

| Analyst | Firm | Recommendation | Action | Price target | Projected | Date |
|---|---|---|---|---|---|---|
| Unknown Analyst | Stifel Nicolaus | Hold | Initiated | $50.00 | -6.2% | 11/17/2026 |
| Chuck Cerankosky | Northcoast Research | Hold | Downgraded | - | - | 11/05/2026 |
| Robert Ohmes | Bank of America Securities | Sell | Downgraded | $47.00 | -11.9% | 10/29/2026 |
| Someone | Imaginary Partners | Buy | Maintained | $90.00 | +50% | 10/29/2026 |

## Page 2
| Analyst | Firm | Recommendation | Action | Price target | Projected | Date |
|---|---|---|---|---|---|---|
| Robert Ohmes | Bank of America Securities | Sell | Downgraded | $47.00 | -11.9% | 10/29/2026 |
| Greg Melich | Evercore ISI | Buy | Maintained | $85.00 | +59.4% | 10/27/2026 |
"""

KOYFIN = """| Item | Value |
|---|---|
| 12-Month Average Target | 54.64 |
| Current Price | 53.36 |

| Analyst Rating | Buy (star rating) |
|---|---|
| Hold | 9 |
| Number of Covering Analysts | 17 |

| Label | Value |
|---|---|
| Price Target - Lowest | 45.00 |
| Price Target - Highest | 65.00 |

| Series | Latest value (callout) |
|---|---|
| FY 2026 | 4.93 |
| FY 2029 | 4.91 |
| FY 2027 | 4.27 |
| EPS (NTM) (callout) | 4.32 |
"""


def test_actions_map_firms_words_targets_and_dates_and_skip_unknown_firms():
    rows, skipped = SP.parse_actions(GOOGLE, LABEL, F)
    by = {r["firm"]: r for r in rows}
    assert by["Stifel"]["kind"] == "Initiation" and by["Stifel"]["pt_to"] == 50.0 and by["Stifel"]["date"] == date(2026, 11, 17)
    assert by["Stifel"]["bucket"] == "Hold" and by["Stifel"]["source"] == f"{LABEL}, line 12"
    assert by["Northcoast Research"]["pt_to"] is None and by["Northcoast Research"]["kind"] == "Downgrade"
    assert by["BofA Securities"]["to"] == "Sell" and by["BofA Securities"]["bucket"] == "Sell"
    assert "Evercore ISI" in by                                   # tables on later pages count too
    assert len([r for r in rows if r["firm"] == "BofA Securities"]) == 1   # duplicate rows collapse
    assert [s["firm"] for s in skipped] == ["Imaginary Partners"]  # never guessed


def test_consensus_reads_targets_counts_and_fy_eps_by_label():
    g = SP.parse_consensus(GOOGLE, LABEL, {"q": "Q4 26", "fy": "FY 26", "fy1": "FY 27"})
    assert g["pt"]["mean"]["value"] == 59.08 and g["pt"]["high"]["value"] == 85.0 and g["pt"]["low"]["value"] == 45.0
    assert g["pt"]["n"]["value"] == 15 and g["pt"]["mean"]["line"] == 7
    k = SP.parse_consensus(KOYFIN, "koyfin", {"q": "Q4 26", "fy": "FY 26", "fy1": "FY 27"})
    assert k["pt"]["mean"]["value"] == 54.64 and k["pt"]["n"]["value"] == 17 and k["pt"]["low"]["value"] == 45.0
    assert k["eps"]["FY 26"]["value"] == 4.93 and k["eps"]["FY 27"]["value"] == 4.27 and k["eps"]["NTM"]["value"] == 4.32
    assert "FY 29" not in k["eps"]                                # only the run's labelled years


def _row(firm, d, pt, **kw):
    return {"date": d, "raw": firm, "firm": firm, "type": "bank", "from": "", "to": "Buy", "bucket": "Buy",
            "kind": "Maintains", "pt_from": None, "pt_to": pt, "split_adj": False, "pt": pt, "pt_date": d, **kw}


def test_merge_adds_new_firms_replaces_only_newer_actions_and_prunes_dropped():
    asof = date(2026, 11, 25)
    yahoo = [_row("BofA Securities", date(2026, 2, 20), 110.0), _row("Jefferies", date(2026, 11, 2), 63.0)]
    dropped = [_row("Stifel", date(2024, 1, 5), 70.0)]
    supp = [{**_row("BofA Securities", date(2026, 10, 29), 47.0), "to": "Sell", "bucket": "Sell", "source": "g, line 12"},
            {**_row("Jefferies", date(2026, 6, 1), 95.0), "source": "g, line 13"},
            {**_row("Stifel", date(2026, 11, 17), 50.0), "source": "g, line 11"},
            {**_row("Guggenheim", date(2026, 10, 29), None), "source": "g, line 14"},
            {**_row("Old Firm", date(2025, 1, 1), 10.0), "source": "g, line 15"}]
    rows, dropped2, used = SP.merge_rows(yahoo, dropped, supp, asof)
    by = {r["firm"]: r for r in rows}
    assert by["BofA Securities"]["to"] == "Sell" and by["BofA Securities"]["pt"] == 47.0 and by["BofA Securities"]["source"] == "g, line 12"
    assert by["Jefferies"]["pt"] == 63.0 and "source" not in by["Jefferies"]   # Yahoo's newer action wins
    assert by["Stifel"]["pt"] == 50.0 and dropped2 == []                          # covered again: not "dropped"
    assert by["Guggenheim"]["pt"] is None and by["Guggenheim"]["pt_date"] is None
    assert "Old Firm" not in by                                                   # outside the 12-month window
    assert sorted(u["firm"] for u in used) == ["BofA Securities", "Guggenheim", "Stifel"]


def test_merge_keeps_yahoo_target_when_newer_page_row_prints_none():
    asof = date(2026, 11, 25)
    yahoo = [_row("UBS", date(2026, 7, 30), 55.0)]
    supp = [{**_row("UBS", date(2026, 10, 30), None), "to": "Hold", "bucket": "Hold", "source": "g, line 9"}]
    rows, _, used = SP.merge_rows(yahoo, [], supp, asof)
    assert rows[0]["to"] == "Hold" and rows[0]["pt"] == 55.0 and rows[0]["pt_date"] == date(2026, 7, 30)


def test_pages_returns_every_page_a_vendor_filed_that_day(tmp_path):
    # Why: a vendor export is several documents dated the same day (targets, consensus by line, a valuation grid) and
    # only one holds the broker table; keeping just the first in sort order lost the actions (seen 2026-12-02).
    import supplement, firms as FM
    from datetime import date
    md = tmp_path / "_Street Data" / "_md"
    md.mkdir(parents=True)
    for t in ("Analyst targets by broker vs peers", "Analyst targets by broker", "Consensus by line item"):
        (md / f"2026-12-02 Visible Alpha company report - {t}.md").write_text("| Firm | Rating | Date |\n", encoding="utf-8")
    got, skipped = supplement.pages(str(tmp_path), FM.Firms(), date(2026, 12, 2))
    assert len(got) == 3 and {g[0] for g in got} == {"Visible Alpha"} and skipped == []
