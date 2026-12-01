"""The weekly note (spec 4 step 7): Markdown only, conclusion first, then the moves, the Street, what entered the
debate, the librarian's flags, the levels, the data notes and one chart since the thesis date. Every number comes from
row.json (numbers_week.py) and trips.json (tripwires.py); nothing is retyped.

  python3 note.py --row row.json --trips trips.json --flags flags.json --debate debate_new.md --week week.json
                  --status S --out-dir "<TD>/Monitor" [--members members.json]
  python3 note.py --ticker T --day D --problem "why" [--thesis-date D] --status S --out-dir DIR
                  (the fetch failed: numbers missing)
A flag none of whose entries is dated after the thesis version is listed with "(known at the last thesis version)".
Prints {"md": ..., "chart": ...}."""
import argparse
import json
import os

from numbers_week import BENCHMARKS, DAILY_DIVISOR, FLAG_SIGMAS
from tripwires import flag_is_new

REVIEW = "/track-review"
PERIODS = (("0q", "this quarter"), ("+1q", "next quarter"), ("0y", "this fiscal year"), ("+1y", "next fiscal year"))


def pct(v, signed=True):
    return "n/a" if v is None else (f"{v:+.1%}" if signed else f"{v:.1%}")


def num(v, f="{:.2f}"):
    return "n/a" if v is None else f.format(v)


def conclusion(trips):
    rev = [t for t in trips if t["suggests"] == REVIEW]
    other = [t for t in trips if t["suggests"] != REVIEW]
    head = ("**Review suggested:** " + "; ".join(f"{t['says']} ({t['rule']})" for t in rev)
            + f". Running `{REVIEW}` is your call.") if rev else "**Nothing to do this week.**"
    lines = [head]
    if other:
        lines.append("Also: " + "; ".join(f"`{t['suggests']}`: {t['says']} ({t['rule']})" for t in other) + ".")
    return lines


def _price(r):
    L = ["## Price", "", "| Period | From | Stock | vs S&P 500 | vs group |", "|---|---|---|---|---|"]
    for key, label, start in (("since", "Since the last look", f"close of {r.get('since_base') or r['since']}"),
                              ("thesis", "Since the thesis version", r.get("thesis_date")),
                              ("ytd", "Year to date", f"{r['as_of'][:4]}-01-01")):
        L.append(f"| {label} | {start or 'n/a'} | {pct(r.get(f'ret_{key}'))} | {pct(r.get(f'rel_spx_{key}'))} | "
                 f"{pct(r.get(f'rel_group_{key}'))} |")
    L += ["", f"Price {num(r['price'])} on {r['as_of']}. Relative moves are (1 + stock) / (1 + benchmark) - 1 (R-051); "
          f"the group is the equal-weighted basket of {(r.get('members_used') or {}).get('since', r['members'])} of "
          f"{r['members']} members (model-momentum's, ex-stock).", "",
          f"The group against the S&P 500: 3-month {pct(r.get('group_rel_3m'))}, 12-1 {pct(r.get('group_rel_12_1'))}; "
          f"quadrant **{r.get('quadrant', 'unknown')}** (R-052).", "",
          f"Beta to the group {num(r.get('beta'))}; daily idio sigma {pct(r.get('idio_sigma_daily'), False)} "
          f"(annual {pct((r.get('idio_sigma_daily') or 0) * DAILY_DIVISOR, False) if r.get('idio_sigma_daily') else 'n/a'}, "
          "R-274).", ""]
    days = r.get("idio_days") or []
    if days:
        L += [f"Idiosyncratic days beyond {FLAG_SIGMAS:g} daily sigmas in the period:", "",
              "| Date | Stock | Group | Idio | Sigmas |", "|---|---|---|---|---|"]
        L += [f"| {d['date']} | {pct(d['move'])} | {pct(d['group'])} | {pct(d['idio'])} | {d['sigmas']:+.1f} |"
              for d in days]
    else:
        L.append(f"No idiosyncratic day beyond {FLAG_SIGMAS:g} daily sigmas in the period.")
    return L + [""]


