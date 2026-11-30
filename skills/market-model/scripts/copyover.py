# Copied from skills/market-momentum/scripts/copyover.py (shared helper; keep in sync).
"""(Changes: market-model messages; --publish / --to copy the run's reading (W/market_now.json) to
<research_dir>/_market/market_now.json, which model-valuation's context reads, only after the workbook was copied; a
failed publish after the copy exits 3 (PUBLISH_FAILED) and says the workbook was copied.)
Copy the verified build over the workbook only if it is unchanged since the build started (its shasum) and Excel does
not have it open. No backup copy is kept.

usage: python3 copyover.py --workbook <research_dir>/_market.xlsx --built W/out.xlsx --sha SHA256
       [--publish W/market_now.json --to <research_dir>/_market/market_now.json]"""
import argparse
import hashlib
import os
import shutil
import sys

PUBLISH_FAILED = 3     # the workbook was copied (its tabs are updated) but the reading was not published


class PublishFailed(Exception):
    pass


def sha256(path):
    return hashlib.sha256(open(path, "rb").read()).hexdigest()


def run(workbook, built, sha, publish=None, to=None):
    if bool(publish) != bool(to):
        raise SystemExit("market-model: --publish and --to go together")
    lock = os.path.join(os.path.dirname(workbook), "~$" + os.path.basename(workbook))
    if os.path.exists(lock):
        raise SystemExit("market-model: Excel has the workbook open. Close it, then rerun this step.")
    if sha256(workbook) != sha:
        raise SystemExit("market-model: the workbook changed since the build started (it was saved). Nothing was "
                         "copied; rerun /market-model.")
    shutil.copyfile(built, workbook)
    if publish:                                     # the reading the valuation agent reads (spec 7)
        try:
            os.makedirs(os.path.dirname(to), exist_ok=True)
            shutil.copyfile(publish, to + ".tmp")
            os.replace(to + ".tmp", to)
        except OSError as e:
            raise PublishFailed(f"market-model: the workbook was copied, but the reading was not published to {to}: "
                                f"{e}; rerun the publish: copy {publish} to {to} (a rerun of copyover would refuse: the "
                                "workbook has changed since the build)")


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[2])
    for k in ("--workbook", "--built", "--sha"):
        ap.add_argument(k, required=True)
    ap.add_argument("--publish")
    ap.add_argument("--to")
    a = ap.parse_args()
    try:
        run(a.workbook, a.built, a.sha, a.publish, a.to)
    except PublishFailed as e:
        print(e, file=sys.stderr)
        raise SystemExit(PUBLISH_FAILED)
    print("copied" + (f"; published {a.to}" if a.to else ""))


if __name__ == "__main__":
    main()
