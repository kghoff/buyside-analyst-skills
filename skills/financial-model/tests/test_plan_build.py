"""/financial-model never stops on a filing it could not read: it builds the most recent run of years that did
parse and names the rest. build.py itself stops on the first gap, so the years to ask it for are worked out here."""
from plan_build import plan


def year(yy):
    return {f"Q{q} {yy:02d}": {} for q in (1, 2, 3)} | {f"FY {yy:02d}": {}}


def test_ten_clean_years_build_in_full():
    per = {}
    for yy in range(16, 26): per |= year(yy)
    assert plan({"periods": per}) == {"years": 10, "last_fy": 2025, "stopped_at": [], "stopped_unread": [],
                                      "unread_recent": [], "untied": {}, "unread": {}}


def test_a_filing_that_could_not_be_read_ends_the_run_of_years():
    per = {}
    for yy in range(16, 26): per |= year(yy)
    del per["Q2 21"]                                        # extract could not find its statements
    unread = {"Q2 21": ["could not find statements"]}
    # FY22-FY25 build; FY21 and earlier do not, and the report can say it is because a filing could not be read
    assert plan({"periods": per, "unread": unread}) == {"years": 4, "last_fy": 2025, "stopped_at": ["Q2 21"],
                                                        "stopped_unread": ["Q2 21"], "unread_recent": [], "untied": {}, "unread": unread}


def test_untied_periods_inside_the_built_years_are_listed_and_older_ones_are_not():
    per = {}
    for yy in range(20, 26): per |= year(yy)
    p = plan({"periods": per, "untied": {"Q1 24": ["x"], "Q1 12": ["y"]}})
    assert p["years"] == 6 and p["untied"] == {"Q1 24": ["x"]}


def test_an_unread_newest_10k_is_named_because_the_model_ends_a_year_early():
    # The run of years is counted back from the newest 10-K that was read. When the newest one filed could not be
    # read, the plan otherwise looks like a clean full run and the user is never told the latest year is missing.
    per = {}
    for yy in range(16, 26): per |= year(yy)
    per |= {f"Q{q} 26": {} for q in (1, 2, 3)}              # FY26's quarters were read; its 10-K was not
    p = plan({"periods": per, "unread": {"FY 26": ["could not find statements"]}})
    assert p["last_fy"] == 2025 and p["years"] == 10
    assert p["unread_recent"] == ["FY 26"]
    assert p["stopped_at"] == [] and p["stopped_unread"] == []


def test_an_unread_quarter_of_the_current_year_is_named_and_an_older_one_is_not():
    # build.py lays out the current year from whichever quarters were read, so a hole there must reach the report
    per = {}
    for yy in range(16, 26): per |= year(yy)
    per |= {"Q1 26": {}, "Q3 26": {}}
    p = plan({"periods": per, "unread": {"Q2 26": ["a"], "Q2 12": ["b"]}})
    assert p["unread_recent"] == ["Q2 26"]


def test_a_young_company_builds_the_years_it_has():
    # The year before its first filing was never filed, not unread: stopped_unread is how the report tells the two
    # apart ("left out because a filing could not be read" would be false here).
    per = year(24) | year(25)
    assert plan({"periods": per}) == {"years": 2, "last_fy": 2025, "stopped_at": ["Q1 23", "Q2 23", "Q3 23", "FY 23"],
                                      "stopped_unread": [], "unread_recent": [], "untied": {}, "unread": {}}


def test_a_year_missing_one_unread_filing_and_one_never_collected_names_only_the_unread_one():
    per = year(24) | year(25) | {"Q1 23": {}, "FY 23": {}}
    p = plan({"periods": per, "unread": {"Q3 23": ["could not find statements"]}})
    assert p["stopped_at"] == ["Q2 23", "Q3 23"] and p["stopped_unread"] == ["Q3 23"]


def test_nothing_readable_builds_nothing():
    unread = {"FY 25": ["could not find statements"]}
    assert plan({"periods": {}, "unread": unread}) == {"years": 0, "last_fy": None, "stopped_at": [], "stopped_unread": [],
                                                       "unread_recent": [], "untied": {}, "unread": unread}
