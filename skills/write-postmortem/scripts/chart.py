"""The post-mortem's one chart: the stock, the group and the S&P 500 rebased to 100 over the period (compounded from
the monitor rows), each trade marked at its price, the entry version's buy / no-brainer / trim drawn where the
stock's line would reach them, the big idio days labelled. matplotlib, Agg backend; real dates on the x axis.
  python3 chart.py --evidence evidence.json --monitor <T>/Monitor/monitor.csv --out "<day> <T> post-mortem.png"
Prints {"png", "series", "trades", "levels", "idio_days", "why"}."""
import argparse
import csv
import datetime as dt
import json

import matplotlib

matplotlib.use("Agg")
import matplotlib.dates as mdates  # noqa: E402
import matplotlib.pyplot as plt  # noqa: E402

import evidence  # noqa: E402

LEVELS = (("buy", "--"), ("no_brainer", ":"), ("trim", "-."))


def _series(rows, notes=None):
    """Compounded like evidence.split_row: a week with no S&P move leaves the S&P flat; a week with no group move
    moves the group with the S&P (the group part taken as zero); each such week is named in `notes`."""
    s, g, m = [100.0], [100.0], [100.0]
    for r in rows:
        x = float(r["ret_since"])
        spx, grp = evidence._f(r.get("rel_spx_since")), evidence._f(r.get("rel_group_since"))
        mk = (1 + x) / (1 + spx) - 1 if spx is not None else 0.0
        gr = (1 + x) / (1 + grp) - 1 if grp is not None else mk
        if notes is not None and spx is None:
            notes.append(f"{r['as_of']}: no S&P 500 move, drawn flat")
        if notes is not None and grp is None:
            notes.append(f"{r['as_of']}: no group move, the group drawn with the S&P 500")
        s.append(s[-1] * (1 + x))
        g.append(g[-1] * (1 + gr))
        m.append(m[-1] * (1 + mk))
    return s, g, m


def _d(x):
    return dt.date.fromisoformat(x)


def _entry_version(ev):
    """The version standing at the first decision (else the first version)."""
    vs = ev.get("versions") or []
    first = (ev.get("decisions") or [{}])[0].get("version")
    return next((v for v in vs if v.get("n") == first), vs[0] if vs else {})


def draw(ev, rows, png):
    if not rows:
        return {"png": None, "series": 0, "trades": 0, "levels": 0, "idio_days": 0,
                "why": "no monitor rows in the period: no chart", "notes": []}
    start = min(ev["period"]["start"], rows[0]["as_of"])
    dates = [_d(start)] + [_d(r["as_of"]) for r in rows]
    notes = []
    s, g, m = _series(rows, notes)
    p0 = float(rows[0]["price"]) / (1 + float(rows[0]["ret_since"]))
    fig, ax = plt.subplots(figsize=(9, 4.5))
    ax.plot(dates, s, label=ev["ticker"], linewidth=2, color="#1f4e79")
    ax.plot(dates, g, label="Group (equal-weighted)", color="#7f7f7f")
    ax.plot(dates, m, label="S&P 500", color="#c55a11")
    v, levels = _entry_version(ev), 0
    for k, style in LEVELS:
        if v.get(k):
            ax.axhline(100 * v[k] / p0, linestyle=style, linewidth=0.8, color="#555555",
                       label=f"{k.replace('_', '-')} {v[k]:.2f}")
            levels += 1
    trades = ev.get("trades") or []
    for t in trades:
        up = t["side"] in ("buy", "cover")
        y = 100 * t["price"] / p0
        ax.scatter([_d(t["date"])], [y], marker="^" if up else "v", color="#2e7d32" if up else "#c62828", zorder=5)
        ax.annotate(f"{t['side']} {t['shares']:g}", (_d(t["date"]), y), textcoords="offset points", xytext=(4, 4),
                    fontsize=7)
    idio = ev.get("idio_days") or []
    for d in idio:
        day = _d(d["date"])
        near = min(range(len(dates)), key=lambda i: abs((dates[i] - day).days))
        ax.annotate(f"{d['sigmas']:+.1f}σ", (day, s[near]), textcoords="offset points", xytext=(0, -12),
                    fontsize=7, color="#c62828", ha="center")
    ax.set_title(f"{ev['ticker']}: {ev['period']['start']} to {ev['period']['end']} (rebased to 100)")
    ax.legend(fontsize=7, loc="best")
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%Y-%m-%d"))
    ax.tick_params(axis="x", labelrotation=45, labelsize=7)
    fig.tight_layout()
    fig.savefig(png, dpi=150)
    plt.close(fig)
    return {"png": png, "series": 3, "trades": len(trades), "levels": levels, "idio_days": len(idio), "why": None,
            "notes": notes}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--evidence", required=True)
    ap.add_argument("--monitor", required=True)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    with open(a.evidence, encoding="utf-8") as f:
        ev = json.load(f)
    try:
        with open(a.monitor, newline="", encoding="utf-8") as f:
            rows = [r for r in csv.DictReader(f) if evidence._f(r.get("ret_since")) is not None]
    except OSError:
        rows = []
    rows = evidence._in_period(sorted(rows, key=lambda r: r["as_of"]), ev["period"]["start"], ev["period"]["end"])
    print(json.dumps(draw(ev, rows, a.out)))


if __name__ == "__main__":
    main()