def _street(r):
    L = ["## The Street", "", "| Consensus EPS | Period end | Now | 7 days | 30 days | 90 days | Up / down (30 days) |",
         "|---|---|---|---|---|---|---|"]
    rv = r.get("revisions") or {}
    for p, label in PERIODS:
        x = rv.get(p)
        if x:
            L.append(f"| {label} | {x.get('end') or 'n/a'} | {num(x.get('now'))} | {pct(x.get('chg_7d'))} | "
                     f"{pct(x.get('chg_30d'))} | {pct(x.get('chg_90d'))} | {x.get('up_30d', 'n/a')} / "
                     f"{x.get('down_30d', 'n/a')} |")
    if not rv:
        L.append("| no consensus from Yahoo this week | | | | | | |")
    L.append("")
    ch = r.get("changes") or []
    if ch:
        L += ["Rating and target changes in the period:", ""]
        L += [f"- {c.get('date', '')} {c.get('firm', '?')}: {c.get('fromGrade') or '?'} to {c.get('toGrade') or '?'}"
              f" ({c.get('action', '')})" + (f", target {num(c.get('priorCurrentPriceTarget'))} to "
                                             f"{num(c.get('currentPriceTarget'))}" if c.get("currentPriceTarget") else "")
              for c in ch]
    else:
        L.append("No rating or target change in the period.")
    sh = r.get("short") or {}
    L += ["", f"Short interest {pct(sh.get('pct_float'), False)} of float, {num(sh.get('days_to_cover'), '{:.1f}')} "
          f"days to cover (as of {sh.get('date') or 'n/a'}). Next earnings {r.get('next_earnings') or 'n/a'}. Mean "
          f"target {num(r.get('target_mean'))} from {r.get('analysts') or 'n/a'} analysts.", ""]
    return L


def _levels(r):
    lv = r.get("levels") or {}
    L = ["## Levels", "", "From the latest thesis version. Distance = the level / the price - 1.", "",
         "| Level | Price | Distance |", "|---|---|---|"]
    for k, label in (("buy", "Buy (R-214)"), ("no_brainer", "No-brainer (R-215)"), ("trim", "Trim (R-301)")):
        L.append(f"| {label} | {num(lv.get(k)) if lv.get(k) else 'none set'} | {pct(r.get(f'to_{k}'))} |")
    return L + [""]


def _flag(f, version):
    old = "" if flag_is_new(f, version)[0] else " (known at the last thesis version)"
    return f"- {f.get('kind')}" + (f" ({f['driver']})" if f.get("driver") else "") + f": {f.get('what')}{old}"


def write(out_dir, r, trips, flags, debate, chart, status, ticker=None, day=None, problem=None, members=None,
          thesis_date=None):
    t, d = (r["ticker"], r["as_of"]) if r else (ticker, day)
    version = (r.get("thesis_date") if r else None) or thesis_date
    os.makedirs(out_dir, exist_ok=True)
    L = [f"# {t} monitor, {d}", "", *conclusion(trips), "",
         f"Position status: {status}. Period: since {r['since'] if r else 'n/a'}. Every move and Street number below is "
         "from Yahoo through lib/marketdata this week; nothing here changes the model.", ""]
    if r:
        L += _price(r) + _street(r)
    else:
        L += ["## Price and the Street", "", f"The numbers are missing this week: {problem or 'the fetch failed'}. "
              "No CSV row was written; the price tripwires could not run.", ""]
    L += ["## The debate this week", ""]
    L += [x for x in debate if x.strip()] or ["Nothing new entered `debate.md` this week."]
    L += ["", "## Flags", ""]
    L += [_flag(f, version) for f in flags] or ["The librarian raised no flag."]
    L += [""]
    if r:
        L += _levels(r)
    notes = list(r.get("data_notes") or []) if r else []
    if members and members.get("error") and not r:          # with a row, numbers_week already said it
        notes.append(f"no group measures: {members['error']}")
    if members:
        if members.get("stale"):
            notes.append(f"the universe snapshot is stale (as of {members.get('snapshot_as_of')}): group membership "
                         "may be out of date; prices are this week's")
        notes += [f"group: {x}" for x in members.get("why") or []]
    L += ["## Data notes", ""] + ([f"- {x}" for x in notes] or ["None."]) + [""]
    if chart:
        L += [f"![{t} since the thesis]({os.path.basename(chart)})", ""]
    p = os.path.join(out_dir, f"{d} {t} monitor.md")
    with open(p, "w") as f:
        f.write("\n".join(L))
    return p


