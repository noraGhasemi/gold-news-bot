"""Build the interactive lesson deck: one page per slide, each with its own looping audio.

Usage: python3 deck.py <lesson_number> <work_dir> [<lesson_json> <out_dir> <title_et> <title_fa>]
Writes: deck/lessonNN/index.html and deck/lessonNN/a/NNN.mp3 (or <out_dir>/...; the optional arguments
rebuild an archived lesson under its own folder and title)

Audio per page (the page repeats it, with 5 s of silence in between, while it is open): see
tools/video.py build_items. Every word and sentence is read slowly (the voice's own slow mode,
speed 0.7; a phrase or sentence one word at a time, 0.5 s apart), then at normal speed, with 2 s gaps.
Meanings are written (Persian and English), never spoken. The last page is a writing test: each word
has its own short clip (normal speed) that the learner can play. Checks every clip for collapsed long vowels and compares the voice's
normalized text with the written text (catches words read differently from their spelling).
"""
import base64
import datetime
import hashlib
import json
import sys
import wave
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import video  # noqa: E402
from translit import pron  # noqa: E402

COURSE = Path(__file__).resolve().parent.parent
TRANSLIT_EXCEPTIONS = set(json.load(open(COURSE / "translit.json", encoding="utf-8")).get("exceptions", {}))


def tap_texts(pages):
    """Every Estonian text the learner can tap to hear: card words, opposites, sentences, the word-by-word
    chips, the verb / pronoun table forms and the example cells of the explanation tables."""
    out = []
    for p in pages:
        for w in p.get("rows", []):
            out += [w["et"], w.get("opp_et"), w.get("sent_et")]
            bd = w.get("bd") or {}
            out += [c["et"] for c in bd.get("chips", [])]
            out += [r[0] for t in bd.get("tables", []) for _, rows in t["parts"] for r in rows]
        for r in (p.get("table") or {}).get("rows", []):
            out += [c["et"] for c in r if isinstance(c, dict) and c.get("et")]
        out += [t for sec in p.get("sections", []) for r in sec["rows"] for t in (r["et"], r.get("s_et"))]
    return [t for t in dict.fromkeys(out) if t]


def tap_clips(pages, clips, work):
    """One short clip per tappable text, normal speed, inline (data URI): text -> audio.
    A clip already made for the page audio is reused; any other text is fetched and checked like the rest."""
    say, cache = {}, work / "tts_cache"
    for text in tap_texts(pages):
        spoken = text.replace(" / ", ", ")  # "ma / mina" is read as two words
        forms = [spoken, video.tts_form(spoken), video.tts_form(spoken, "?"), video.tts_form(spoken, "!")]
        path = next((clips[("tts", f)] for f in forms if ("tts", f) in clips), None)
        if path is None:
            path, info = video.tts(video.tts_form(spoken), cache, video.SPEED)
            said = video.TOKEN.findall(info["normalized_text"].lower().replace("-", " "))
            written = [w.lower() for w in video.TOKEN.findall(video.spoken(spoken).replace("-", " "))]
            diff = [(w, x) for w, x in zip(written, said) if w != x and w not in TRANSLIT_EXCEPTIONS]
            if video.collapsed(info["normalized_text"], info["duration_frames"]) or diff or len(said) != len(written):
                raise SystemExit(f"tap clip read differently from the spelling: {text!r} -> {info['normalized_text']!r}")
        wav = work / "tap.wav"
        with wave.open(str(wav), "wb") as w:
            w.setnchannels(1); w.setsampwidth(2); w.setframerate(video.SR)
            w.writeframes(video.load_clip(path, work).tobytes())
        mp3 = video.run(["ffmpeg", "-v", "error", "-i", str(wav), "-ac", "1", "-c:a", "libmp3lame", "-b:a", "40k",
                         "-f", "mp3", "-"]).stdout
        say[text] = "data:audio/mpeg;base64," + base64.b64encode(mp3).decode()
    return say


