"""Spoken meanings (Persian and English) for the word cards.

The Estonian audio always comes from TartuNLP (tools/video.py). The meaning of each word is read once
in Persian and once in English by offline open-source Piper voices run through sherpa-onnx:
  fa: vits-piper-fa_IR-ganji-medium  (dataset licence CC0)
  en: vits-piper-en_US-lessac-medium (Blizzard 2013 Lessac licence)
No online service and no Google voice is used.

Persian check: of seven open Persian voices, ganji was understood best by an offline Whisper (small)
recogniser (sentence character error 0.22; amir 0.35, reza_ibrahim 0.43). Short Persian words are
fragile in these voices, so each meaning is made in a few variants (end mark, speed 1.0 / 0.85 / 0.7),
Whisper transcribes each, and the variant closest to the written text is kept. Whisper's spelling of
homophones differs (e.g. s/s, t/t letters), so a non-zero score is not always a fault; scores above
WARN are printed for a human to listen to.

Needs: pip install "sherpa-onnx==1.13.8"   (2.x wheels have no built-in espeak phonemizer for Piper)
Models are downloaded once from the sherpa-onnx GitHub release "tts-models" into <work>/voices.

What is said: the card's meaning text with bracketed notes removed and ';' turned into ','. A lesson can
override the spoken text with "say": {"fa": {<et>: text}, "en": {<et>: text}}, e.g. to add the ezafe
mark (U+0650) that Persian script normally leaves out.
"""
import hashlib
import json
import re
import subprocess
import tarfile
import unicodedata
import wave
from pathlib import Path

import numpy as np

RELEASE = "https://github.com/k2-fsa/sherpa-onnx/releases/download/tts-models/"
ASR_RELEASE = "https://github.com/k2-fsa/sherpa-onnx/releases/download/asr-models/"
MODELS = {"fa": "vits-piper-fa_IR-ganji-medium", "en": "vits-piper-en_US-lessac-medium"}
ASR = "sherpa-onnx-whisper-small"
SPEEDS = (1.0, 0.85, 0.7)
WARN = 0.35
VERSION = "2"  # bump when synthesis settings change, so cached clips are rebuilt
_engines, _asr = {}, {}


def spoken(text: str, lang: str, et: str = "", say: dict | None = None) -> str:
    if say and et in say.get(lang, {}):
        return say[lang][et]
    t = re.sub(r"\([^)]*\)", " ", text)
    t = t.replace("\u061b", "\u060c").replace(";", ",")
    t = re.sub(r"\s+([,.!?\u060c\u061f])", r"\1", t)
    return re.sub(r"\s+", " ", t).strip()


def _fetch(name: str, work: Path, release: str = RELEASE) -> Path:
    d = work / "voices" / name
    if not any(d.glob("*tokens.txt")):
        d.parent.mkdir(parents=True, exist_ok=True)
        arc = d.parent / f"{name}.tar.bz2"
        subprocess.run(["curl", "-sSfL", "--retry", "4", "-m", "1200", "-o", str(arc), release + f"{name}.tar.bz2"],
                       check=True)
        with tarfile.open(arc) as tf:
            tf.extractall(d.parent, filter="data")
        arc.unlink()
    return d


def _engine(lang: str, work: Path):
    if lang not in _engines:
        import sherpa_onnx
        d = _fetch(MODELS[lang], work)
        onnx = next(d.glob("*.onnx"))
        # noise_scale_w=0: fixed sound lengths, so the same text always gives the same clip
        cfg = sherpa_onnx.OfflineTtsConfig(model=sherpa_onnx.OfflineTtsModelConfig(
            vits=sherpa_onnx.OfflineTtsVitsModelConfig(model=str(onnx), tokens=str(d / "tokens.txt"),
                                                       data_dir=str(d / "espeak-ng-data"),
                                                       noise_scale=0.667, noise_scale_w=0.0),
            num_threads=2))
        _engines[lang] = sherpa_onnx.OfflineTts(cfg)
    return _engines[lang]


