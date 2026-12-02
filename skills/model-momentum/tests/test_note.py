"""The note is what the user reads when there is no model yet: it must carry the verdict and every cross-check flag
(a flag the user never sees is the worst outcome), and its contents table must follow the cover (house rule)."""
import json
import os

import build
import note
from conftest import fake_node


def test_the_note_carries_the_quadrant_every_flag_and_the_contents_after_the_cover(fixture, tmp_path):
    work = str(tmp_path / "w")
    build.build(None, work, "AAA", None, str(tmp_path / "rd"), run=fake_node(fixture))
    p = os.path.join(work, "momentum.json")
    R = json.load(open(p))
    R["stage"]["flags"] = ["Flag one. Rerun /model-short.", "Flag two. Rerun /write-pitch."]
    json.dump(R, open(p, "w"))
    md = note.write_md(work, "AAA", str(tmp_path / "AAA" / "Momentum"), "2026-11-29")
    assert md.replace(os.sep, "/").endswith("AAA/Momentum/AAA_momentum_2026-11-29.md")   # a native path ("\" on Windows)
    text = open(md).read()
    assert "**confirmed**" in text and "short **confirmed**" in text
    for f in R["stage"]["flags"]:
        assert f in text
    lines = [x for x in text.splitlines() if x.strip()]
    assert lines[0].startswith('<div class="cover">') and lines[1] == "**Contents**"
    assert lines[2:2 + len(note.SECTIONS)] == [f"{i + 1}. {s}" for i, s in enumerate(note.SECTIONS)]
    assert all(f"## {s} " in text for s in note.SECTIONS), "every section the contents names is in the note"
    assert "**unanswered**" in text, "an empty decoupling box is said, not skipped"
