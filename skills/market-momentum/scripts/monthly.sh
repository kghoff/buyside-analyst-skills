#!/bin/sh
# skills/market-momentum/scripts/monthly.sh
# The monthly job (model-momentum's schedule.mjs installs it: launchd on macOS, Task Scheduler + Git Bash on Windows):
# the universe snapshot, then the two halves of
# <research_dir>/_market.xlsx, then one note.
#   1. refresh_universe.mjs --scheduled            (skips when the snapshot is under 25 days old; a failure stops all)
#   2-4. market-momentum: build --scheduled, verify, copy over
#   5-7. market-model:    build --scheduled, verify, copy over (and publish _market/market_now.json)
#   8. note.py: <research_dir>/_market/notes/<date> market pulse.md, the market section when that half landed, the
#      screen when that half landed (--no-screen otherwise: an older screen.json is not this month's), each problem
#      said
# Each half stands alone: a failed half is named in the note and the other still lands. A half skipped because Excel
# had the workbook open is not a failure (the note says so); when both are skipped no note is written. Every step is
# logged to stdout / stderr, which the scheduler sends to <research_dir>/_market/refresh.log. Exit code: the first failing
# step's (0 when every step ran or was skipped).
# usage: /bin/sh monthly.sh
set -u
HERE=$(cd "$(dirname "$0")" && pwd -P)
REPO=$(cd "$HERE/../../.." && pwd -P)
MM="$REPO/skills/market-model/scripts"
log() { echo "$(date '+%Y-%m-%d %H:%M:%S') market monthly: $*"; }
first=0
PROBLEMS=""
fail() { [ "$first" -eq 0 ] && first=$1; PROBLEMS="$PROBLEMS|$2"; log "$2"; }

log "1/8 universe refresh"
node "$REPO/skills/model-momentum/scripts/refresh_universe.mjs" --scheduled
rc=$?
if [ $rc -ne 0 ]; then log "the refresh failed (exit $rc); nothing else this month"; exit $rc; fi

RD=$(python3 "$REPO/lib/settings.py" research_dir) || { log "no research folder from lib/settings.py"; exit 1; }
W="$RD/_market/work/market-momentum"
WM="$RD/_market/work/market-model"
WB="$RD/_market.xlsx"
mkdir -p "$W" "$WM"
field() { python3 -c 'import json,sys; v=json.load(open(sys.argv[1])).get(sys.argv[2]); print("" if v is None else v)' "$1" "$2"; }

# half <name> <scripts dir> <work dir> <first step number> [extra copy-over args...]
# returns 0 landed (a reading copied but not published is named in PROBLEMS and fails the exit code), 1 failed
# (named in PROBLEMS), 2 skipped (Excel had the workbook open). Neither half landed: the note is dated today.
half() {
  name=$1; dir=$2; wd=$3; n=$4; shift 4
  log "$n/8 $name build"
  python3 "$dir/build.py" --scheduled --work "$wd" --out "$wd/out.xlsx" > "$wd/report.json"
  rc=$?; cat "$wd/report.json"
  if [ $rc -ne 0 ]; then fail $rc "$name: the build failed (exit $rc); its tabs were not touched"; return 1; fi
  skip=$(field "$wd/report.json" skipped)
  if [ -n "$skip" ]; then
    log "$name skipped: $skip"; PROBLEMS="$PROBLEMS|$name skipped (not a failure): $skip"; return 2
  fi
  sha=$(field "$wd/report.json" sha)
  log "$((n + 1))/8 $name verify"
  python3 "$dir/verify.py" --workbook "$WB" --out "$wd/out.xlsx" --work "$wd"
  rc=$?
  if [ $rc -ne 0 ]; then fail $rc "$name: verify failed (exit $rc); its tabs were not touched"; return 1; fi
  log "$((n + 2))/8 $name copy over"
  python3 "$dir/copyover.py" --workbook "$WB" --built "$wd/out.xlsx" --sha "$sha" "$@"
  rc=$?
  if [ $rc -eq 3 ]; then   # copyover's PUBLISH_FAILED: the tabs landed, the published reading did not
    fail $rc "$name: its tabs were updated, but the reading was not published (exit 3); copy its market_now.json by hand"
    return 0
  fi
  if [ $rc -ne 0 ]; then fail $rc "$name: not copied (exit $rc); its tabs were not touched"; return 1; fi
  return 0
}

half market-momentum "$HERE" "$W" 2
src=$?
half market-model "$MM" "$WM" 5 --publish "$WM/market_now.json" --to "$RD/_market/market_now.json"
mrc=$?

if [ $src -eq 2 ] && [ $mrc -eq 2 ]; then log "both halves skipped; no note this month"; log "done"; exit $first; fi
log "8/8 note"
set -- --work "$W" --out-dir "$RD/_market/notes"
[ $mrc -eq 0 ] && set -- "$@" --market "$WM/market.json"
[ $src -ne 0 ] && set -- "$@" --no-screen
OLDIFS=$IFS; IFS='|'; set -f     # split on | only, and never expand a * or ? in a message
for p in $PROBLEMS; do [ -n "$p" ] && set -- "$@" --problem "$p"; done
set +f; IFS=$OLDIFS
python3 "$HERE/note.py" "$@"
rc=$?
if [ $rc -ne 0 ]; then fail $rc "the note failed (exit $rc); the workbook is updated"; fi
log "done"
exit $first
