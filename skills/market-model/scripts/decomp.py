"""The S&P 500's yearly move split into earnings and multiple, on FE's definitions (the FE workbook's S&P DECOMP
methodology): price = NTM EPS × P/E, so Δln price = Δln EPS + Δln P/E exactly (dividends set aside). Python mirror of
the Earnings vs Multiple tab's formulas (their expected values). rows = [{year, price, ntm, ...}]: row 0 is the base;
year is an int for a full calendar year, "<year> YTD" for the year to date (never in a period)."""
import math
import statistics


def derive(rows, threshold):
    out = []
    for i, x in enumerate(rows):
        d = {"pe": x["price"] / x["ntm"]}
        if i:
            p, pp = rows[i - 1], out[i - 1]
            d["price_pct"] = x["price"] / p["price"] - 1
            d["eps_pct"] = x["ntm"] / p["ntm"] - 1
            d["pe_pct"] = d["pe"] / pp["pe"] - 1
            d["cross"] = d["eps_pct"] * d["pe_pct"]
            d["dlp"] = math.log(x["price"] / p["price"])
            d["dle"] = math.log(x["ntm"] / p["ntm"])
            d["dlm"] = math.log(d["pe"] / pp["pe"])
            d["share"] = "n.m." if abs(d["price_pct"]) < threshold else d["dlm"] / d["dlp"]
            d["abs_e"], d["abs_m"] = abs(d["dle"]), abs(d["dlm"])
            tot = d["abs_e"] + d["abs_m"]
            d["gross"] = "n.m." if tot == 0 else d["abs_m"] / tot
            d["e_share"] = "n.m." if tot == 0 else d["abs_e"] / tot
            d["larger"] = "Multiple" if d["abs_m"] > d["abs_e"] else "Earnings"
            d["direction"] = "Offsetting" if d["dle"] * d["dlm"] < 0 else "Same direction"
            d["sq"], d["mp"] = d["dlp"] ** 2, d["dlm"] * d["dlp"]
            d["mlarger"] = 1 if d["abs_m"] > d["abs_e"] else 0
            d["offset"] = 1 if d["dle"] * d["dlm"] < 0 else 0
            for k, s in (("cum_p", "dlp"), ("cum_e", "dle"), ("cum_m", "dlm")):
                d[k] = pp.get(k, 0.0) + d[s]
            for n, k in ((5, "roll5"), (10, "roll10")):
                if i >= n:
                    win = out[i - n + 1:i] + [d]
                    d[k] = sum(w["dlm"] for w in win) / sum(w["dlp"] for w in win)
        out.append(d)
    return out


def summary(rows, der, start, end):
    """One period's summary (the tab's SUMMARY block), FE's rows 13-29."""
    idx = {x["year"]: i for i, x in enumerate(rows) if isinstance(x["year"], int)}
    sel = [i for i, x in enumerate(rows) if i and isinstance(x["year"], int) and start <= x["year"] <= end]
    n = len(sel)

    def s(k):
        return sum(der[i][k] for i in sel)

    a, b = idx[start - 1], idx[end]
    sp, se, sm = s("dlp"), s("dle"), s("dlm")
    shares = [der[i]["share"] for i in sel if der[i]["share"] != "n.m."]
    return {"years": n, "price_cagr": (rows[b]["price"] / rows[a]["price"]) ** (1 / (end - start + 1)) - 1,
            "eps_cagr": (rows[b]["ntm"] / rows[a]["ntm"]) ** (1 / (end - start + 1)) - 1,
            "pe_start": der[a]["pe"], "pe_end": der[b]["pe"], "cum_p": sp, "cum_e": se, "cum_m": sm,
            "share_cum": sm / sp, "median_share": statistics.median(shares),
            "gross": s("abs_m") / (s("abs_e") + s("abs_m")),
            "var_share": (s("mp") - sm * sp / n) / (s("sq") - sp ** 2 / n),
            "larger": s("mlarger"), "larger_pct": s("mlarger") / n, "offset": s("offset"),
            "moves_e": s("abs_e"), "moves_m": s("abs_m")}
