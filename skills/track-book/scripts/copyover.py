# Copied from skills/market-model/scripts/copyover.py (shared helper; keep in sync).
"""(Changes: track-book messages; no --publish: this skill publishes nothing beside the workbook; --archive / --to
apply the build's pending archive (keep.apply_archive) only after the copy succeeded.)
Copy the verified build over the workbook only if it is unchanged since the build started (its shasum) and Excel does
not have it open. No backup copy is kept. Then the departed names' cells go into the archive.

usage: python3 copyover.py --workbook <research_dir>/_book.xlsx --built W/out.xlsx --sha SHA256
                           --archive W/archive_pending.json --to <research_dir>/_book/archive.json"""
import argparse
import hashlib
import os
import shutil

import keep


def sha256(path):
    return hashlib.sha256(open(path, "rb").read()).hexdigest()


def run(workbook, built, sha, archive=None, to=None):
    lock = os.path.join(os.path.dirname(workbook), "~$" + os.path.basename(workbook))
    if os.path.exists(lock):
        raise SystemExit("track-book: Excel has the workbook open. Close it, then rerun this step.")
    if sha256(workbook) != sha:
        raise SystemExit("track-book: the workbook changed since the build started (it was saved). Nothing was "
                         "copied; rerun /track-book.")
    shutil.copyfile(built, workbook)
    if archive:                                       # only now: the workbook no longer holds the departed names
        keep.apply_archive(archive, to)


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[3])
    for k in ("--workbook", "--built", "--sha", "--archive", "--to"):
        ap.add_argument(k, required=True)
    a = ap.parse_args()
    run(a.workbook, a.built, a.sha, a.archive, a.to)
    print("copied")


if __name__ == "__main__":
    main()
