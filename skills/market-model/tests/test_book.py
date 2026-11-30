"""_market.xlsx is shared: market-model replaces only the tabs it is given, every other part (the momentum tabs, the
user's tabs, Market DCF when not given) stays byte-identical, and new tabs land after the README. Every file here is
a temp file the test made; never a user's workbook."""
import os
import shutil
import tempfile
import zipfile

import charts
import book
from tabkit import W


def fresh_styles():
    """Styles of a new empty workbook (for the layout tests)."""
    p = os.path.join(tempfile.mkdtemp(), "s.xlsx")
    book.create(p)
    return book.styles(p)


def tabs(path, names, with_chart=False):
    st = book.styles(path)
    out = {}
    for n in names:
        w = W(st)
        w.text("A1", n, b=True)
        w.typed("B2", 1.5, "0.0", "a test number")
        ch = [(charts.chart(n, (f"'{n}'!$B$2", [1]), [{"type": "line", "series": [
            {"name": "x", "ref": f"'{n}'!$B$2", "vals": [1.5], "color": "000000"}]}], {"fmt": "0"}), 3, 3, 8, 12)]
        out[n] = (w, ch if with_chart else [])
    return out


def test_first_write_order_and_identity(tmp_path):
    P = str(tmp_path / "_market.xlsx")
    book.create(P)
    out = str(tmp_path / "out.xlsx")
    book.write(P, out, tabs(P, book.TABS, with_chart=True))
    assert book.sheet_names(out) == ["README", "Market", "Market DCF", "Earnings vs Multiple"]
    names = zipfile.ZipFile(out).namelist()
    assert sum(n.startswith("xl/charts/chart") for n in names) == 3


def test_rewrite_leaves_market_dcf_and_other_tabs_alone(tmp_path):
    P = str(tmp_path / "_market.xlsx")
    book.create(P)
    out = str(tmp_path / "o1.xlsx")
    book.write(P, out, tabs(P, book.TABS, with_chart=True))
    shutil.copy(out, P)
    before = {n: zipfile.ZipFile(P).read(n) for n in zipfile.ZipFile(P).namelist()}
    dcf_parts = book.tab_parts(P, ["Market DCF"])
    assert any(p.startswith("xl/charts/") for p in dcf_parts)       # the chart is followed, so it is protected
    out2 = str(tmp_path / "o2.xlsx")
    book.write(P, out2, tabs(P, ["Market", "Earnings vs Multiple"], with_chart=True))
    after = zipfile.ZipFile(out2)
    for p in dcf_parts:
        assert after.read(p) == before[p], p
    assert book.sheet_names(out2) == ["README", "Market", "Market DCF", "Earnings vs Multiple"]


def test_a_tab_the_user_moved_stays_put():
    assert book.order(["README", "Screen", "Earnings vs Multiple", "Market"], ["Market", "Earnings vs Multiple"]) == \
        ["README", "Screen", "Earnings vs Multiple", "Market"]
    assert book.order(["README", "Screen"], list(book.TABS)) == \
        ["README", "Market", "Market DCF", "Earnings vs Multiple", "Screen"]


def test_never_writes_over_its_source(tmp_path):
    import pytest
    P = str(tmp_path / "_market.xlsx")
    book.create(P)
    with pytest.raises(SystemExit):
        book.write(P, P, tabs(P, ["Market"]))
