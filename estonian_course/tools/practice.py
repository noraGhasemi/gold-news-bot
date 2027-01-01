"""Speaking practice page (one sentence per lesson word when the TSV has a 4th column: the word): a Persian sentence, the learner says it in Estonian, then opens the answer
(the Estonian sentence, a Persian-letter pronunciation guide and the Tartu voice).

Usage: python3 practice.py <lesson_number> <work_dir>
Reads practice/lessonNN.tsv (et, fa, en per line); writes practice/lessonNN/index.html and a/*.mp3.
Every clip is checked like the deck: collapsed long sounds, and the voice must read what is written.
"""
import hashlib
import html
import json
import sys
import wave
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import video  # noqa: E402
from translit import pron  # noqa: E402

COURSE = Path(__file__).resolve().parent.parent
EXC = set(json.load(open(COURSE / "translit.json", encoding="utf-8")).get("exceptions", {}))


def main():
    n, work = int(sys.argv[1]), Path(sys.argv[2])
    (work / "tts_cache").mkdir(parents=True, exist_ok=True)
    rows = [(l.split("\t") + [""])[:4] for l in (COURSE / "practice" / f"lesson{n:02d}.tsv").read_text(encoding="utf-8").splitlines() if l]
    out = COURSE / "practice" / f"lesson{n:02d}"
    (out / "a").mkdir(parents=True, exist_ok=True)
    for old in (out / "a").glob("*.mp3"):
        old.unlink()
    items, bad = [], []
    for i, (et, fa, en, target) in enumerate(rows):
        text = et.replace(" — ", " ")
        path, info = video.tts(text, work / "tts_cache", video.SPEED)
        said = video.TOKEN.findall(info["normalized_text"].lower().replace("-", " "))
        written = [w.lower() for w in video.TOKEN.findall(video.spoken(text).replace("-", " "))]
        diff = [(w, x) for w, x in zip(written, said) if w != x and w not in EXC]
        if video.collapsed(info["normalized_text"], info["duration_frames"]) or diff or len(said) != len(written):
            bad.append((et, info["normalized_text"]))
            continue
        wav = work / "practice.wav"
        with wave.open(str(wav), "wb") as w:
            w.setnchannels(1); w.setsampwidth(2); w.setframerate(video.SR)
            w.writeframes(video.load_clip(path, work).tobytes())
        mp3 = video.run(["ffmpeg", "-v", "error", "-i", str(wav), "-ac", "1", "-c:a", "libmp3lame", "-b:a", "48k",
                         "-f", "mp3", "-"]).stdout
        name = f"{i:03d}-{hashlib.sha1(mp3).hexdigest()[:8]}.mp3"
        (out / "a" / name).write_bytes(mp3)
        items.append({"et": et, "fa": fa, "en": en, "w": target, "pron": pron(et), "a": f"a/{name}"})
    if bad:
        raise SystemExit(f"the voice reads these differently from the spelling: {bad}")
    page = (COURSE / "tools" / "practice_template.html").read_text(encoding="utf-8")
    data = json.dumps({"lesson": n, "items": items}, ensure_ascii=False).replace("</", "<\\/")
    (out / "index.html").write_text(page.replace("__DATA__", data).replace("__N__", str(n)), encoding="utf-8")
    print(f"practice lesson {n}: {len(items)} sentences")


if __name__ == "__main__":
    main()
