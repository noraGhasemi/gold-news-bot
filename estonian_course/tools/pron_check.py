"""Check TTS pronunciation of isolated words via the TartuNLP /v2/verbose duration output.

Estonian vowel and consonant length is phonemic (kas/kass, ma/maa). For every doubled letter
in a word, both halves must get comparable duration; a collapsed second half means the long
sound is pronounced short. Usage:
  python3 pron_check.py <lesson_number> [--compare-bare]
Exit 1 if any word, in the form actually used in the video, has a collapsed long sound.
"""
import json
import sys
import time
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from video import SPEAKER, SPEED as SPEED_WORD, tts_form  # noqa: E402

COURSE = Path(__file__).resolve().parent.parent
URL = "https://api.tartunlp.ai/text-to-speech/v2/verbose"
MIN_RATIO = 0.35


def durations(text, speed):
    body = json.dumps({"text": text, "speaker": SPEAKER, "speed": speed}).encode("utf-8")
    for i in range(4):
        try:
            req = urllib.request.Request(URL, data=body, method="POST",
                                         headers={"Content-Type": "application/json", "Accept": "application/json"})
            with urllib.request.urlopen(req, timeout=120) as r:
                d = json.loads(r.read())
            return d["normalized_text"], d["duration_frames"]
        except Exception as exc:  # retry on network / server errors
            last = exc
            time.sleep(4 * (i + 1))
    raise RuntimeError(str(last))


def collapsed(norm, frames):
    bad = []
    for i in range(1, len(norm)):
        a, b = norm[i - 1], norm[i]
        if a == b and a.isalpha():
            lo, hi = sorted((frames[i - 1], frames[i]))
            if hi > 0 and lo / hi < MIN_RATIO:
                bad.append(f"{a}{b} {frames[i - 1]:.0f}/{frames[i]:.0f}")
    return bad


def main():
    n = int(sys.argv[1])
    compare = "--compare-bare" in sys.argv
    les = json.load(open(COURSE / "lessons" / f"lesson{n:02d}.json", encoding="utf-8"))
    words = [w[1] for w in les["words"]]
    rev = COURSE / "review" / f"lesson{n:02d}.json"
    if rev.exists():
        words += [w[1] for w in json.load(open(rev, encoding="utf-8"))]
    problems, bare_bad = [], 0
    for w in words:
        used = tts_form(w)
        norm, fr = durations(used, SPEED_WORD)
        bad = collapsed(norm, fr)
        if bad:
            problems.append(f"{used!r}: {bad}")
        if compare:
            nb, fb = durations(w, SPEED_WORD)
            b2 = collapsed(nb, fb)
            bare_bad += bool(b2)
            if b2:
                print(f"  bare {w!r}: collapsed {b2}   | used {used!r}: {'OK' if not bad else bad}")
        time.sleep(0.5)
    print(f"lesson {n}: {len(words)} words; collapsed long sounds in used form: {len(problems)}"
          + (f"; in bare form: {bare_bad}" if compare else ""))
    for p in problems:
        print("   ", p)
    sys.exit(1 if problems else 0)


if __name__ == "__main__":
    main()
