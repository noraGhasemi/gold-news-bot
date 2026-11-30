"""Make the listening part of a nightly quiz as one MP3, exam style.

Each item: spoken item number, 1.5 s, the recording, 2.5 s, the recording again, 6 s.
Recordings are synthesised as whole sentences at normal speed (natural speech, like the exam),
not word by word. Usage: python3 quiz_audio.py <quiz.json> <out.mp3> <work_dir>
quiz.json: {"listening": [{"audio": ["sentence 1", "sentence 2", ...]}, ...]}
"""
import json
import sys
import wave
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from video import SR, collapsed, load_clip, run, sil, tts, tts_form  # noqa: E402

NUMBERS = ["Üks", "Kaks", "Kolm", "Neli", "Viis", "Kuus", "Seitse", "Kaheksa", "Üheksa", "Kümme"]


def main():
    quiz = json.load(open(sys.argv[1], encoding="utf-8"))
    out, work = Path(sys.argv[2]), Path(sys.argv[3])
    (work / "tts_cache").mkdir(parents=True, exist_ok=True)
    (work / "clips").mkdir(parents=True, exist_ok=True)

    def speech(text):
        path, info = tts(text, work / "tts_cache")
        bad = collapsed(info["normalized_text"], info["duration_frames"])
        if bad:
            raise SystemExit(f"collapsed long sound in {text!r}: {bad}")
        return load_clip(path, work)

    parts = [sil(1.0)]
    for i, item in enumerate(quiz["listening"]):
        rec = []
        for j, s in enumerate(item["audio"]):
            if j:
                rec.append(sil(0.7))
            rec.append(speech(s))
        rec = np.concatenate(rec)
        parts += [speech(tts_form(NUMBERS[i])), sil(1.5), rec, sil(2.5), rec, sil(6.0)]
    audio = np.concatenate(parts)
    wav = work / "quiz_listening.wav"
    with wave.open(str(wav), "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR)
        w.writeframes(audio.tobytes())
    run(["ffmpeg", "-y", "-i", str(wav), "-c:a", "libmp3lame", "-b:a", "128k", str(out)])
    print(f"{out}: {len(audio) / SR:.0f} s, {len(quiz['listening'])} items")


if __name__ == "__main__":
    main()
