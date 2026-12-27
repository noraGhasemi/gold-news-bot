"""Independent checks of every Estonian sentence in a lesson with TartuNLP services.

1. Grammatical error correction (api.tartunlp.ai/grammar/v2): any sentence it would change is flagged.
2. Machine translation Estonian -> English (api.tartunlp.ai/translation/v2): stored next to the
   intended Persian meaning so a human/LLM reviewer can compare meanings.

Usage: python3 verify_lesson.py <lesson_number>
Writes verify/lessonNN.json with per-sentence results and a summary status.
Exit 1 if GEC flags anything; exit 2 if a service was unavailable (status recorded, not hidden).
"""
import json
import sys
import time
import urllib.request
from pathlib import Path

COURSE = Path(__file__).resolve().parent.parent
GEC = "https://api.tartunlp.ai/grammar/v2"
MT = "https://api.tartunlp.ai/translation/v2"


def post(url, payload, tries=4):
    body = json.dumps(payload).encode("utf-8")
    last = None
    for i in range(tries):
        try:
            req = urllib.request.Request(url, data=body, method="POST", headers={"Content-Type": "application/json"})
            with urllib.request.urlopen(req, timeout=120) as r:
                return json.loads(r.read())
        except Exception as exc:  # network errors and HTTP 5xx: retry, then report
            last = exc
            time.sleep(5 * (i + 1))
    raise RuntimeError(str(last))


def sentences(les):
    for w in les["words"] + les.get("extra", []) + les.get("work", []):
        yield "word", w[1], w[2] + (f" | EN: {w[5]}" if len(w) >= 7 else "")
        if w[3]:
            yield "sentence", w[3], w[4] + (f" | EN: {w[6]}" if len(w) >= 7 else "")
    for g in les.get("groups", []):
        if g.get("chapter") == "work":
            yield "title", g["et"], g["fa"] + f" | EN: {g['en']}"
    for t in les.get("text", {}).get("sentences", []):
        yield "text", t[0], t[1] + (f" | EN: {t[2]}" if len(t) > 2 else "")
    for ex in les.get("grammar", {}).get("examples", []):
        yield "grammar", ex[0], ex[1] + (f" | EN: {ex[2]}" if len(ex) > 2 else "")


def main():
    n = int(sys.argv[1])
    les = json.load(open(COURSE / "lessons" / f"lesson{n:02d}.json", encoding="utf-8"))
    items = [{"kind": k, "et": et, "fa": fa} for k, et, fa in sentences(les)]
    status = {"gec": "ok", "mt": "ok"}
    # Translation in batches.
    try:
        for i in range(0, len(items), 20):
            batch = items[i:i + 20]
            res = post(MT, {"text": [x["et"] for x in batch], "src": "est", "tgt": "eng", "domain": "general"})["result"]
            for x, en in zip(batch, res):
                x["en"] = en
    except RuntimeError as exc:
        status["mt"] = f"unavailable: {exc}"
    # Grammar correction, one sentence at a time (words are skipped: single words have no grammar).
    flagged = 0
    for x in items:
        if x["kind"] == "word" or status["gec"] != "ok":
            continue
        try:
            res = post(GEC, {"language": "et", "text": x["et"]}, tries=2)
            corr = [c for c in res.get("corrections", []) if c.get("corrected") and c["corrected"].strip() != c["original"].strip()]
            if corr:
                x["gec"] = corr[0]["corrected"]
                flagged += 1
            else:
                x["gec"] = "ok"
        except RuntimeError as exc:
            status["gec"] = f"unavailable: {exc}"
        time.sleep(0.5)
    out = COURSE / "verify" / f"lesson{n:02d}.json"
    out.parent.mkdir(exist_ok=True)
    out.write_text(json.dumps({"status": status, "gec_flagged": flagged, "items": items}, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"lesson {n}: {len(items)} items; MT {status['mt']}; GEC {status['gec']}; GEC flagged {flagged}")
    for x in items:
        if x.get("gec") not in (None, "ok"):
            print(f"  GEC: {x['et']!r} -> {x['gec']!r}")
    sys.exit(1 if flagged else (2 if status["gec"] != "ok" or status["mt"] != "ok" else 0))


if __name__ == "__main__":
    main()
