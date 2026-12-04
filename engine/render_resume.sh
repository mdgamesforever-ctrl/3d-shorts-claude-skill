#!/usr/bin/env bash
# Resumable long render: runs make_short.py until it succeeds, restarting a failed shot right away.
#   bash engine/render_resume.sh projects/<slug> [make_short args...]     e.g. --voice gemini --res 720x1280 --samples 8
# Run it detached for multi-hour renders:  setsid nohup bash engine/render_resume.sh projects/<slug> ... >/dev/null 2>&1 &
# Shots render one by one into out/<slug>/<mode>/frames/<shot>/; finished shots are skipped, an interrupted shot resumes
# from its last good frame.  Supervisor log: out/<slug>/render_resume.log; per-shot progress: out/<slug>/<mode>/progress.log
set -u
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"
PROJECT="$1"; shift
SLUG="$(basename "${PROJECT%/}")"
LOG="out/$SLUG/render_resume.log"
mkdir -p "out/$SLUG"
PY=.venv/bin/python; [[ -x $PY ]] || PY=python3
MAX=${RENDER_MAX_ATTEMPTS:-25}
echo "$(date '+%F %T') supervisor start (pid $$): $PROJECT $*" >> "$LOG"
for ((n = 1; n <= MAX; n++)); do
  echo "$(date '+%F %T') attempt $n" >> "$LOG"
  "$PY" engine/make_short.py "$PROJECT" "$@" >> "$LOG" 2>&1
  rc=$?
  if [[ $rc -eq 0 ]]; then
    echo "$(date '+%F %T') FINISHED OK" >> "$LOG"
    exit 0
  fi
  echo "$(date '+%F %T') attempt $n failed (exit $rc) - restarting" >> "$LOG"
  sleep $(( n < 3 ? 2 : 30 ))           # an instant repeat failure is a bug, not a glitch: do not burn every attempt at once
done
echo "$(date '+%F %T') GAVE UP after $MAX attempts" >> "$LOG"
exit 1
