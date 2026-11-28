"""Segment-change detection. A missed change means 10 years of segment KPIs built on two different bases with no
warning, so the skill's stop-and-ask never fires. These are real 10-K phrasings."""
from diagnose import segments_in, segment_change

# Nike: never states a count, lists the segments by name. FY17 (old six, and the announced new four), FY18 (new four)
NKE_17 = ("For fiscal 2017, our reportable operating segments for the NIKE Brand are: North America, Western Europe, "
          "Central & Eastern Europe, Greater China, Japan and Emerging Markets. As a result of this organizational realignment, "
          "beginning in fiscal 2018, the Company's reportable operating segments for the NIKE Brand will be: North America; "
          "Europe, Middle East and Africa; Greater China; and Asia Pacific and Latin America. "
          "Converse is, and will continue to be, a reportable segment.")
NKE_18 = ("The Company's reportable operating segments for the NIKE Brand are: North America; Europe, Middle East & Africa (EMEA); "
          "Greater China; and Asia Pacific & Latin America (APLA), and include results for the NIKE, Jordan and Hurley brands. "
          "Converse is also a reportable segment.")
NKE_23 = ("The Company's reportable operating segments for the NIKE Brand are: North America; Europe, Middle East & Africa (\"EMEA\"); "
          "Greater China; and Asia Pacific & Latin America (\"APLA\"), and include results for the NIKE and Jordan brands.")


def test_named_segment_lists_are_read_and_a_renamed_set_is_a_change():
    _, lists17, _ = segments_in(NKE_17)
    _, lists18, _ = segments_in(NKE_18)
    assert len(lists18) == 1 and len(next(iter(lists18))) == 4
    assert any(len(l) == 6 for l in lists17)            # the old six geographies
    assert segment_change([(17, [], lists17), (18, [], lists18)])


def test_wording_noise_in_the_same_segments_is_not_a_change():
    # (EMEA) vs ("EMEA") vs none, '&' vs 'and': the same four segments every year
    _, a, _ = segments_in(NKE_18)
    _, b, _ = segments_in(NKE_23)
    assert a == b and not segment_change([(18, [], a), (19, [], a), (23, [], b)])


def test_stated_counts_still_work():
    # MDT-style: the count changes, no names listed
    n1, _, _ = segments_in("We operate in four reportable segments.")
    n2, _, _ = segments_in("We operate in three reportable segments.")
    assert n1 == ["four"] and n2 == ["three"]
    assert segment_change([(20, n1, set()), (21, n2, set())])
    assert not segment_change([(20, n1, set()), (21, n1, set())])


def test_count_with_named_list_and_us_abbreviation():
    n, lists, _ = segments_in("We have two reportable segments: U.S. and International. Each is managed separately.")
    assert n == ["two"] and lists == {frozenset({"us", "international"})}


def test_no_segment_language_is_not_a_change():
    assert not segment_change([(20, [], set()), (21, [], set())])


def test_colon_phrases_that_are_not_segment_lists_are_ignored():
    # Nike: these change wording every year; read as segment lists they would flag a change every year
    for s in ("Converse is a reportable segment and operates in one industry: the design, marketing, licensing and selling of casual sneakers, apparel and accessories.",
              "OPERATING SEGMENTS: Fiscal 2019 compared to fiscal 2018 on a currency-neutral basis, NIKE, Inc. revenues rose."):
        assert segments_in(s)[1] == set(), s
