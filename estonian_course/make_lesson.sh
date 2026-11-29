#!/usr/bin/env bash
# Build the daily video for one lesson.
# Usage: estonian_course/make_lesson.sh <lesson_number>
# Output: estonian_course/videos/lessonNN.mp4 and lessonNN_timeline.json
set -euo pipefail
N=$(printf "%02d" "$1")
COURSE=$(cd "$(dirname "$0")" && pwd)
SRC="$COURSE/../estonian_video_lesson01/src"
WORK=${WORK:-/tmp/estonian_build}
mkdir -p "$WORK" "$COURSE/videos"

python3 -c "import numpy" 2>/dev/null || pip install -q numpy
python3 -c "import estnltk" 2>/dev/null || pip install -q estnltk
node -e "require('playwright')" 2>/dev/null || { echo "playwright missing"; exit 3; }

python3 "$COURSE/tools/check_lesson.py" "$COURSE/lessons/lesson$N.json"
python3 "$COURSE/tools/lesson_words.py" "$COURSE/lessons/lesson$N.json" "$WORK/lesson$N.txt"
export WORDS_FILE="$WORK/lesson$N.txt" LESSON="$N"
python3 "$SRC/tts.py" "$WORK/tts_cache" > "$WORK/tts_$N.log"
rm -rf "$WORK/slides_$N" "$WORK/work_$N"
node "$SRC/render.js" "$WORK/slides_$N"
python3 "$SRC/assemble.py" "$WORK/tts_cache" "$WORK/slides_$N" "$WORK/work_$N" "$WORK/out_$N" | tail -1
python3 "$SRC/check_silence.py" "$WORK/work_$N" "$WORK/out_$N"
cp "$WORK/out_$N/lesson$N.mp4" "$COURSE/videos/lesson$N.mp4"
cp "$WORK/work_$N/timeline.json" "$COURSE/videos/lesson${N}_timeline.json"
ffprobe -v error -show_entries format=duration -of csv=p=0 "$COURSE/videos/lesson$N.mp4"