def _rebase(s, base, key):
    i = next((k for k, x in enumerate(s["dates"]) if x >= base), None)
    if i is None or not s[key][i]:
        return None
    return s["dates"][i:], [v / s[key][i] * 100 for v in s[key][i:]]


def chart(out_png, week, row, thesis_date):
    """The stock (price), the equal-weighted group basket and the S&P 500 (total return), rebased to 100 at the thesis
    date (the period start when there is no thesis yet); buy and trim drawn where the stock's price would reach them."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.dates as mdates
    import matplotlib.pyplot as plt
    import datetime as dt
    t, b = week["ticker"], week["benchmark"]
    base = thesis_date or row["since"]
    stock = _rebase(week["prices"][t], base, "close")
    if not stock:
        return None
    to_d = lambda ds: [dt.date.fromisoformat(x) for x in ds]  # noqa: E731
    fig, ax = plt.subplots(figsize=(9, 4.5), dpi=120)
    ax.plot(to_d(stock[0]), stock[1], color="#1f4e79", lw=1.8, label=f"{t} (price)")
    members = [k for k in week["prices"] if k not in (t, b, *BENCHMARKS)]
    reb = [x for x in (_rebase(week["prices"][m], base, "adjclose") for m in members) if x]
    if reb:
        idx = {d: [] for d in stock[0]}
        for ds, vs in reb:
            for d, v in zip(ds, vs):
                if d in idx:
                    idx[d].append(v)
        ds = [d for d in stock[0] if idx[d]]
        ax.plot(to_d(ds), [sum(idx[d]) / len(idx[d]) for d in ds], color="#c55a11", lw=1.2,
                label=f"group basket ({len(reb)}, equal-weighted, total return)")
    spx = _rebase(week["prices"][b], base, "adjclose")
    if spx:
        ax.plot(to_d(spx[0]), spx[1], color="#7f7f7f", lw=1.2, label="S&P 500 (total return)")
    p0 = week["prices"][t]["close"][week["prices"][t]["dates"].index(stock[0][0])]
    for k, col in (("buy", "#2e7d32"), ("trim", "#b71c1c")):
        lv = (row.get("levels") or {}).get(k)
        if lv:
            ax.axhline(lv / p0 * 100, color=col, ls="--", lw=1, label=f"{k} {lv:.2f}")
    ax.set_title(f"{t} since the thesis ({base})")
    ax.set_ylabel(f"rebased to 100 on {stock[0][0]}")
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%b %y"))
    ax.grid(alpha=0.3)
    ax.legend(fontsize=8, loc="best")
    fig.tight_layout()
    fig.savefig(out_png)
    plt.close(fig)
    return out_png


def _load(p, default):
    if not p or not os.path.exists(p):
        return default
    with open(p) as f:
        return json.load(f)


def main():
    ap = argparse.ArgumentParser()
    for a in ("row", "trips", "flags", "debate", "week", "members", "ticker", "day", "problem", "thesis-date"):
        ap.add_argument(f"--{a}")
    ap.add_argument("--status", required=True)
    ap.add_argument("--out-dir", required=True)
    a = ap.parse_args()
    r = _load(a.row, None)
    debate = open(a.debate).read().splitlines() if a.debate and os.path.exists(a.debate) else []
    png = None
    if r and a.week and os.path.exists(a.week):
        os.makedirs(a.out_dir, exist_ok=True)
        png = chart(os.path.join(a.out_dir, f"{r['as_of']} {r['ticker']} monitor.png"), _load(a.week, None), r,
                    a.thesis_date or r.get("thesis_date"))
    md = write(a.out_dir, r, _load(a.trips, []), _load(a.flags, []), debate, png, a.status, ticker=a.ticker,
               day=a.day, problem=a.problem, members=_load(a.members, None), thesis_date=a.thesis_date or None)
    print(json.dumps({"md": md, "chart": png}))


if __name__ == "__main__":
    main()
