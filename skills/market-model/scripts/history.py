"""This run's history rows (spec 5.2, 5.4): the Market tab's monthly row (one per universe snapshot; a rerun on the
same snapshot replaces it; an older snapshot stops), each calendar year finished since the last year row (December's
last ^GSPC close, NTM and trailing EPS from our snapshot nearest Dec 31, within 45 days either side), and the
year-to-date row. Yields: ^TNX is quoted in percent; rows hold decimals."""
import datetime as dt

from marketmath import BASIS, close_on_or_before

NEAR_DAYS = 45


def tnx_on(tnx, day):
    c = close_on_or_before(tnx, day)
    return (c[1] / 100, c[0]) if c else (None, None)


def monthly_row(agg, tnx):
    y, _ = tnx_on(tnx, agg["as_of"])
    return {"date": agg["as_of"], "basis": agg["basis"], "level": agg["level"], "ntm": agg["ntm_eps"],
            "trailing": agg["trailing_eps"], "tnx": y, "dy": agg["div_yield"], "chg30": agg["chg30"],
            "chg90": agg["chg90"], "breadth": agg["breadth"], "coverage": agg["coverage"], "up": agg["up"],
            "down": agg["down"]}


def merge_monthly(old, new):
    if old and max(r["date"] for r in old) > new["date"]:
        raise SystemExit(f"market-model: the universe snapshot ({new['date']}) is older than the Market tab's last row "
                         f"({max(r['date'] for r in old)}); history never goes backwards. Refresh the universe first.")
    return [r for r in old if r["date"] != new["date"]] + [new]


def add_years(years, monthly, gspc, tnx, as_of):
    """(years with every finished calendar year after the last one added, [years added])."""
    out, added = list(years), []
    last = max(y["year"] for y in out if isinstance(y["year"], int))
    for year in range(last + 1, int(as_of[:4])):
        end = f"{year}-12-31"
        px = close_on_or_before(gspc, end)
        if not px or px[0][:4] != str(year):
            raise SystemExit(f"market-model: no ^GSPC close in {year} to close the year with")
        near = [m for m in monthly
                if abs((dt.date.fromisoformat(m["date"]) - dt.date.fromisoformat(end)).days) <= NEAR_DAYS]
        if not near:
            raise SystemExit(f"market-model: {year} ended but there is no snapshot within {NEAR_DAYS} days of Dec 31 "
                             "to read its NTM EPS from; refresh the universe, or add the year by hand")
        m = min(near, key=lambda m: abs((dt.date.fromisoformat(m["date"]) - dt.date.fromisoformat(end)).days))
        y10, d10 = tnx_on(tnx, px[0])
        src = f"{BASIS}; EPS from the {m['date']} snapshot"
        out.append({"year": year, "date": px[0], "price": px[1], "ntm": m["ntm"], "trailing": m["trailing"],
                    "tnx": y10, "source": BASIS,
                    "notes": {"price": f"^GSPC close {px[0]}, the last of {year} (Yahoo, through lib/marketdata)",
                              "ntm": f"{src}: bottom-up S&P 500 NTM EPS in index points",
                              "trailing": f"{src}: bottom-up S&P 500 trailing EPS in index points",
                              "tnx": f"^TNX close {d10} ÷ 100"}})
        added.append(year)
    return out, added


def ytd_row(agg, tnx):
    y10, d10 = tnx_on(tnx, agg["as_of"])
    return {"year": f"{agg['as_of'][:4]} YTD", "date": agg["as_of"], "price": agg["level"], "ntm": agg["ntm_eps"],
            "trailing": agg["trailing_eps"], "tnx": y10, "source": BASIS,
            "notes": {"price": f"^GSPC close on or before {agg['as_of']} (Yahoo)",
                      "ntm": f"{BASIS}: the {agg['as_of']} universe snapshot",
                      "trailing": f"{BASIS}: the {agg['as_of']} universe snapshot", "tnx": f"^TNX close {d10} ÷ 100"}}


def seed_tnx(years, tnx):
    """First run: each seeded year's 10-year yield, the ^TNX close on or before its year-end date."""
    for y in years:
        v, d = tnx_on(tnx, y["date"])
        if v is None:
            raise SystemExit(f"market-model: no ^TNX close on or before {y['date']}")
        y["tnx"] = v
        y.setdefault("notes", {})["tnx"] = f"^TNX close {d} ÷ 100 (Yahoo, through lib/marketdata)"
    return years
