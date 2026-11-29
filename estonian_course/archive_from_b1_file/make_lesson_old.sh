#!/usr/bin/env bash
# Build the video for one lesson from estonian_course/lessonNN.txt.
# Usage: estonian_course/make_lesson.sh <lesson_number> [work_dir]
# Output: estonian_video_lessonNN/lessonNN.mp4 (+ timeline.json)
set -euo pipefail
N=$(printf "%02d" "$1")
ROOT=$(cd "$(dirname "$0")/.." && pwd)
SRC="$ROOT/estonian_video_lesson01/src"
WORDS="$ROOT/estonian_course/lesson$N.txt"
WORK=${2:-/tmp/estonian_build}
OUT="$ROOT/estonian_video_lesson$N"
[ -f "$WORDS" ] || { echo "missing $WORDS"; exit 2; }

# Playwright is preinstalled globally in the cloud container; fall back to a local install.
node -e "require('playwright')" 2>/dev/null || (cd "$WORK" 2>/dev/null || mkdir -p "$WORK" && cd "$WORK" && npm install --silent playwright >/dev/null)
python3 -c "import numpy" 2>/dev/null || pip install -q numpy

mkdir -p "$WORK"
export WORDS_FILE="$WORDS" LESSON="$N"
python3 "$SRC/tts.py" "$WORK/tts_cache" > "$WORK/tts_$N.log"
node "$SRC/render.js" "$WORK/slides_$N"
rm -rf "$WORK/work_$N"
python3 "$SRC/assemble.py" "$WORK/tts_cache" "$WORK/slides_$N" "$WORK/work_$N" "$OUT" | tail -1
python3 "$SRC/check_silence.py" "$WORK/work_$N" "$OUT"
cp "$WORK/work_$N/timeline.json" "$OUT/timeline.json"
ffprobe -v error -show_entries format=duration -of csv=p=0 "$OUT/lesson$N.mp4"
