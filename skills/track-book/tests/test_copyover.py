"""The copy-over is the only step that writes the user's workbook: it refuses while Excel has it open or when it
changed since the build started, and the archive of departed names is written only after the copy succeeded."""
import hashlib
import json
import os

import pytest

import copyover


def _files(tmp_path):
    wb, built = tmp_path / "_book.xlsx", tmp_path / "out.xlsx"
    wb.write_bytes(b"old")
    built.write_bytes(b"new")
    return str(wb), str(built), hashlib.sha256(b"old").hexdigest()


def _pending(tmp_path):
    p = tmp_path / "pending.json"
    json.dump({"leaving": {"OLD": {"conviction": "A", "notes": "", "left": "2026-12-01"}}, "restored": []}, open(p, "w"))
    return str(p), str(tmp_path / "_book" / "archive.json")


def test_refuses_while_excel_has_it_open(tmp_path):
    wb, built, sha = _files(tmp_path)
    (tmp_path / "~$_book.xlsx").write_text("lock")
    pend, to = _pending(tmp_path)
    with pytest.raises(SystemExit, match="Excel has the workbook open"):
        copyover.run(wb, built, sha, pend, to)
    assert open(wb, "rb").read() == b"old" and not os.path.exists(to)


def test_refuses_when_the_workbook_changed_since_the_build(tmp_path):
    wb, built, _ = _files(tmp_path)
    pend, to = _pending(tmp_path)
    with pytest.raises(SystemExit, match="changed since the build started"):
        copyover.run(wb, built, hashlib.sha256(b"other").hexdigest(), pend, to)
    assert open(wb, "rb").read() == b"old" and not os.path.exists(to)


def test_copies_then_archives(tmp_path):
    wb, built, sha = _files(tmp_path)
    pend, to = _pending(tmp_path)
    copyover.run(wb, built, sha, pend, to)
    assert open(wb, "rb").read() == b"new" and list(json.load(open(to))) == ["OLD"]
