"""Fixtures: a research folder with fake brains (thesis versions, trade logs), monitor rows, and fake model grids
(lists of rows shaped like SUM and Short Check), so no test touches the user's files, LibreOffice or the network."""
import datetime as dt
import json
import os
import sys

import pytest

REPO = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
sys.path.insert(0, os.path.join(REPO, "lib", "brain"))

TODAY = dt.date(2026, 12, 1)

VERSION = """## v{n} {date} (pitch)
### Call
Call: {call}
Action: {action}
Price: ${price}
### Levels
buy: {buy}
no-brainer: {nb}
trim: {trim}
### Thesis points
1. A point.
### Catalysts
- 2026-12-10 Investor day (our estimate: up +3%, down -5%)
- 2027-06-30 Far away (our estimate: up +1%, down -1%)
### Links
"""


def thesis(ticker, status="watch", since="2026-11-19", trades=(), versions=()):
    t = f"# {ticker} thesis\n\n## Position (yours)\nstatus: {status}\nsince: {since}\ntrades:\n"
    t += "".join(f"- {x}\n" for x in trades) + "\n"
    for v in versions:
        t += VERSION.format(**v) + "\n"
    return t


V_WATCH = dict(n=1, date="2026-11-30", call="Watch", action="Wait for $64.41", price="82.51", buy="64.41",
               nb="50.66", trim="85.28")
V_LONG = dict(n=2, date="2026-11-28", call="Long", action="Buy, half size", price="50.00", buy="52.00",
              nb="45.00", trim="70.00")
V_SHORT = dict(n=1, date="2026-11-20", call="Short", action="Short, quarter size", price="30.00", buy="", nb="",
               trim="")

MON_HEAD = ("as_of,price,ret_since,rel_spx_since,rel_group_since,ret_thesis,rel_spx_thesis,rel_group_thesis,ret_ytd,"
            "group_rel_3m,group_rel_12_1,quadrant,beta,idio_days_flagged,eps_fy1,eps_fy1_chg_30d,eps_fy2,"
            "eps_fy2_chg_30d,rating_changes,short_pct_float,days_to_cover,next_earnings,to_buy,to_no_brainer,"
            "to_trim,missing")


def mon_row(as_of, quadrant, fy1, fy2, nxt):
    v = dict.fromkeys(MON_HEAD.split(","), "")
    v.update(as_of=as_of, quadrant=quadrant, eps_fy1=fy1, eps_fy2=fy2, next_earnings=nxt, short_pct_float="0.05")
    return ",".join(str(v[k]) for k in MON_HEAD.split(","))


def write_name(rd, ticker, text, monitor=()):
    b = os.path.join(rd, ticker, "Brain")
    os.makedirs(b, exist_ok=True)
    open(os.path.join(b, "thesis.md"), "w").write(text)
    open(os.path.join(b, "log.md"), "w").write(f"# {ticker} brain log\n")
    if monitor:
        os.makedirs(os.path.join(rd, ticker, "Monitor"), exist_ok=True)
        open(os.path.join(rd, ticker, "Monitor", "monitor.csv"), "w").write(MON_HEAD + "\n" + "\n".join(monitor) + "\n")
    return b


@pytest.fixture
def rd(tmp_path):
    """Four names: WAT (watch, pitched, monitored), LNG (long with fills), SHT (short), NOP (a brain, no version)."""
    r = str(tmp_path / "Research")
    write_name(r, "WAT", thesis("WAT", versions=[V_WATCH]),
               [mon_row("2026-11-30", "peak on peak", 2.70, 3.14, "2027-02-11")])
    write_name(r, "LNG", thesis("LNG", "long", "2026-11-28", ["2026-11-28 buy 100 @ 50.00", "2026-11-29 buy 100 @ 48.00"],
                                [V_LONG]), [mon_row("2026-11-30", "early", 4.00, 4.50, "2026-12-15")])
    write_name(r, "SHT", thesis("SHT", "short", "2026-11-20", ["2026-11-20 short 50 @ 30.00"], [V_SHORT]))
    write_name(r, "NOP", thesis("NOP"))
    os.makedirs(os.path.join(r, "MOD"), exist_ok=True)        # a folder with no Brain: never a name
    return r


def sum_grid(price=82.51, day=dt.datetime(2026, 11, 30), target3=122.29, reward=100.0, risk=70.0, blended=1.8,
             fcf_ps=2.10, adv=343.07, sbc=True):
    """SUM's left block as model-summary lays it out (labels in B, values in C, the price date in D)."""
    g = [[None] * 5 for _ in range(60)]
    put = lambda r, label, v, d=None: g[r - 1].__setitem__(slice(1, 4), [label, v, d])   # noqa: E731
    put(6, "Cap table ($M except per share)", None)
    put(7, "Price (date beside it)", price, day)
    put(16, "3M ADV ($M)", adv)
    put(23, "NTM FCF after SBC per share" if sbc else "NTM FCF per share", fcf_ps)
    put(24, "NTM FCF yield (after SBC)" if sbc else "NTM FCF yield (SBC added back)", fcf_ps / price)
    put(29, "3-year target price", target3)
    put(39, "12-month target", reward)
    put(46, "Risk price", risk)
    put(49, "Blended reward / risk", blended)
    return g


def short_grid(price=30.0, reward_px=21.0, risk=0.25, irr=0.03):
    """Short Check's labels in A, values in B ("Price" appears twice: the first is the tab's price)."""
    rows = [["Short check", None], [None, None], [None, None], ["Price", price], ["Verdict (the rule)", "alpha short"],
            ["Expected IRR if the P/E rolls forward (EPS growth + dividend)", irr], ["Price", 999.0],
            ["Reward price", reward_px], ["Risk case: the largest of the three", risk]]
    return rows


@pytest.fixture
def grids():
    return {"SUM": sum_grid(), "Short Check": short_grid()}
