"""Fiscal years -> calendar years. A fiscal year belongs to the calendar year holding most of its months
(house default). End date minus 15 days handles 52/53-week years ending in the first days of a month.

Year labels. sec/<T>.json lists the 10-Ks with the SEC's own fiscal-year tag (`fy`, the filing's
DocumentFiscalYearFocus) and period end. edgar-xbrl-financials keys its annual figures by that tag, except for a
company whose fiscal years end in January or February: its years are labelled by the calendar year of the period end
(Morningstar's convention), whichever way the issuer's tag runs (Walmart tags the end year, Kroger and BJ's the start
year). fy_ends(engine=True) maps the tool's labels to their period ends; a MOD or research model and a segment note
use the company's own labels (= the SEC tag), so they take engine=False, and label_of_tag() turns a segment note's
year into the tool's label."""
import collections
import datetime as dt


def calendar_year(end_iso):
    d = dt.date.fromisoformat(end_iso) - dt.timedelta(days=15)
    return d.year if d.month >= 6 else d.year - 1


def _known(sec):
    """{SEC fy tag: latest period end} from the 10-K list (the SEC sometimes tags two 10-Ks alike: Kroger's years
    ending Feb 2025 and Jan 2026 are both 2025; the later end is the one the tag names here)."""
    out = {}
    for f in sec.get("filings", []):
        if f.get("fy") and f.get("reportDate"):
            out[f["fy"]] = max(out.get(f["fy"], ""), f["reportDate"])
    return out


def jan_feb(sec):
    """True when the tool labels this company by end-date year: its earliest known year ends in January or February
    (the tool's own test, fiscalProfile)."""
    known = _known(sec)
    month = int(known[min(known)][5:7]) if known else int((sec.get("fiscalYearEnd") or "1231")[:2])
    return month in (1, 2)


def label_of_tag(sec, tag):
    """The tool's year label for the company's own fiscal year `tag` (a segment note's column header)."""
    if not jan_feb(sec):
        return tag
    known = _known(sec)
    if tag in known:
        return int(known[tag][:4])
    gaps = collections.Counter(int(e[:4]) - fy for fy, e in known.items())
    return tag + (gaps.most_common(1)[0][0] if gaps else 1)


def fy_ends(sec, fys, engine=False):
    """{fy: period end} for the fiscal years wanted (engine=True: fys are edgar-xbrl-financials labels). A year with
    no 10-K in the list (older than the SEC listing, or a missing fiscal tag) uses the fiscal-year-end month/day;
    a guessed 52/53-week end snaps to the 10-K filed within 10 days of it."""
    known = _known(sec)
    mmdd = sec.get("fiscalYearEnd") or "1231"
    dates = sorted({f["reportDate"] for f in sec.get("filings", []) if f.get("reportDate")})
    by_year = engine and jan_feb(sec)
    out = {}
    for fy in fys:
        if by_year:
            same = [d for d in dates if d[:4] == str(fy)]
            end = max(same) if same else f"{fy}-{mmdd[:2]}-{mmdd[2:]}"
        else:
            end = known.get(fy) or f"{fy}-{mmdd[:2]}-{mmdd[2:]}"
        if end not in dates and dates:
            d0 = dt.date.fromisoformat(end)
            near = min(dates, key=lambda x: abs((dt.date.fromisoformat(x) - d0).days))
            if abs((dt.date.fromisoformat(near) - d0).days) <= 10:
                end = near
        out[fy] = end
    return out
