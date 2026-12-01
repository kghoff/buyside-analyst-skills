"""_book.xlsx is the user's workbook: a refresh replaces only its own tabs and every other part, a tab the user added
included, must come out byte-identical (house rule: never save the user's workbook through openpyxl)."""
import zipfile

import openpyxl

import book
from tabkit import W, sheet_part


def test_only_our_tabs_change(tmp_path):
    src, dst = str(tmp_path / "_book.xlsx"), str(tmp_path / "out.xlsx")
    book.create(src)
    wb = openpyxl.load_workbook(src)
    wb.create_sheet("My scratch")["A1"] = "mine"
    wb.save(src)                                   # the test builds its own fixture file; never the user's
    st = book.styles(src)
    w = W(st)
    w.text("A1", "hello")
    book.write(src, dst, {"Book": (w, [])})
    a, b = zipfile.ZipFile(src), zipfile.ZipFile(dst)
    assert book.sheet_names(dst)[:2] == ["README", "Book"] and "My scratch" in book.sheet_names(dst)
    scratch = sheet_part(src, "My scratch")                # found by its tab name, in both files
    assert sheet_part(dst, "My scratch") == scratch
    assert a.read(scratch) == b.read(scratch)


def test_write_deletes_its_output_when_another_part_changed(tmp_path, monkeypatch):
    # the user's tab must come out byte-identical; a build that touched it is never left lying around to copy over
    src, dst = str(tmp_path / "_book.xlsx"), str(tmp_path / "out.xlsx")
    book.create(src)
    wb = openpyxl.load_workbook(src)
    wb.create_sheet("My scratch")["A1"] = "mine"
    wb.save(src)
    scratch = sheet_part(src, "My scratch")
    real = book._put_tab

    def meddle(pkg, name, sh, charts):
        real(pkg, name, sh, charts)
        pkg.put(scratch, pkg.text(scratch).replace("mine", "oops") if "mine" in pkg.text(scratch) else "<x/>")
    monkeypatch.setattr(book, "_put_tab", meddle)
    w = W(book.styles(src))
    w.text("A1", "hello")
    import pytest
    with pytest.raises(SystemExit, match="changed parts it must not touch"):
        book.write(src, dst, {"Book": (w, [])})
    assert not __import__("os").path.exists(dst)


def test_order_keeps_a_tab_the_user_moved():
    before = ["README", "History", "My notes", "Book", "Pipeline", "Coverage"]
    got = book.order(before, ["Book", "Pipeline", "Coverage", "Exposure", "History"])
    assert got[:6] == ["README", "History", "My notes", "Book", "Pipeline", "Coverage"]
    assert got.index("Exposure") == got.index("Coverage") + 1
