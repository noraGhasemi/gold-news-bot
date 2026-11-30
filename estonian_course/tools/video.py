"""Build and verify one lesson video (format 2).

Usage: python3 video.py <lesson_number> <work_dir>
Reads:  lessons/lessonNN.json, review/lessonNN.json (optional), ui.json
Writes: videos/lessonNN.mp4, videos/lessonNN_timeline.json

Sections: [review words] -> new words -> text -> grammar (explanation, formula examples).
Word audio:    0.8 s | word | 4.0 s | word | 1.5 s | sentence | 2.0 s
Text audio:    0.8 s | sentence | 2.5 s
Grammar audio: 0.8 s | example | 3.0 s
Title slides:  2.5 s silence; explanation slides: silent reading time by text length.
Isolated words are synthesised as one-word sentences ("Jää.") because bare lowercase
input can collapse long sounds (checked with tools/pron_check.py). Sentences use a slower speed.
Every segment is padded to whole video frames.
"""
import hashlib
import http.client
import json
import re
import subprocess
import sys
import time
import urllib.error
import urllib.request
import wave
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))

COURSE = Path(__file__).resolve().parent.parent
API_URL = "https://api.tartunlp.ai/text-to-speech/v2"
SPEAKER = "mari"
SPEED_WORD, SPEED_SENT = 0.75, 0.65
SR, FPS = 44100, 30
SPF = SR // FPS
WORD_GAP, SENT_GAP = 4.0, 1.5
TRIM_DB, TRIM_MARGIN = -50.0, 0.01


def run(cmd, **kw):
    return subprocess.run(cmd, check=True, capture_output=True, **kw)


# ---------- TTS ----------
def tts_form(word: str) -> str:
    """Text sent to TTS for an isolated word or phrase: capitalised, with final punctuation."""
    w = word.strip()
    w = w[0].upper() + w[1:]
    return w if w[-1] in ".!?…" else w + "."


def tts(text, cache: Path, speed: float) -> Path:
    key = hashlib.sha1(f"{SPEAKER}|{speed}|{text}".encode("utf-8")).hexdigest()[:16]
    out = cache / f"{key}.wav"
    if out.exists() and out.stat().st_size > 1000:
        return out
    body = json.dumps({"text": text, "speaker": SPEAKER, "speed": speed}).encode("utf-8")
    for attempt in range(5):
        try:
            req = urllib.request.Request(API_URL, data=body, method="POST", headers={"Content-Type": "application/json"})
            with urllib.request.urlopen(req, timeout=120) as r:
                data, ctype = r.read(), r.headers.get("Content-Type", "")
            if "audio/wav" not in ctype or data[:4] != b"RIFF":
                raise RuntimeError(f"unexpected response {ctype!r}")
            out.write_bytes(data)
            time.sleep(0.7)
            return out
        except (OSError, RuntimeError, http.client.HTTPException) as exc:  # URLError and resets are OSError
            print(f"  retry {attempt + 1} for {text!r}: {exc}", flush=True)
            time.sleep(3 * (attempt + 1))
    raise SystemExit(f"TTS API failed for {text!r}; stopping (no fallback voice).")


def decode(path: Path, sr=None) -> np.ndarray:
    cmd = ["ffmpeg", "-v", "error", "-i", str(path), "-f", "f32le", "-ac", "1"] + (["-ar", str(sr)] if sr else []) + ["-"]
    return np.frombuffer(run(cmd).stdout, dtype=np.float32)


def load_clip(src: Path, work: Path) -> np.ndarray:
    """Sample-exact trim of the API's silent padding, resampled to 44.1 kHz int16."""
    dst = work / "clips" / (src.stem + ".wav")
    if not dst.exists():
        sr = int(run(["ffprobe", "-v", "error", "-select_streams", "a:0", "-show_entries", "stream=sample_rate",
                      "-of", "csv=p=0", str(src)], text=True).stdout.strip())
        a = np.abs(decode(src))
        idx = np.where(a > 10 ** (TRIM_DB / 20))[0]
        start = max(0.0, idx[0] / sr - TRIM_MARGIN)
        end = min(len(a) / sr, (idx[-1] + 1) / sr + TRIM_MARGIN)
        run(["ffmpeg", "-y", "-i", str(src), "-af",
             f"atrim=start={start:.6f}:end={end:.6f},asetpts=N/SR/TB,aresample={SR}:resampler=soxr",
             "-ac", "1", "-c:a", "pcm_s16le", str(dst)])
    with wave.open(str(dst)) as w:
        return np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16)


def sil(sec):
    return np.zeros(int(round(sec * SR)), dtype=np.int16)


