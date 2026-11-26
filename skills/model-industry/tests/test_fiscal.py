import fiscal


def test_calendar_year_uses_most_months():
    # MDT's year ends in April: FY2025 (May 2024 - Apr 2025) is mostly 2024. Comparing it with DXCM's calendar
    # 2025 would put a year-old Medtronic next to this year's DexCom.
    assert fiscal.calendar_year("2025-04-25") == 2024
    assert fiscal.calendar_year("2025-12-31") == 2025
    assert fiscal.calendar_year("2026-01-03") == 2025      # 52/53-week year ending early January
    assert fiscal.calendar_year("2025-02-01") == 2024      # retailer year ending Feb 1
    assert fiscal.calendar_year("2025-06-30") == 2025      # 6/6 tie -> the end year
    assert fiscal.calendar_year("2025-09-27") == 2025


def test_fy_ends_prefers_filings_then_falls_back_to_fiscal_year_end():
    sec = {"fiscalYearEnd": "0425", "filings": [{"fy": 2025, "reportDate": "2025-04-25"},
                                                 {"fy": 2024, "reportDate": "2024-04-26"}]}
    ends = fiscal.fy_ends(sec, [2023, 2024, 2025])
    assert ends == {2023: "2023-04-25", 2024: "2024-04-26", 2025: "2025-04-25"}


def test_the_tools_end_year_labels_for_january_year_ends_map_to_their_true_period_ends():
    # edgar-xbrl-financials labels Jan/Feb year-ends by the calendar year of the period end, whichever way the SEC
    # tag runs: BJ's and Kroger tag the start year (2025 ends Jan 2026 -> label 2026), Walmart the end year
    # (2026 ends Jan 2026 -> label 2026). Mapping the label through the SEC tag shifted BJ's whole series a year.
    bj = {"fiscalYearEnd": "0130", "filings": [{"fy": 2025, "reportDate": "2026-01-31"},
                                                {"fy": 2024, "reportDate": "2025-02-01"}]}
    assert fiscal.jan_feb(bj)
    ends = fiscal.fy_ends(bj, [2025, 2026], engine=True)
    assert ends == {2025: "2025-02-01", 2026: "2026-01-31"}
    assert [fiscal.calendar_year(e) for e in ends.values()] == [2024, 2025]
    assert fiscal.label_of_tag(bj, 2025) == 2026 and fiscal.label_of_tag(bj, 2026) == 2027   # a segment note's "fiscal 2025"
    wmt = {"fiscalYearEnd": "0131", "filings": [{"fy": 2026, "reportDate": "2026-01-31"},
                                                 {"fy": 2025, "reportDate": "2025-01-31"}]}
    assert fiscal.fy_ends(wmt, [2025, 2026], engine=True) == {2025: "2025-01-31", 2026: "2026-01-31"}
    assert fiscal.label_of_tag(wmt, 2026) == 2026 and fiscal.label_of_tag(wmt, 2027) == 2027
    assert fiscal.fy_ends(wmt, [2025, 2026]) == {2025: "2025-01-31", 2026: "2026-01-31"}   # a MOD's own labels


def test_two_10ks_with_the_same_sec_tag_both_find_their_year():
    # Kroger's years ending Feb 2025 and Jan 2026 are both tagged 2025; the tool keeps both (labels 2025 and 2026)
    # and each label finds the 10-K that ended in that year.
    kr = {"fiscalYearEnd": "0130", "filings": [{"fy": 2025, "reportDate": "2026-01-31"},
                                                {"fy": 2025, "reportDate": "2025-02-01"},
                                                {"fy": 2024, "reportDate": "2024-02-03"}]}
    assert fiscal.fy_ends(kr, [2024, 2025, 2026], engine=True) == {2024: "2024-02-03", 2025: "2025-02-01",
                                                                   2026: "2026-01-31"}


def test_december_and_year_boundary_companies_keep_the_tag_and_the_fallback_keeps_the_gap():
    # Grocery Outlet's years end Dec 28 / Jan 2 / Jan 1: the earliest ends in December, so no end-year labels;
    # a BJ's year older than the SEC list (label 2016) ends in Jan 2016.
    go = {"fiscalYearEnd": "0102", "filings": [{"fy": 2021, "reportDate": "2022-01-01"},
                                                {"fy": 2020, "reportDate": "2021-01-02"},
                                                {"fy": 2019, "reportDate": "2019-12-28"}]}
    assert not fiscal.jan_feb(go) and fiscal.fy_ends(go, [2021], engine=True) == {2021: "2022-01-01"}
    assert fiscal.label_of_tag(go, 2021) == 2021
    bj = {"fiscalYearEnd": "0130", "filings": [{"fy": 2019, "reportDate": "2020-02-01"}]}
    assert fiscal.fy_ends(bj, [2016, 2020], engine=True) == {2016: "2016-01-30", 2020: "2020-02-01"}
    none = {"fiscalYearEnd": "0926", "filings": []}
    assert fiscal.fy_ends(none, [2026], engine=True) == {2026: "2026-09-26"}


def test_a_guessed_year_end_snaps_to_the_10k_filed_within_ten_days():
    # Ingles has no SEC fiscal tags, so every year fell back to the fixed month/day (09-26) while its 52/53-week
    # years end 09-27, 09-28...; the gap filler then saw every 10-K as a missing year and rebuilt them all twice.
    sec = {"fiscalYearEnd": "0926", "filings": [{"fy": None, "reportDate": "2025-09-27"},
                                                 {"fy": None, "reportDate": "2024-09-28"}]}
    assert fiscal.fy_ends(sec, [2024, 2025, 2026], engine=True) == {2024: "2024-09-28", 2025: "2025-09-27",
                                                                     2026: "2026-09-26"}
