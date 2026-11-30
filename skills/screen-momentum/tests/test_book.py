"""The dedicated workbook is the user's once it exists: only our four tabs change, each stays where it was, a tab the
user added is byte-identical, and the yellow Notes and the Tracker's history survive a rerun. Every file here is a
temp file the test made; never a user's workbook."""
import os
import shutil
import zipfile

import openpyxl
import pytest

import book
from tabkit import W
from xlsx import Package


def tabs(path, notes=None, tracker_cols=()):
    """Minimal stand-ins for the four tabs: Screen with a Code / Notes header and two groups, the others a title.
    tracker_cols = [(date, {code: (quadrant, pe)})] written as the Tracker's dated columns."""
    st = book.styles(path)
    out = {n: W(st) for n in book.TABS}
    for n, w in out.items():
        w.text("A1", n, b=True)
    s = out["Screen"]
    s.text("A3", "Code")
    s.text("B3", "Name")
    s.text("C3", "Notes")
    s.text("A4", "CONFIRMED (2)", b=True)
    for r, code in ((5, "10101010"), (6, "20101010")):
        s.text(f"A{r}", code)
        s.typed(f"B{r}", 1.5, "0.0", "universe snapshot; screen-momentum")
        s.input_(f"C{r}", f"notes:{code}", (notes or {}).get(code, ""), "General", "your note")
    t = out["Tracker"]
    for j, h in enumerate(("Code", "Name", "Level", "Notes")):
        t.text(f"{'ABCD'[j]}3", h)
    codes = sorted({c for _, x in tracker_cols for c in x})
    for i, code in enumerate(codes):
        t.text(f"A{4 + i}", code)
        t.text(f"B{4 + i}", f"Sub {code}")
        t.text(f"C{4 + i}", "sub-industry")
    for k, (d, x) in enumerate(tracker_cols):
        qc, pc = "EFGH"[k], "IJKL"[k]
        t.text(f"{qc}3", book.Q_HEAD.format(d))
        t.text(f"{pc}3", book.PE_HEAD.format(d))
        for i, code in enumerate(codes):
            if code in x:
                t.text(f"{qc}{4 + i}", x[code][0])
                t.typed(f"{pc}{4 + i}", x[code][1], "0.0", "snapshot")
    return out


def first_run(tmp_path, **kw):
    P = str(tmp_path / "_momentum.xlsx")
    book.create(P)
    out = str(tmp_path / "out1.xlsx")
    book.write(P, out, tabs(P, **kw))
    shutil.copy(out, P)                        # copyover's job in the build
    return P


def names(path):
    return [s[0] for s in Package(path).sheets()]


def test_first_run_creates_readme_and_the_four_tabs(tmp_path):
    # the first run makes the workbook: README first, then our four tabs in the spec's order
    P = first_run(tmp_path)
    assert names(P) == ["README", *book.TABS]
    with pytest.raises(SystemExit):
        book.create(P)                         # never over a workbook that exists: it is the user's


def test_user_tab_byte_identical_and_positions_kept(tmp_path):
    # the user adds a tab between ours (Excel rewrites the file); a rerun replaces only our tabs and puts each back
    P = first_run(tmp_path)
    wb = openpyxl.load_workbook(P)
    ws = wb.create_sheet("My notes", 2)
    ws["A1"] = "my own work"
    wb.move_sheet("README", offset=4)          # and moves README to the end
    wb.save(P)
    before = names(P)
    part = {s[0]: s[3] for s in Package(P).sheets()}["My notes"]
    out = str(tmp_path / "out2.xlsx")
    book.write(P, out, tabs(P))
    assert names(out) == before
    after = {s[0]: s[3] for s in Package(out).sheets()}["My notes"]
    assert zipfile.ZipFile(P).read(part) == zipfile.ZipFile(out).read(after)
    # every part that is not ours (or the workbook's own index parts) is byte-identical
    assert not book.changed_parts(P, out, book.tab_parts(P) | book.tab_parts(out))


def test_notes_come_back_and_are_written_again(tmp_path):
    # a note the user typed in Screen is theirs: read back by GICS code and written on the rerun
    P = first_run(tmp_path)
    wb = openpyxl.load_workbook(P)
    wb["Screen"]["C6"] = "watch the March print"
    wb.save(P)
    state = book.read_state(P)
    assert state["notes"] == {"20101010": "watch the March print"}
    out = str(tmp_path / "out2.xlsx")
    book.write(P, out, tabs(P, notes=state["notes"]))
    assert book.read_state(out)["notes"] == {"20101010": "watch the March print"}


def test_tracker_found_by_header_text(tmp_path):
    # the Tracker's columns are read by their headers, so a user who inserts a column does not scramble the history
    P = first_run(tmp_path, tracker_cols=[("2026-10-30", {"10101010": ("early", 18.0)}),
                                          ("2026-11-27", {"10101010": ("confirmed", 19.5), "20101010": ("off menu", 12.0)})])
    wb = openpyxl.load_workbook(P)
    wb["Tracker"].insert_cols(2)
    wb.save(P)
    T = book.read_state(P)["tracker"]
    assert T["dates"] == ["2026-10-30", "2026-11-27"]
    assert T["quadrant"]["10101010"] == {"2026-10-30": "early", "2026-11-27": "confirmed"}
    assert T["pe"]["20101010"] == {"2026-11-27": 12.0} and T["levels"]["10101010"] == "sub-industry"


def test_tracker_new_date_adds_same_date_replaces():
    # one column per universe snapshot: a new snapshot adds one; a rerun on the same snapshot replaces its values
    T = {"dates": ["2026-10-30"], "quadrant": {"A": {"2026-10-30": "early"}}, "pe": {"A": {"2026-10-30": 18.0}},
         "names": {"A": "Sub A"}, "levels": {"A": "sub-industry"}}
    T2 = book.merge_tracker(T, {"A": {"quadrant": "confirmed", "pe": 19.0}, "B": {"quadrant": "off menu", "pe": None,
                                                                                 "name": "Sub B", "level": "sub-industry"}},
                            "2026-11-27")
    assert T2["dates"] == ["2026-10-30", "2026-11-27"]
    assert T2["quadrant"]["A"] == {"2026-10-30": "early", "2026-11-27": "confirmed"} and "B" not in T2["pe"]
    T3 = book.merge_tracker(T2, {"A": {"quadrant": "peak on peak", "pe": 20.0}}, "2026-11-27")
    assert T3["dates"] == ["2026-10-30", "2026-11-27"]
    assert T3["quadrant"]["A"]["2026-11-27"] == "peak on peak" and T3["pe"]["A"]["2026-11-27"] == 20.0
    assert "2026-11-27" not in T3["quadrant"]["B"]       # not measured on the rerun: that date's value goes
    assert T3["names"]["B"] == "Sub B"


def test_write_refuses_to_overwrite_its_source(tmp_path):
    P = first_run(tmp_path)
    with pytest.raises(SystemExit):
        book.write(P, P, tabs(P))
    assert os.path.exists(P)