# ---------- lesson -> items ----------
def build_items(n: int):
    from translit import pron
    les = json.load(open(COURSE / "lessons" / f"lesson{n:02d}.json", encoding="utf-8"))
    ui = json.load(open(COURSE / "ui.json", encoding="utf-8"))
    syl = {m["num"]: m for m in json.load(open(COURSE / "syllabus.json", encoding="utf-8"))["lessons"]}
    rev_path = COURSE / "review" / f"lesson{n:02d}.json"
    review = json.load(open(rev_path, encoding="utf-8")) if rev_path.exists() else []
    items = []

    def title(title_fa, title_et="", sub_fa=""):
        items.append({"slide": {"type": "title", "title_fa": title_fa, "title_et": title_et, "sub_fa": sub_fa},
                      "plan": [("sil", 2.5)], "kind": "title"})

    def word(w, counter, tag=""):
        emo, et, fa, s_et, s_fa = w[:5]
        slide = {"type": "word", "emoji": emo, "et": et, "pron": pron(et), "fa": fa, "sent_et": s_et,
                 "sent_pron": pron(s_et), "sent_fa": s_fa, "counter": counter, "tag": tag}
        items.append({"slide": slide, "kind": "word",
                      "plan": [("sil", 0.8), ("word", et), ("sil", WORD_GAP), ("word", et), ("sil", SENT_GAP),
                               ("sent", s_et), ("sil", 2.0)]})

    meta = syl[n]
    title(f"{ui['lesson']} {n}", meta["title_et"], meta["title_fa"])
    if review:
        title(ui["review_title"], "Kordamine", ui["review_sub"])
        for i, w in enumerate(review, 1):
            word(w, f"{i} / {len(review)}", ui["review_tag"])
    title(ui["words_title"], "Uued sõnad", f"{len(les['words'])} {ui['words_unit']}")
    for i, w in enumerate(les["words"], 1):
        word(w, f"{i} / {len(les['words'])}")
    txt = les["text"]
    title(ui["text_title"], txt["title_et"], txt["title_fa"])
    for i, (et, fa) in enumerate(txt["sentences"], 1):
        items.append({"slide": {"type": "text", "et": et, "pron": pron(et), "fa": fa,
                                "counter": f"{i} / {len(txt['sentences'])}", "tag": ui["text_tag"]},
                      "plan": [("sil", 0.8), ("sent", et), ("sil", 2.5)], "kind": "text"})
    g = les["grammar"]
    title(ui["grammar_title"], "Grammatika", g["title_fa"])
    expl = g.get("explain_fa", [])
    for i in range(0, len(expl), 2):
        chunk = expl[i:i + 2]
        secs = round(5 + 0.07 * sum(len(x) for x in chunk), 1)
        items.append({"slide": {"type": "explain", "title_fa": g["title_fa"], "lines": chunk, "tag": ui["grammar_tag"]},
                      "plan": [("sil", secs)], "kind": "explain"})
    for i, (et, fa) in enumerate(g["examples"], 1):
        items.append({"slide": {"type": "grammar", "title_fa": g["title_fa"], "formula_fa": g["formula_fa"],
                                "et": et, "pron": pron(et), "fa": fa, "counter": f"{i} / {len(g['examples'])}",
                                "tag": ui["grammar_tag"]},
                      "plan": [("sil", 0.8), ("sent", et), ("sil", 3.0)], "kind": "grammar"})
    return items


