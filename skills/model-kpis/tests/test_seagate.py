"""Reconciliation shapes first met at Seagate (STX). Its table starts from 'GAAP Income From Operations'. The model's
row is 'Operating Income', and the reader looked the start up under the table's own words, so it found no model figure
to check the column against."""
from ng_extract import with_aliases, metric_of


def test_income_from_operations_is_checked_against_the_models_operating_income():
    # STX: 72 bridges came back with no model check at all. Its quarterly releases put the PRIOR quarter in the second
    # column, which the reader takes for the year-ago quarter: without the check, Q1 2019's bridge (332 -> 312) was also
    # filed as Q4 2019's. With the model's operating income to compare with, the misplaced column is thrown out.
    gaap = with_aliases({"gross profit": 13, "operating income": 57, "net income": 76}, {57: "Operating Income"})
    assert gaap[metric_of("GAAP Income (Loss) From Operations")] == 57
    assert gaap[metric_of("GAAP Operating Income")] == 57


def test_an_alias_never_replaces_a_row_the_model_names_itself():
    assert with_aliases({"operating income": 57, "income from operations": 60}, {57: "Operating Income"})["income from operations"] == 60
    assert "income from operations" not in with_aliases({"net income": 76}, {})


def test_the_alias_needs_the_models_own_operating_income_row():
    # the guard (NOW): in a hand-built model '^operating income' finds 'Operating income after stock pay', a row the
    # analyst added. A GAAP start must not be checked against that, so those bridges keep having no model check.
    assert "income from operations" not in with_aliases({"operating income": 216}, {216: "Operating income after stock pay"})
    assert with_aliases({"operating income": 52}, {52: "Operating Income:"})["income from operations"] == 52