def _recognizer(lang: str, work: Path):
    if lang not in _asr:
        import sherpa_onnx
        d = _fetch(ASR, work, ASR_RELEASE)
        _asr[lang] = sherpa_onnx.OfflineRecognizer.from_whisper(
            encoder=str(d / "small-encoder.int8.onnx"), decoder=str(d / "small-decoder.int8.onnx"),
            tokens=str(d / "small-tokens.txt"), language=lang, task="transcribe", num_threads=4)
    return _asr[lang]


def _letters(t: str) -> str:
    t = unicodedata.normalize("NFKC", t).lower().replace("\u064a", "\u06cc").replace("\u0643", "\u06a9")
    return "".join(c for c in t if unicodedata.category(c)[0] == "L")


def _distance(a: str, b: str) -> int:
    prev = list(range(len(b) + 1))
    for i, x in enumerate(a, 1):
        cur = [i]
        for j, y in enumerate(b, 1):
            cur.append(min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (x != y)))
        prev = cur
    return prev[-1]


def hear(samples: np.ndarray, sr: int, lang: str, work: Path) -> str:
    r = _recognizer(lang, work)
    pad = np.zeros(int(0.5 * sr), dtype=np.float32)
    st = r.create_stream()
    st.accept_waveform(sr, np.concatenate([pad, samples.astype(np.float32), pad]))
    r.decode_stream(st)
    return st.result.text.strip()


def _variants(text: str, lang: str):
    if lang == "en":
        return [(text, 1.0)]
    base = text.rstrip("!.?\u061f")
    return [(v, sp) for v in dict.fromkeys((text, base + ".", base + "\u060c")) for sp in SPEEDS]


def synth(text: str, lang: str, work: Path) -> Path:
    """Return a cached WAV of `text` in `lang` ('fa' or 'en'); a .json beside it holds the check."""
    cache = work / "meaning_cache"
    cache.mkdir(parents=True, exist_ok=True)
    key = "m" + hashlib.sha1(f"{VERSION}|{MODELS[lang]}|{text}".encode("utf-8")).hexdigest()[:16]
    wav, meta = cache / f"{key}.wav", cache / f"{key}.json"
    if wav.exists() and meta.exists():
        return wav
    best = None
    for variant, speed in _variants(text, lang):
        a = _engine(lang, work).generate(variant, sid=0, speed=speed)
        if not a.sample_rate or len(a.samples) < a.sample_rate * 0.15:
            continue
        samples = np.asarray(a.samples, dtype=np.float32)
        heard = hear(samples, a.sample_rate, lang, work)
        score = _distance(_letters(text), _letters(heard)) / max(1, len(_letters(text)))
        if best is None or score < best[0]:
            best = (score, variant, speed, heard, samples, a.sample_rate)
        if score == 0:
            break
    if best is None:
        raise SystemExit(f"meaning voice ({lang}) produced no audio for {text!r}")
    score, variant, speed, heard, samples, sr = best
    s = (np.clip(samples, -1, 1) * 32767).astype("<i2")
    with wave.open(str(wav), "wb") as f:
        f.setnchannels(1); f.setsampwidth(2); f.setframerate(sr)
        f.writeframes(s.tobytes())
    meta.write_text(json.dumps({"text": text, "variant": variant, "speed": speed, "heard": heard,
                                "score": round(score, 2)}, ensure_ascii=False), encoding="utf-8")
    return wav


def report(work: Path, texts):
    """(text, heard, score) for the clips whose check score is above WARN."""
    out = []
    for lang, text in texts:
        key = "m" + hashlib.sha1(f"{VERSION}|{MODELS[lang]}|{text}".encode("utf-8")).hexdigest()[:16]
        m = json.loads((work / "meaning_cache" / f"{key}.json").read_text(encoding="utf-8"))
        if m["score"] > WARN:
            out.append((lang, text, m["heard"], m["score"]))
    return out