# ---------- build ----------
def main():
    n, work = int(sys.argv[1]), Path(sys.argv[2])
    for d in ("tts_cache", "clips", f"slides_{n:02d}", f"segs_{n:02d}"):
        (work / d).mkdir(parents=True, exist_ok=True)
    items = build_items(n)
    reqs = list(dict.fromkeys((k, x) for it in items for k, x in it["plan"] if k in ("word", "sent")))
    print(f"lesson {n}: {len(items)} slides, {len(reqs)} distinct TTS requests", flush=True)
    clips = {}
    for k, x in reqs:
        clips[(k, x)] = tts(tts_form(x), work / "tts_cache", SPEED_WORD) if k == "word" else tts(x, work / "tts_cache", SPEED_SENT)

    slides_json = work / f"slides_{n:02d}.json"
    slides_json.write_text(json.dumps([it["slide"] for it in items], ensure_ascii=False), encoding="utf-8")
    run(["node", str(COURSE / "tools" / "render_slides.js"), str(slides_json), str(work / f"slides_{n:02d}")])

    audio_parts, timeline, t = [], [], 0.0
    for i, it in enumerate(items):
        pieces, regions, pos = [], [], 0
        for kind, val in it["plan"]:
            a = sil(val) if kind == "sil" else load_clip(clips[(kind, val)], work)
            if kind != "sil":
                regions.append({"kind": kind, "text": val, "start": round(pos / SR, 4), "len": round(len(a) / SR, 4)})
            pieces.append(a)
            pos += len(a)
        audio = np.concatenate(pieces)
        audio = np.concatenate([audio, np.zeros((-len(audio)) % SPF, dtype=np.int16)])
        frames = len(audio) // SPF
        seg = work / f"segs_{n:02d}" / f"seg_{i:04d}.mp4"
        run(["ffmpeg", "-y", "-loop", "1", "-framerate", str(FPS), "-i", str(work / f"slides_{n:02d}" / f"s{i:04d}.png"),
             "-frames:v", str(frames), "-c:v", "libx264", "-preset", "medium", "-tune", "stillimage", "-crf", "18",
             "-profile:v", "high", "-level", "4.0", "-pix_fmt", "yuv420p", "-g", "60", "-r", str(FPS), str(seg)])
        timeline.append({"i": i, "kind": it["kind"], "start": round(t, 4), "len": round(len(audio) / SR, 4),
                         "regions": regions, "label": it["slide"].get("et") or it["slide"].get("title_fa")})
        audio_parts.append(audio)
        t += len(audio) / SR

    wav = work / f"lesson{n:02d}.wav"
    with wave.open(str(wav), "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR)
        w.writeframes(np.concatenate(audio_parts).tobytes())
    lst = work / f"list_{n:02d}.txt"
    lst.write_text("".join(f"file '{(work / f'segs_{n:02d}' / f'seg_{i:04d}.mp4').resolve()}'\n" for i in range(len(items))))
    out = COURSE / "videos" / f"lesson{n:02d}.mp4"
    out.parent.mkdir(exist_ok=True)
    run(["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(lst), "-i", str(wav), "-map", "0:v", "-map", "1:a",
         "-c:v", "copy", "-c:a", "aac", "-b:a", "160k", "-ar", str(SR), "-ac", "1", "-movflags", "+faststart", str(out)])
    (COURSE / "videos" / f"lesson{n:02d}_timeline.json").write_text(json.dumps(timeline, ensure_ascii=False, indent=0), encoding="utf-8")
    problems = verify(out, timeline, clips, work)
    print(f"video {out.name}: {t / 60:.1f} min, verification problems: {len(problems)}")
    for p in problems[:20]:
        print("   ", p)
    sys.exit(1 if problems else 0)


def verify(video: Path, timeline, clips, work: Path):
    """Check the final MP4: every spoken clip is complete, and word gaps are exact."""
    a = decode(video, SR)
    problems = []
    dur = float(run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(video)], text=True).stdout)
    if abs(dur - sum(x["len"] for x in timeline)) > 0.1:
        problems.append(f"duration mismatch {dur}")
    for seg in timeline:
        for r in seg["regions"]:
            s0 = seg["start"] + r["start"]
            got = a[int((s0 - 0.05) * SR): int((s0 + r["len"] + 0.05) * SR)]
            ref = decode(clips[(r["kind"], r["text"])], SR)
            ratio = float(np.sum(got.astype(np.float64) ** 2) / max(np.sum(ref.astype(np.float64) ** 2), 1e-9))
            if not 0.9 < ratio < 1.1:
                problems.append(f"slide {seg['i']} {r['text']!r}: energy ratio {ratio:.3f}")
    err = subprocess.run(["ffmpeg", "-i", str(video), "-vn", "-af", "silencedetect=noise=-50dB:d=0.9", "-f", "null", "-"],
                         capture_output=True, text=True).stderr
    sil = list(zip([float(x) for x in re.findall(r"silence_start: ([\d.]+)", err)],
                   [float(x) for x in re.findall(r"silence_end: ([\d.]+)", err)]))
    for seg in timeline:
        if seg["kind"] != "word":
            continue
        a0, b0 = seg["start"], seg["start"] + seg["len"]
        inside = [(x, y) for x, y in sil if x > a0 + 0.4 and y < b0 - 0.4]
        gaps = [round(y - x, 2) for x, y in inside]
        if len(gaps) != 2 or abs(gaps[0] - WORD_GAP - 0.02) > 0.06 or abs(gaps[1] - SENT_GAP - 0.02) > 0.06:
            problems.append(f"slide {seg['i']} {seg['label']!r}: gaps {gaps}")
    return problems


if __name__ == "__main__":
    main()
