"""safe_save.py is a shared helper kept as copies (house rule). model-historicals holds the master; every other copy is
the master plus one "Copied from" line. A copy that drifts saves the user's model differently from the others: the
<dimension> fix lived only in model-forecast's copy for 10 days (2026-11-18 to 11-28), so a row move made by any other
skill could shrink the sheet's stored size and hide rows from later skills."""
import glob
import os

ROOT = os.path.join(os.path.dirname(__file__), "..")
MASTER = os.path.join(ROOT, "skills", "model-historicals", "scripts", "safe_save.py")
HEADER = "# Copied from skills/model-historicals/scripts/safe_save.py (shared helper; keep in sync).\n"


def test_every_safe_save_copy_matches_the_master():
    master = open(MASTER).read()
    copies = [p for p in glob.glob(os.path.join(ROOT, "skills", "*", "scripts", "safe_save.py"))
              if os.path.realpath(p) != os.path.realpath(MASTER)]
    assert len(copies) >= 3, copies
    drifted = [os.path.relpath(p, ROOT) for p in copies if open(p).read() != HEADER + master]
    assert drifted == [], f"out of sync with {os.path.relpath(MASTER, ROOT)}: {drifted}"
