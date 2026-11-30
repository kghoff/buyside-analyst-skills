# Copied from skills/model-momentum/scripts/copyover.py (shared helper; keep in sync).
"""(Changes: market-momentum messages; the dedicated workbook, not a model; no run files to promote.) Copy the
verified build over the workbook only if it is unchanged since the build started (its shasum) and Excel does not
have it open. No backup copy is kept.

usage: python3 copyover.py --workbook <research_dir>/_momentum.xlsx --built W/out.xlsx --sha SHA256"""
import argparse
import hashlib
import os
import shutil


def sha256(path):
    return hashlib.sha256(open(path, "rb").read()).hexdigest()


def run(workbook, built, sha):
    lock = os.path.join(os.path.dirname(workbook), "~$" + os.path.basename(workbook))
    if os.path.exists(lock):
        raise SystemExit("market-momentum: Excel has the workbook open. Close it, then rerun this step.")
    if sha256(workbook) != sha:
        raise SystemExit("market-momentum: the workbook changed since the build started (it was saved). Nothing was "
                         "copied; rerun /market-momentum.")
    shutil.copyfile(built, workbook)


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[1])
    for k in ("--workbook", "--built", "--sha"):
        ap.add_argument(k, required=True)
    a = ap.parse_args()
    run(a.workbook, a.built, a.sha)
    print("copied")


if __name__ == "__main__":
    main()
