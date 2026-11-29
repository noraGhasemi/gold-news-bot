"""Fetch Estonian TTS audio from the TartuNLP neural TTS API, with a file cache.

API (verified against https://api.tartunlp.ai/text-to-speech/openapi.json):
  POST https://api.tartunlp.ai/text-to-speech/v2
  JSON body: {"text": str, "speaker": str, "speed": float (0.5..2.0)}
  Response: audio/wav
"""
import hashlib
import json
import os
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

API_URL = "https://api.tartunlp.ai/text-to-speech/v2"
SPEAKER = "mari"
SPEED = 0.75
CACHE_DIR = Path(sys.argv[1] if len(sys.argv) > 1 else "tts_cache")


def cache_path(text: str) -> Path:
    key = hashlib.sha1(f"{SPEAKER}|{SPEED}|{text}".encode("utf-8")).hexdigest()[:16]
    return CACHE_DIR / f"{key}.wav"


def fetch(text: str) -> Path:
    out = cache_path(text)
    if out.exists() and out.stat().st_size > 1000:
        return out
    body = json.dumps({"text": text, "speaker": SPEAKER, "speed": SPEED}).encode("utf-8")
    for attempt in range(5):
        req = urllib.request.Request(API_URL, data=body, method="POST",
                                     headers={"Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=120) as resp:
                ctype = resp.headers.get("Content-Type", "")
                data = resp.read()
            if "audio/wav" not in ctype or data[:4] != b"RIFF":
                raise RuntimeError(f"unexpected response type {ctype!r}")
            out.write_bytes(data)
            time.sleep(0.7)  # be polite to the public API
            return out
        except (urllib.error.URLError, RuntimeError, TimeoutError) as exc:
            wait = 3 * (attempt + 1)
            print(f"  retry {attempt + 1} for {text!r}: {exc}; waiting {wait}s", flush=True)
            time.sleep(wait)
    raise SystemExit(f"TTS API failed for {text!r}; stopping (no fallback voice).")


def main() -> None:
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    rows = [l.rstrip("\n").split("|") for l in open(os.environ.get("WORDS_FILE", Path(__file__).with_name("words.txt")), encoding="utf-8")][1:]
    manifest = {}
    texts = []
    for r in rows:
        texts += [r[3], r[5]]
    for i, t in enumerate(dict.fromkeys(texts)):
        p = fetch(t)
        manifest[t] = str(p)
        print(f"[{i + 1}] {t} -> {p.name}", flush=True)
    (CACHE_DIR / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
