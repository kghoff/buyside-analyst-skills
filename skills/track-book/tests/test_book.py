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
