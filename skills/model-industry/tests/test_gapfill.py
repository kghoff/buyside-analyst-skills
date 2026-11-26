import json
import os

from conftest import FIX, REFERENCE
import assemble
import gapfill


def facts(*entries):
    """A companyfacts stub: entries = (tag, fy, start, end, val, filed)."""
    us = {}
    for tag, fy, start, end, val, filed in entries:
        e = {"fy": fy, "fp": "FY", "form": "10-K", "end": end, "val": val, "filed": filed}
        if start:
            e["start"] = start
        us.setdefault(tag, {"units": {"USD": []}})["units"]["USD"].append(e)
    return {"facts": {"us-gaap": us}}


def test_a_year_the_tool_dropped_is_rebuilt_by_period_end_with_the_tools_own_tags():
    # Kroger: the SEC tagged the 10-Ks for the years ending Feb 2025 and Jan 2026 both as 2025, so the tool kept one
    # year and the industry total lost $147bn in 2024 (Kroger's share went to zero on the chart).
    d = {"annual": {"income": {"2025": {"revenues": 150e9}, "2026": {"revenues": 147e9}},
                    "balance": {"2025": {"assets": 50e9}, "2026": {"assets": 52e9}}, "cashFlow": {"2025": {}, "2026": {}}},
         "provenance": {"income": {"2025": {"revenues": {"tag": "RevenueFromContractWithCustomerExcludingAssessedTax"}},
                                   "2026": {"revenues": {"tag": "RevenueFromContractWithCustomerExcludingAssessedTax"}}},
                        "balance": {"2026": {"assets": {"tag": "Assets"}}}}}
    cf = facts(("RevenueFromContractWithCustomerExcludingAssessedTax", 2025, "2024-02-04", "2025-02-01", 147.1e9, "2025-04-01"),
               ("RevenueFromContractWithCustomerExcludingAssessedTax", 2025, "2025-02-02", "2026-01-31", 147.6e9, "2026-04-01"),
               ("Assets", 2025, None, "2025-02-01", 51e9, "2025-04-01"),
               ("Assets", 2025, "2024-02-04", "2025-02-01", 999e9, "2025-04-01"))      # a duration mislabeled: ignored
    added = gapfill.fill_years(d, cf, ["2025-02-01"])
    assert added == {2027: "2025-02-01"}                                              # 2025 and 2026 are taken
    assert d["annual"]["income"]["2027"]["revenues"] == 147.1e9 and d["annual"]["balance"]["2027"]["assets"] == 51e9
    assert d["provenance"]["income"]["2027"]["revenues"]["tag"].endswith("AssessedTax")
    assert gapfill.fill_years(d, cf, ["1999-01-30"]) == {}                            # nothing filed: no label


def test_a_field_the_tool_misses_comes_from_alternate_tags_with_their_names_in_the_note():
    # Kroger reports merchandise costs excluding D&A and inventory as FIFO less the LIFO reserve; the tool's map has
    # neither, so Kroger had no gross margin or ROIC and understated the industry gross margin by its share.
    d = {"annual": {"income": {"2026": {"revenues": 147e9, "cost_of_revenue": None}},
                    "balance": {"2026": {"inventory": None, "payables_and_accrued": None}}, "cashFlow": {"2026": {}}}}
    cf = facts(("CostOfGoodsAndServiceExcludingDepreciationDepletionAndAmortization", 2025, "2025-02-02", "2026-01-31", 113.2e9, "2026-04-01"),
               ("FIFOInventoryAmount", 2025, None, "2026-01-31", 9.4e9, "2026-04-01"),
               ("InventoryLIFOReserve", 2025, None, "2026-01-31", 2.5e9, "2026-04-01"),
               ("AccountsPayableCurrent", 2025, None, "2026-01-31", 10.4e9, "2026-04-01"),
               ("AccruedSalariesCurrent", 2025, None, "2026-01-31", 1.2e9, "2026-04-01"))
    done = gapfill.fill_fields(d, cf, {2026: "2026-01-31"})
    row_i, row_b = d["annual"]["income"]["2026"], d["annual"]["balance"]["2026"]
    assert row_i["cost_of_revenue"] == 113.2e9 and abs(row_b["inventory"] - 6.9e9) < 1 and abs(row_b["payables_and_accrued"] - 11.6e9) < 1
    assert (2026, "inventory", "FIFOInventoryAmount - InventoryLIFOReserve") in done
    assert d["provenance"]["balance"]["2026"]["payables_and_accrued"]["tag"] == "AccountsPayableCurrent + AccruedSalariesCurrent"


def test_assemble_fills_the_dropped_year_and_tells_the_user(tmp_path):
    W = tmp_path
    (W / "sec").mkdir()
    json.dump({"fiscalYearEnd": "1231", "filings": []}, open(W / "sec" / "DXCM.json", "w"))
    json.dump({"fiscalYearEnd": "1231", "filings": [{"fy": 2025, "form": "10-K", "reportDate": "2025-12-31"},
                                                     {"fy": 2024, "form": "10-K", "reportDate": "2024-12-31"},
                                                     {"fy": 2023, "form": "10-K", "reportDate": "2023-12-31"}]},
              open(W / "sec" / "PEER.json", "w"))
    d = json.load(open(os.path.join(FIX, "abt_xbrl.json")))
    rev24 = d["annual"]["income"]["2024"]["revenues"]
    for st in d["annual"]:
        del d["annual"][st]["2024"]                                                   # the tool dropped 2024
    json.dump(d, open(W / "x.json", "w"))
    json.dump(facts(("Revenues", 2024, "2024-01-01", "2024-12-31", rev24, "2025-02-20")), open(W / "cf.json", "w"))
    json.dump({"DXCM": {"sec": str(W / "sec" / "DXCM.json"), "xbrl": None, "tenk_md": []},
               "PEER": {"sec": str(W / "sec" / "PEER.json"), "xbrl": str(W / "x.json"), "facts": str(W / "cf.json"),
                        "tenk_md": []}}, open(W / "fetch.json", "w"))
    P = {"subject": "DXCM", "industry": "CGM", "companies": [{"ticker": "DXCM", "name": "DexCom", "source": "mod"},
                                                              {"ticker": "PEER", "name": "Peer Co", "source": "xbrl"}]}
    I = assemble.assemble(P, REFERENCE, str(W))
    r = I["companies"][1]["lines"]["revenue"]["2024"]
    assert abs(r["v"] - rev24 / 1e6) < 1e-6 and r["note"] == "SEC XBRL Revenues, 10-K for the year ending 2024-12-31"
    assert any(w.startswith("PEER: the year ending 2024-12-31 was missing") and "-> 2024" in w for w in I["warnings"])
