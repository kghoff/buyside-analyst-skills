#!/bin/sh
# skills/market-momentum/scripts/monthly.sh
# The monthly launchd job (model-momentum's schedule.mjs installs it): the universe snapshot, then the screen.
#   1. refresh_universe.mjs --scheduled          (skips when the snapshot is under 25 days old)
#   2. build.py --scheduled                      (only when 1 exits 0; Excel open -> "skipped", nothing written)
#   3. verify.py                                 (LibreOffice: formulas = Python's, no errors, other parts identical)
#   4. copyover.py                               (only when 3 passed; refuses when the workbook was saved meanwhile)
#   5. note.py                                   (the month's note in <research_dir>/_market/notes/)
# Every step is logged to stdout / stderr, which launchd sends to <research_dir>/_market/refresh.log. The exit code is
# the first failing step's (0 when the build was skipped).
# usage: /bin/sh monthly.sh
set -u
HERE=$(cd "$(dirname "$0")" && pwd -P)
REPO=$(cd "$HERE/../../.." && pwd -P)
log() { echo "$(date '+%Y-%m-%d %H:%M:%S') market-momentum monthly: $*"; }

log "1/5 universe refresh"
node "$REPO/skills/model-momentum/scripts/refresh_universe.mjs" --scheduled
rc=$?
if [ $rc -ne 0 ]; then log "the refresh failed (exit $rc); no screen this month"; exit $rc; fi

RD=$(python3 "$REPO/lib/settings.py" research_dir) || { log "no research folder from lib/settings.py"; exit 1; }
W="$RD/_market/work/market-momentum"
WB="$RD/_market.xlsx"
mkdir -p "$W"

log "2/5 build"
python3 "$HERE/build.py" --scheduled --work "$W" --out "$W/out.xlsx" > "$W/report.json"
rc=$?
cat "$W/report.json"
if [ $rc -ne 0 ]; then log "the build failed (exit $rc); nothing written"; exit $rc; fi
field() { python3 -c 'import json,sys; v=json.load(open(sys.argv[1])).get(sys.argv[2]); print("" if v is None else v)' "$W/report.json" "$1"; }
SKIP=$(field skipped)
if [ -n "$SKIP" ]; then log "skipped: $SKIP"; exit 0; fi
SHA=$(field sha)

log "3/5 verify"
python3 "$HERE/verify.py" --workbook "$WB" --out "$W/out.xlsx" --work "$W"
rc=$?
if [ $rc -ne 0 ]; then log "verify failed (exit $rc); the workbook was not touched"; exit $rc; fi

log "4/5 copy over"
python3 "$HERE/copyover.py" --workbook "$WB" --built "$W/out.xlsx" --sha "$SHA"
rc=$?
if [ $rc -ne 0 ]; then log "not copied (exit $rc); the workbook was not touched"; exit $rc; fi

log "5/5 note"
python3 "$HERE/note.py" --work "$W" --out-dir "$RD/_market/notes"
rc=$?
if [ $rc -ne 0 ]; then log "the note failed (exit $rc); the workbook is updated"; exit $rc; fi
log "done"
