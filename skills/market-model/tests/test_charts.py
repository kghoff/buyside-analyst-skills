"""Each chart is valid DrawingML that Excel and LibreOffice draw: the options this skill adds (a date axis for the
monthly history, text categories for the YTD label, a log scale for the level vs EPS chart, an XY curve for the
WACC grid) must appear in the XML exactly where the schema wants them."""
import re
import xml.dom.minidom

import charts

CAT = ("'Market'!$A$117:$A$118", [46000, 46031])
S = [{"name": "NTM P/E", "ref": "'Market'!$F$117:$F$118", "vals": [20.0, 21.0], "color": "1F4E79"}]


def ok(x):
    xml.dom.minidom.parseString(x.encode())
    return x


def test_date_axis():
    x = ok(charts.chart("P/E", CAT, [{"type": "line", "series": S}], {"fmt": '0"x"'}, date_axis=True))
    assert re.search(r"<c:dateAx>.*<c:baseTimeUnit val=\"days\"/>", x)
    assert "<c:catAx>" not in x                                   # no secondary axis asked for: no category axis
    assert '<c:formatCode>yyyy-mm-dd</c:formatCode>' in x         # the dates' cache carries a date format
    assert '<c:majorUnit val="5"/><c:majorTimeUnit val="years"/>' in x


def test_monthly_date_axis():
    """The revisions chart starts with a month or two of rows: a 5-year label step would squeeze them to one edge."""
    x = ok(charts.chart("Rev", CAT, [{"type": "line", "series": S}], {"fmt": "0%"}, date_axis=True,
                        date_unit=(1, "months")))
    assert '<c:majorUnit val="1"/><c:majorTimeUnit val="months"/>' in x and 'formatCode="mmm yyyy"' in x
    assert '<c:baseTimeUnit val="months"/>' in x                  # month-end snapshots sit one month apart


def test_text_categories_and_log_scale():
    x = ok(charts.chart("Bars", ("'E'!$A$34:$A$35", ["2025", "2026 YTD"]),
                        [{"type": "bar", "series": [{**S[0], "ref": "'E'!$N$34:$N$35"}]}], {"fmt": "0.00", "log": True},
                        cat_text=True))
    assert "<c:strRef>" in x and "<c:v>2026 YTD</c:v>" in x
    assert '<c:scaling><c:logBase val="10"/><c:orientation val="minMax"/>' in x


def test_default_chart_unchanged_from_model_industry():
    """Without the new options the chart is model-industry's: numeric categories, a category axis, no log."""
    x = ok(charts.chart("Plain", CAT, [{"type": "line", "series": S}], {"fmt": "0"}))
    assert "<c:catAx>" in x and "<c:dateAx>" not in x and "logBase" not in x and "<c:numRef>" in x


def test_xy_curve_and_point():
    x = ok(charts.xy("P/E vs WACC", [
        {"name": "Median company", "x": ("'Market'!$A$72:$A$73", [0.04, 0.0425]), "y": ("'Market'!$C$72:$C$73", [31.0, 28.0]),
         "color": "1F4E79", "line": True, "marker": False},
        {"name": "Today", "x": ("'Market'!$B$14", [0.07]), "y": ("'Market'!$B$9", [22.0]), "color": "C00000",
         "line": False, "marker": True}], "0.0%", '0"x"'))
    assert x.count("<c:ser>") == 2 and "<c:scatterChart>" in x
