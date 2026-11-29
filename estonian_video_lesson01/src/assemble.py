"""Build the lesson videos from rendered slides and cached TTS audio.

Usage: python3 assemble.py <tts_cache_dir> <slides_dir> <work_dir> <out_dir>

Segment audio timeline (Estonian voice only):
  0.8 s silence | word | 5.0 s silence | word | 1.5 s silence | sentence | 2.0 s silence
Each segment is padded at the end to a whole number of video frames so that
slide changes land exactly on segment boundaries.
"""
import json
import os
import subprocess
import sys
import wave
from pathlib import Path

import numpy as np

SR = 44100
FPS = 30
SAMPLES_PER_FRAME = SR // FPS  # 1470, exact
GAPS = {"lead": 0.8, "between_words": 5.0, "before_sentence": 1.5, "tail": 2.0}

TTS_DIR, SLIDES, WORK, OUT = (Path(p) for p in sys.argv[1:5])
SRC = Path(__file__).parent
WORDS_FILE = Path(os.environ.get("WORDS_FILE", SRC / "words.txt"))
LESSON = os.environ.get("LESSON", "01")


def run(cmd):
    subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)


TRIM_DB = -50.0
TRIM_MARGIN = 0.01  # seconds kept around the first/last audible sample


def speech_span(src: Path):
    """Return (start_sec, end_sec) of the audible part of a clip, sample-exact."""
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(src), "-f", "f32le", "-ac", "1", "-"],
                         check=True, capture_output=True).stdout
    sr = int(subprocess.run(["ffprobe", "-v", "error", "-select_streams", "a:0", "-show_entries",
                             "stream=sample_rate", "-of", "csv=p=0", str(src)],
                            check=True, capture_output=True, text=True).stdout.strip())
    a = np.abs(np.frombuffer(raw, dtype=np.float32))
    idx = np.where(a > 10 ** (TRIM_DB / 20))[0]
    start = max(0.0, idx[0] / sr - TRIM_MARGIN)
    end = min(len(a) / sr, (idx[-1] + 1) / sr + TRIM_MARGIN)
    return start, end


def load_trimmed(src: Path, dst: Path) -> np.ndarray:
    """Cut the API's silent padding (sample-exact) and resample to 44.1 kHz mono s16."""
    start, end = speech_span(src)
    if not dst.exists():
        run(["ffmpeg", "-y", "-i", str(src), "-af",
             f"atrim=start={start:.6f}:end={end:.6f},asetpts=N/SR/TB,aresample={SR}:resampler=soxr",
             "-ac", "1", "-c:a", "pcm_s16le", str(dst)])
    with wave.open(str(dst)) as w:
        assert w.getframerate() == SR and w.getnchannels() == 1
        data = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16)
    # Guard: the trimmed clip must keep the whole audible span.
    assert abs(len(data) / SR - (end - start)) < 0.005, (src, len(data) / SR, end - start)
    return data


def silence(sec: float) -> np.ndarray:
    return np.zeros(int(round(sec * SR)), dtype=np.int16)


def write_wav(path: Path, data: np.ndarray) -> None:
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(data.tobytes())


def main() -> None:
    WORK.mkdir(parents=True, exist_ok=True)
    (WORK / "clips").mkdir(exist_ok=True)
    (WORK / "segs").mkdir(exist_ok=True)
    OUT.mkdir(parents=True, exist_ok=True)
    manifest = json.loads((TTS_DIR / "manifest.json").read_text(encoding="utf-8"))
    rows = [l.rstrip("\n").split("|") for l in open(WORDS_FILE, encoding="utf-8")][1:]

    segments = []
    for part, num, _emoji, et, _fa, sent_et, _sfa in (r[:7] for r in rows):
        num = int(num)
        word = load_trimmed(Path(manifest[et]), WORK / "clips" / (Path(manifest[et]).stem + ".wav"))
        sent = load_trimmed(Path(manifest[sent_et]), WORK / "clips" / (Path(manifest[sent_et]).stem + ".wav"))
        pieces = [silence(GAPS["lead"]), word, silence(GAPS["between_words"]), word,
                  silence(GAPS["before_sentence"]), sent, silence(GAPS["tail"])]
        audio = np.concatenate(pieces)
        pad = (-len(audio)) % SAMPLES_PER_FRAME
        audio = np.concatenate([audio, np.zeros(pad, dtype=np.int16)])
        frames = len(audio) // SAMPLES_PER_FRAME

        seg_mp4 = WORK / "segs" / f"seg_{num:03d}.mp4"
        if not seg_mp4.exists():
            run(["ffmpeg", "-y", "-loop", "1", "-framerate", str(FPS),
                 "-i", str(SLIDES / f"slide_{num:03d}.png"), "-frames:v", str(frames),
                 "-c:v", "libx264", "-preset", "medium", "-tune", "stillimage", "-crf", "18",
                 "-profile:v", "high", "-level", "4.0", "-pix_fmt", "yuv420p",
                 "-g", "60", "-r", str(FPS), str(seg_mp4)])
        segments.append({
            "part": int(part), "num": num, "et": et, "sentence": sent_et,
            "samples": len(audio), "frames": frames,
            "word_sec": len(word) / SR, "sentence_sec": len(sent) / SR,
            "audio": audio,
        })
        print(f"segment {num}: {len(audio) / SR:.2f}s", flush=True)

    parts = sorted({s["part"] for s in segments})
    if len(parts) == 1:
        outputs = {f"lesson{LESSON}": segments}
    else:
        outputs = {f"lesson{LESSON}_part{p}": [s for s in segments if s["part"] == p] for p in parts}
        outputs[f"lesson{LESSON}_all"] = segments
    timeline = {}
    for name, segs in outputs.items():
        wav = WORK / f"{name}.wav"
        write_wav(wav, np.concatenate([s["audio"] for s in segs]))
        lst = WORK / f"{name}_list.txt"
        lst.write_text("".join(f"file '{(WORK / 'segs' / f'seg_{s['num']:03d}.mp4').resolve()}'\n" for s in segs))
        run(["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(lst), "-i", str(wav),
             "-map", "0:v", "-map", "1:a", "-c:v", "copy",
             "-c:a", "aac", "-b:a", "160k", "-ar", str(SR), "-ac", "1",
             "-movflags", "+faststart", str(OUT / f"{name}.mp4")])
        t = 0.0
        timeline[name] = []
        for s in segs:
            timeline[name].append({"num": s["num"], "start": round(t, 4), "word_sec": round(s["word_sec"], 3),
                                   "sentence_sec": round(s["sentence_sec"], 3),
                                   "length": round(s["samples"] / SR, 4)})
            t += s["samples"] / SR
        print(f"{name}: {t:.2f}s", flush=True)
    (WORK / "timeline.json").write_text(json.dumps(timeline, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