def main():
    n, work = int(sys.argv[1]), Path(sys.argv[2])
    (work / "tts_cache").mkdir(parents=True, exist_ok=True)
    (work / "clips").mkdir(parents=True, exist_ok=True)
    extra = sys.argv[3:7]
    out = Path(extra[1]) if extra else COURSE / "deck" / f"lesson{n:02d}"
    (out / "a").mkdir(parents=True, exist_ok=True)
    for old in (out / "a").glob("*.mp3"):
        old.unlink()  # page numbers shift between builds; drop stale audio
    items = video.build_items(n, extra[0] if extra else None, (extra[2], extra[3]) if extra else None)
    speeds = {"tts": video.SPEED, "slow": video.SLOW_SPEED}
    texts = list(dict.fromkeys((k, x) for it in items for k, x in it["plan"] if k in speeds))
    clips, bad, misread = {}, [], []
    for k, t in texts:
        path, info = video.tts(t, work / "tts_cache", speeds[k])
        clips[(k, t)] = path
        if video.collapsed(info["normalized_text"], info["duration_frames"]):
            bad.append(t)
        # a hyphenated word («Tere-tere») is read as two words; compare word by word
        said = video.TOKEN.findall(info["normalized_text"].lower().replace("-", " "))
        written = [w.lower() for w in video.TOKEN.findall(video.spoken(t).replace("-", " "))]
        if said != written:
            diff = [(w, x) for w, x in zip(written, said) if w != x and w not in TRANSLIT_EXCEPTIONS]
            if diff or len(said) != len(written):
                misread.append((t, diff or said))
    if bad:
        raise SystemExit(f"pronunciation check failed: {bad}")
    if misread:
        raise SystemExit(f"the voice reads these differently from the spelling (fix text or translit exceptions): {misread}")
    pages = []
    for i, it in enumerate(items):
        plan = it["plan"]
        while plan and plan[0][0] == "sil":
            plan = plan[1:]
        if plan and plan[0][0] == "mark" and len(plan) > 1 and plan[1][0] == "sil":
            plan = [plan[0]] + plan[2:]
        while plan and plan[-1][0] == "sil":
            plan = plan[:-1]
        page = dict(it["slide"])
        page.pop("type", None)
        page["kind"] = it["kind"]
        if it["kind"] in ("explain",):
            page["lines"] = it["slide"]["lines"]
        if plan:
            parts, marks, pos = [], [], 0
            for k, v in plan:
                if k == "mark":  # a group page: row v starts here
                    marks.append([round(pos / video.SR, 2), v])
                    continue
                a = video.sil(v) if k == "sil" else video.load_clip(clips[(k, v)], work)
                parts.append(a)
                pos += len(a)
            audio = np.concatenate(parts)
            if marks:
                page["marks"] = marks
            wav = work / f"deck_{n:02d}_{i:03d}.wav"
            with wave.open(str(wav), "wb") as w:
                w.setnchannels(1); w.setsampwidth(2); w.setframerate(video.SR)
                w.writeframes(audio.tobytes())
            tmp = out / "a" / f"{i:03d}.tmp.mp3"
            video.run(["ffmpeg", "-y", "-i", str(wav), "-ac", "1", "-c:a", "libmp3lame", "-b:a", "56k", str(tmp)])
            # the name carries a content hash: a phone that cached an older build must fetch the new audio
            name = f"{i:03d}-{hashlib.sha1(tmp.read_bytes()).hexdigest()[:8]}.mp3"
            tmp.rename(out / "a" / name)
            page["audio"] = f"a/{name}"
        if it["kind"] == "quiz":
            for j, q in enumerate(page["items"]):
                key = ("tts", video.tts_form(q["et"]))
                if key not in clips:
                    raise SystemExit(f"no clip for quiz word {q['et']!r}")
                wav = work / f"deck_{n:02d}_q{j:02d}.wav"
                with wave.open(str(wav), "wb") as w:
                    w.setnchannels(1); w.setsampwidth(2); w.setframerate(video.SR)
                    w.writeframes(video.load_clip(clips[key], work).tobytes())
                tmp = out / "a" / f"q{j:02d}.tmp.mp3"
                video.run(["ffmpeg", "-y", "-i", str(wav), "-ac", "1", "-c:a", "libmp3lame", "-b:a", "56k", str(tmp)])
                name = f"q{j:02d}-{hashlib.sha1(tmp.read_bytes()).hexdigest()[:8]}.mp3"
                tmp.rename(out / "a" / name)
                q["audio"] = f"a/{name}"
        pages.append(page)
    say = tap_clips(pages, clips, work)
    syl = {m["num"]: m for m in json.load(open(COURSE / "syllabus.json", encoding="utf-8"))["lessons"]}
    ui = json.load(open(COURSE / "ui.json", encoding="utf-8"))
    title_et, title_fa = (extra[2], extra[3]) if extra else (syl[n]["title_et"], syl[n]["title_fa"])
    meta = {"num": n, "title_et": title_et, "title_fa": title_fa,
            "version": datetime.datetime.now().strftime("%Y-%m-%d %H:%M"),
            "ui": {k: v for k, v in ui.items() if k.startswith(("quiz_", "sent_", "extra_", "jump_")) or k == "gloss_head"}}
    tpl = (COURSE / "tools" / "deck_template.html").read_text(encoding="utf-8")
    data = json.dumps({"meta": meta, "pages": pages, "say": say}, ensure_ascii=False).replace("</", "<\\/")
    html = tpl.replace("__TITLE__", f"Keeleklikk tund {n} (arhiiv)" if extra else f"Eesti keel – tund {n}").replace("__DATA__", data)
    (out / "index.html").write_text(html, encoding="utf-8")
    size = sum(f.stat().st_size for f in (out / "a").glob("*.mp3"))
    print(f"deck lesson {n}: {len(pages)} pages, {len(list((out / 'a').glob('*.mp3')))} audio files, {size / 1e6:.1f} MB")


if __name__ == "__main__":
    main()
