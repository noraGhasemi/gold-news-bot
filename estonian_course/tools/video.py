"""Build and verify one lesson video (format 3).

Usage: python3 video.py <lesson_number> <work_dir>
Reads:  lessons/lessonNN.json, review/lessonNN.json (optional), ui.json
Writes: videos/lessonNN.mp4, videos/lessonNN_timeline.json

Sections: grammar rules first (explanation, formula examples) -> [review words] -> new words -> work words -> text.
Word slide audio:    0.8 s | word | 4.0 s | word | 1.5 s | sentence | 2.0 s
Text slide audio:    0.8 s | sentence | 2.5 s
Grammar slide audio: 0.8 s | example | 3.0 s
Title slides: 2.5 s silence; explanation slides: silent reading time by text length.

All speech is at normal speed (slowing the neural voice down degraded its quality).
Sentences are read word by word: every word is synthesised on its own and words are
joined with exactly 0.5 s of silence (cutting a fluent sentence at word boundaries
would clip sounds, and comma-separated input did not pause reliably).
Every word is sent as a one-word sentence ("Jää.") because bare lowercase input can
collapse long vowels/consonants; each clip's durations from the TTS are checked for that.
Every segment is padded to whole video frames.
"""
import base64
import hashlib
import json
import re
import subprocess
import sys
import time
import urllib.request
import wave
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))

COURSE = Path(__file__).resolve().parent.parent
API_URL = "https://api.tartunlp.ai/text-to-speech/v2/verbose"
SPEAKER = "mari"
SPEED = 1.0
SLOW_SPEED = 0.7  # the voice's own slow mode: speech about 1.35x longer
SR, FPS = 44100, 30
SPF = SR // FPS
WORD_GAP, SENT_GAP, INWORD_GAP = 1.0, 1.0, 0.25
REPEAT_GAP = 1.0  # between the two readings of the same sentence
STEP_GAP = 2.0  # format 6: between slow and normal readings, and between word and sentence
SLOW_WORD_GAP = 0.5  # slow reading of a phrase or sentence: one word at a time, 0.5 s apart
TRIM_DB, TRIM_MARGIN = -50.0, 0.01
MIN_LONG_RATIO = 0.35
TOKEN = re.compile(r"[0-9A-Za-zÕÄÖÜõäöüŠšŽž]+(?:[-'][0-9A-Za-zÕÄÖÜõäöüŠšŽž]+)*")


def run(cmd, **kw):
    return subprocess.run(cmd, check=True, capture_output=True, **kw)


# ---------- TTS ----------
def tts_form(word: str, end: str = ".") -> str:
    """Text sent to TTS for one word or a fixed phrase: capitalised one-word sentence."""
    w = word.strip()
    w = w[0].upper() + w[1:]
    return w if w[-1] in ".!?…" else w + end


def sentence_tokens(sentence: str):
    """TTS texts for reading a sentence word by word; the last word keeps ? or !."""
    toks = TOKEN.findall(sentence)
    final = "?" if sentence.rstrip().endswith("?") else ("!" if sentence.rstrip().endswith("!") else ".")
    return [tts_form(t, final if i == len(toks) - 1 else ".") for i, t in enumerate(toks)]


def collapsed(norm, frames):
    bad = []
    for i in range(1, len(norm)):
        a, b = norm[i - 1], norm[i]
        if a == b and a.isalpha():
            lo, hi = sorted((frames[i - 1], frames[i]))
            if hi > 0 and lo / hi < MIN_LONG_RATIO:
                bad.append(f"{a}{b} {frames[i - 1]:.0f}/{frames[i]:.0f}")
    return bad


LETTER_GA = re.compile(r"\b([A-Za-zÕÄÖÜõäöüŠšŽž])-ga\b")


def spoken(text: str) -> str:
    """Text as the voice must get it. A letter with -ga ("e-ga" = with an e) is read by the TTS normaliser as the
    letter name alone ("ee"), dropping -ga; written as one word ("eega") it is read in full."""
    return LETTER_GA.sub(lambda m: m.group(1) + m.group(1).lower() + "ga", text)


def tts(text, cache: Path, speed: float = SPEED):
    """Return (wav path, info dict) from the TartuNLP verbose endpoint (audio + durations)."""
    key = "v" + hashlib.sha1(f"{SPEAKER}|{speed}|{spoken(text)}".encode("utf-8")).hexdigest()[:16]
    wav, meta = cache / f"{key}.wav", cache / f"{key}.json"
    if wav.exists() and meta.exists():
        return wav, json.loads(meta.read_text(encoding="utf-8"))
    body = json.dumps({"text": spoken(text), "speaker": SPEAKER, "speed": speed}).encode("utf-8")
    for attempt in range(6):
        try:
            req = urllib.request.Request(API_URL, data=body, method="POST",
                                         headers={"Content-Type": "application/json", "Accept": "application/json"})
            with urllib.request.urlopen(req, timeout=180) as r:
                d = json.loads(r.read())
            audio = base64.b64decode(d["audio"])
            if audio[:4] != b"RIFF":
                raise RuntimeError("no WAV audio in response")
            wav.write_bytes(audio)
            info = {"text": text, "normalized_text": d["normalized_text"], "duration_frames": d["duration_frames"]}
            meta.write_text(json.dumps(info, ensure_ascii=False), encoding="utf-8")
            time.sleep(0.5)
            return wav, info
        except Exception as exc:  # network errors, HTTP 408/5xx, bad payload: retry
            print(f"  retry {attempt + 1} for {text!r}: {exc}", flush=True)
            time.sleep(4 * (attempt + 1))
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
def say_word(et):
    return [("tts", tts_form(et))]


def say_sentence(s):
    out = []
    for i, t in enumerate(sentence_tokens(s)):
        if i:
            out.append(("sil", INWORD_GAP))
        out.append(("tts", t))
    return out


def page_cells(pg):
    """Estonian strings of a grammar page table, in reading order."""
    t, out = pg.get("table"), []
    if not t:
        return out
    for row in t["rows"]:
        for kind, cell in zip(t["cols"], row):
            if kind == "et" and TOKEN.search(cell):
                out.append(cell)
            elif kind == "ex":
                out.append(cell[0])
    return out


class Glossary(dict):
    """key -> Persian meaning; .en holds the English meaning of the same keys (may be missing)."""
    en: dict


def make_glossary(les):
    """Meaning of every word form the lesson uses: headwords, opposites, plus the lesson's own gloss list."""
    g, en = Glossary(), {}
    for w in les["words"] + les.get("work", []) + les.get("extra", []):
        # phrase cards are keyed by their words, without punctuation
        key = " ".join(TOKEN.findall(w[1])).lower() or w[1].lower()
        g[key] = w[2]
        if len(w) >= 7 and isinstance(w[5], str):
            en[key] = w[5]
        if isinstance(w[-1], dict):
            g[w[-1]["opp"].lower()] = w[-1]["opp_fa"]
            en[w[-1]["opp"].lower()] = w[-1].get("opp_en", "")
    g.update(les.get("gloss", {}))
    en.update(les.get("gloss_en", {}))
    g.en = en
    return g


def gloss_for(texts, known, glossary, on_page=()):
    """Words in texts that have not been taught before this page: [[et, pron, meaning], ...]."""
    from translit import pron
    out = []
    for s in texts:
        covered = set()
        flat = " " + " ".join(TOKEN.findall(s)).lower() + " "
        for key in glossary:
            if " " in key and f" {key.lower()} " in flat:
                covered.update(t.lower() for t in TOKEN.findall(key))
                if key.lower() not in known and key.lower() not in on_page and \
                        not {t.lower() for t in TOKEN.findall(key)} <= set(on_page) and key not in out:
                    out.append(key)
        for t in TOKEN.findall(s):
            k = t.lower()
            if k in covered or k in known or k in on_page:
                continue
            key = t if t in glossary else k
            if key not in glossary:
                raise SystemExit(f"no gloss for {t!r} in {s!r}")
            if key not in out:
                out.append(key)
    for key in out:
        if key[0].isupper():
            known.add(key.lower())  # names: explain once
    # parentheses inside a meaning would nest inside the page's own parentheses
    en = getattr(glossary, "en", {})
    return [[k, pron(k), re.sub(r"\s*\((.*?)\)", r"، \1", glossary[k]), re.sub(r"\s*\((.*?)\)", r", \1", en.get(k, ""))]
            for k in out]


def earlier_rows(n: int, folder=None):
    """Word rows of the format-8 lessons before lesson n, in the lesson's own folder (lessons/ or an archive)."""
    rows = []
    for f in sorted(Path(folder or COURSE / "lessons").glob("lesson*.json")):
        o = json.load(open(f, encoding="utf-8"))
        if o.get("format") == 8 and o["num"] < n:
            rows += o["words"] + o.get("extra", []) + o.get("work", [])
    return rows


def earlier_known(n: int, folder=None):
    """Word forms taught in earlier format-5/6 lessons (headwords, opposites, taught forms, page forms, names)."""
    known = set()
    for f in sorted(Path(folder or COURSE / "lessons").glob("lesson*.json")):
        o = json.load(open(f, encoding="utf-8"))
        if o.get("format") not in (5, 6, 7, 8, 9) or o["num"] >= n:
            continue
        for w in o["words"] + o.get("work", []) + o.get("extra", []) + o.get("review", []):
            known.update(t.lower() for t in TOKEN.findall(w[1]))
            if isinstance(w[-1], dict):
                known.update(t.lower() for t in TOKEN.findall(w[-1]["opp"]))
        known.update(x.lower() for x in o.get("taught_forms", []))
        for pg in o.get("grammar", {}).get("pages", []):
            known.update(x.lower() for x in pg.get("teaches", []))
        for k in o.get("gloss", {}):
            known.update(t.lower() for t in TOKEN.findall(k))
    return known


NORMAL_GAP = 1.0  # between the two normal-speed readings of the same word or sentence


GROUP_PAGE = 8  # at most this many words on one group page


def group_pages(les):
    """Format 8 pages: lists of word rows. With "groups", each group is shown as its explicit "pages"
    (lists of forms, lesson words or "extra" family words), or its "words" split into pages of at most
    GROUP_PAGE; without groups, one word per page. Returns [(group or None, part, parts, rows)]."""
    rows = {w[1]: w for w in les["words"] + les.get("extra", []) + les.get("review", []) + les.get("work", [])}
    if not les.get("groups"):
        return [(None, 1, 1, [w]) for w in les["words"]]
    out = []
    for g in les["groups"]:
        if "pages" in g:
            parts = [[rows[x] for x in p] for p in g["pages"]]
        else:
            ws = [rows[x] for x in g["words"]]
            k = -(-len(ws) // GROUP_PAGE)
            size = -(-len(ws) // k)
            parts = [ws[i:i + size] for i in range(0, len(ws), size)]
        out += [(g, j + 1, len(parts), part) for j, part in enumerate(parts)]
    return out


def shown(les, w):
    """What a row shows and reads: a form that is only used inside a fixed phrase ("phrases" in the
    lesson: hommikust -> Tere hommikust!) is shown as the whole phrase. Returns (et, fa, en)."""
    ph = les.get("phrases", {}).get(w[1])
    return (ph[0], ph[1], ph[2]) if ph else (w[1], w[2], w[5])


def opposites(les):
    """Both directions of the lesson's "opposites" map, for the forms that are rows of the lesson."""
    out = {}
    for a, b in les.get("opposites", {}).items():
        out.setdefault(a, b)
        out.setdefault(b, a)
    return out


def lemmas(forms):
    """Vabamorf lemmas of each word form (all readings, without disambiguation)."""
    from estnltk.vabamorf.morf import Vabamorf
    out = {}
    for r in Vabamorf.instance().analyze(list(forms), disambiguate=False):
        out[r["text"]] = {a["lemma"].lower() for a in r["analysis"]}
    return out


def base_rows(les):
    """Rows of the lessons a format-9 lesson builds on (the learner already knows these words)."""
    rows = []
    for rel in les.get("known_base", []):
        o = json.load(open(COURSE / rel, encoding="utf-8"))
        rows += o["words"] + o.get("extra", [])
    return rows


def taught_rows(les):
    """Rows the learner has met before or in this format-9 lesson: base lessons, earlier lessons, this one."""
    rows = base_rows(les)
    for f in sorted((COURSE / "lessons").glob("lesson*.json")):
        o = json.load(open(f, encoding="utf-8"))
        if o.get("format") == 9 and o["num"] < les["num"]:
            rows += o["words"] + o.get("extra", [])
    return rows + les["words"] + les.get("extra", [])


def theme_knowledge(les, ui, known, glossary):
    """Format 9: base words count as known; a sentence word that is another form of a taught word
    (restorani from restoran) gets an automatic note naming the taught form, unless the lesson glosses it."""
    for w in base_rows(les):
        known.update(t.lower() for t in TOKEN.findall(w[1]))
    rows = taught_rows(les)
    forms = {w[1].lower(): w for w in rows if len(TOKEN.findall(w[1])) == 1}
    sents = [w[3] for w in les["words"] + les.get("extra", []) + les.get("review", []) if w[3]]
    toks = {t for s in sents for t in TOKEN.findall(s)}
    need = sorted({t for t in toks if t.lower() not in forms and t.lower() not in glossary and t not in glossary})
    if not need:
        return
    lem = lemmas(need + sorted(forms))
    by_lemma = {}
    # a taught form that is itself the lemma wins, then forms with one reading, then ambiguous ones (veel/vesi)
    for f in forms:
        by_lemma.setdefault(f, f)
    for f in sorted(forms, key=lambda f: len(lem.get(f, ())) != 1):
        for l in lem.get(f, ()):
            by_lemma.setdefault(l, f)
    for t in need:
        base = next((by_lemma[l] for l in sorted(lem.get(t, ())) if l in by_lemma), None)
        if base:
            w = forms[base]
            # the meaning is on the taught word's own card; the note only names it
            glossary[t.lower()] = ui["form_of"].format(base)
            glossary.en[t.lower()] = ui["form_of_en"].format(base)


def note_item(note, ui, pron):
    """An explanation page: heading, Persian lines, optional table whose "ex" cells
    [et, fa, en] are read aloud twice each at normal speed."""
    table = None
    plan = [("sil", 0.8)]
    if note.get("table"):
        t = note["table"]
        rows = []
        for row in t["rows"]:
            out = []
            for kind, cell in zip(t["cols"], row):
                if kind == "ex":
                    out.append({"et": cell[0], "pron": pron(cell[0]) if cell[0] else "", "fa": cell[1],
                                "en": cell[2] if len(cell) > 2 else ""})
                    if cell[0]:
                        plan += [("tts", cell[0]), ("sil", NORMAL_GAP + 0.3), ("tts", cell[0]), ("sil", STEP_GAP)]
                else:
                    out.append(cell)
            rows.append(out)
        table = {"head": t["head"], "cols": t["cols"], "rows": rows}
    if len(plan) == 1:
        plan = [("sil", round(6 + 0.07 * sum(len(x) for x in note.get("p", []) + note.get("p2", [])), 1))]
    slide = {"type": "lesson", "h": note["h"], "p": note.get("p", []), "p2": note.get("p2", []), "table": table,
             "tag": note.get("tag", ui.get("grammar_tag", "")), "gloss": []}
    return {"slide": slide, "plan": plan, "kind": "lesson"}


def noun_table(et, forms, ui, pron):
    """The singular and plural forms of a work word, under its sentence: [[form, label key], ...]."""
    rows = [[f, pron(f), ui[k]] for f, k in forms]
    return {"key": "n:" + et, "head": et, "head_fa": ui["forms_head"], "parts": [["", rows]], "open": True}


def word_list(les, ui, items, pron):
    """The first pages of a lesson: every word it teaches, Keeleklikk words first (in the order of the cards),
    then the work words, each with its Persian meaning; the learner taps a word to hear it."""
    groups = group_pages(les)
    work = {w[1] for w in les.get("work", [])}
    kk = [w for _, _, _, ws in groups for w in ws if w[1] not in work]
    wk = [w for _, _, _, ws in groups for w in ws if w[1] in work]
    extra = {w[1] for w in les.get("extra", [])}
    merged = les.get("merged", {})
    kk = [w for w in kk if w[1] not in merged]

    def row(w):
        et, fa, _ = shown(les, w)
        return {"et": et, "pron": pron(et), "fa": fa, "x": w[1] in extra,
                "s_et": w[3], "s_pron": pron(w[3]) if w[3] else "", "s_fa": w[4]}
    n_x = sum(w[1] in extra for w in kk)
    head = ui["list_kk"].format(les["unit"], len(kk) - n_x) + (ui["list_extra"].format(n_x) if n_x else "")
    parts = [(head, kk, "kk")] + ([(ui["list_work"].format(len(wk)), wk, "work")] if wk else [])
    cats = les.get("list_cats")
    pages = []
    for h, ws, key in parts:
        if not cats:
            pages.append({"head": h, "sections": [{"h": "", "rows": [row(w) for w in ws]}]})
            continue
        # Topic groups chosen by hand in the lesson file; every word must sit in exactly one of them.
        by_et = {w[1]: w for w in ws}
        placed = [et for _, ets in cats[key] for et in ets]
        wrong = sorted(set(placed) ^ set(by_et)) + sorted({et for et in placed if placed.count(et) > 1})
        if wrong:
            raise SystemExit(f"list_cats[{key!r}] does not hold every word exactly once: {wrong}")
        sizes = [len(ets) for _, ets in cats[key]]
        k = min(len(sizes), -(-sum(sizes) // 80)) if len(pages) == 0 and len(sizes) > 8 else 1
        # many words: k pages of about 80 words each, every cut at the topic boundary nearest its share
        cuts, run = [], 0
        for i, z in enumerate(sizes[:-1]):
            run += z
            share = sum(sizes) * (len(cuts) + 1) / k
            if len(cuts) < k - 1 and run + sizes[i + 1] / 2 >= share:
                cuts.append(i + 1)
        chunks = [cats[key][a:b] for a, b in zip([0] + cuts, cuts + [len(sizes)])]
        n = 0
        for chunk in chunks:
            secs = []
            for ch, ets in chunk:
                rs = []
                for et in ets:
                    n += 1
                    rs.append(dict(row(by_et[et]), n=n))
                secs.append({"h": f"{ch} ({len(rs)})", "rows": rs})
            pages.append({"head": h, "sections": secs, "cats": True})
    for i, pg in enumerate(pages):
        items.append({"slide": dict(pg, type="list", title_fa=ui["list_title"], note_fa=ui["list_note"],
                                    tag=ui["list_tag"], part=f"{i + 1} / {len(pages)}"),
                      "plan": [("sil", 1.0)], "kind": "list"})


def format8(les, ui, items, known, glossary, title, pron):
    """Format 8: every Keeleklikk word form, one card each or grouped by topic.

    A word row holds the word and, where there is one, a sentence (Keeleklikk's own, or a made one
    that only uses words shown before it, marked "own"). Audio per word: the word twice, then the
    sentence twice, all at normal speed; on a group page the rows are read in order and a "mark"
    in the plan tells the deck which row is being read. The lesson ends with the typing test.
    """
    words, extra, work = les["words"], les.get("extra", []), les.get("work", [])
    extra_forms = {w[1] for w in extra}
    opp = opposites(les)
    count = f"{len(words)} + {len(extra)}" if extra else f"{len(words)}"
    review_forms = {w[1] for w in les.get("review", [])}
    word_list(les, ui, items, pron)
    title(ui["words_title"], "Uued sõnad", f"{count} {ui['words_unit']}" + (f" + {len(work)} {ui['work_unit']}" if work else ""))
    pages = group_pages(les)
    order = []
    from breakdown import Breakdown
    card_rows = (taught_rows(les) if les.get("format") == 9 else
                 earlier_rows(les["num"], les.get("_folder")) + les["words"] + les.get("extra", []) + les.get("review", [])
                 + les.get("work", []))
    cards = {}
    for w in card_rows:
        cards.setdefault(" ".join(TOKEN.findall(w[1])).lower() or w[1].lower(), w[2])
    for k, v in les.get("gloss", {}).items():  # not the automatic "form of" notes: those name a base form
        cards.setdefault(k.lower(), v)
    explain, missing = Breakdown(cards, list(cards)), []
    for pi, (g, part, parts, ws) in enumerate(pages, 1):
        here = {t.lower() for w in ws for t in TOKEN.findall(w[1])}
        rows, plan, sents = [], [("sil", 0.8)], []
        merged = les.get("merged", {})
        for r, w in enumerate(w for w in ws if w[1] not in merged):
            emo, form, _, s_et, s_fa, _, s_en, src = w[:8]
            et, fa, en = shown(les, w)
            order.append(w)
            word_tts = tts_form(et)
            rows.append({"emoji": emo, "et": et, "pron": pron(et), "fa": fa, "en": en,
                         "sent_et": s_et, "sent_pron": pron(s_et) if s_et else "", "sent_fa": s_fa,
                         "sent_en": s_en, "sent_src": src, "extra": form in extra_forms, "review": form in review_forms,
                         "work": w in work,
                         "opp_et": opp.get(form, ""), "opp_pron": pron(opp[form]) if form in opp else ""})
            plan += [("mark", r), ("tts", word_tts), ("sil", NORMAL_GAP), ("tts", word_tts), ("sil", STEP_GAP)]
            if s_et:
                rows[-1]["bd"], miss = explain(s_et)
                missing += [(t, s_et) for t in miss]
                if form in les.get("work_forms", {}):
                    rows[-1]["bd"]["tables"].append(noun_table(form, les["work_forms"][form], ui, pron))
                plan += [("tts", s_et), ("sil", NORMAL_GAP + 0.3), ("tts", s_et), ("sil", STEP_GAP)]
                sents.append(s_et)
        gloss = gloss_for(sents, known, glossary, here)
        known.update(here)
        if les.get("format") == 9:
            known.update(k.lower() for k, *_ in gloss)  # a note is shown once, where the form first appears
        counter = f"{pi} / {len(pages)}"
        if g is None:
            slide = dict(rows[0], type="word", counter=counter, tag="", gloss=gloss)
            items.append({"slide": slide, "kind": "word", "plan": [x for x in plan if x[0] != "mark"]})
        else:
            slide = {"type": "group", "title_fa": g["fa"], "title_et": g["et"], "title_en": g["en"],
                     "part": f"{part} / {parts}" if parts > 1 else "", "rows": rows, "gloss": gloss,
                     "counter": counter, "tag": g["fa"]}
            items.append({"slide": slide, "kind": "group", "plan": plan})
        # explanation slides at the place of a Keeleklikk grammar video (learner, 2026-12-26)
        for note in les.get("notes", []):
            if ws and note["after"] == ws[-1][1]:
                items.append(note_item(note, ui, pron))
    if missing:
        raise SystemExit(f"no meaning for these sentence words (add a card, gloss or forms.json entry): {missing}")
    quiz = [dict(zip(("et", "fa", "en"), shown(les, w)), emoji=w[0]) for w in order]
    title(ui["quiz_title"], "Kirjuta!", ui["quiz_sub"])
    items.append({"slide": {"type": "quiz", "items": quiz, "tag": ui["quiz_tag"]}, "plan": [], "kind": "quiz"})
    return items


def build_items(n: int, lesson_file=None, title_override=None):
    from translit import pron
    les = json.load(open(lesson_file or COURSE / "lessons" / f"lesson{n:02d}.json", encoding="utf-8"))
    les["_folder"] = str(Path(lesson_file).parent) if lesson_file else None
    ui = json.load(open(COURSE / "ui.json", encoding="utf-8"))
    syl = {m["num"]: m for m in json.load(open(COURSE / "syllabus.json", encoding="utf-8"))["lessons"]}
    rev_path = COURSE / "review" / f"lesson{n:02d}.json"
    review = json.load(open(rev_path, encoding="utf-8")) if rev_path.exists() else []
    items = []
    known = earlier_known(n, les["_folder"])
    glossary = make_glossary(les)

    def title(title_fa, title_et="", sub_fa=""):
        items.append({"slide": {"type": "title", "title_fa": title_fa, "title_et": title_et, "sub_fa": sub_fa},
                      "plan": [("sil", 2.5)], "kind": "title"})

    def slow_words(text):
        # slow mode; a phrase or sentence is read one word at a time with SLOW_WORD_GAP between words
        toks = sentence_tokens(text)
        if len(toks) <= 1:
            return [("slow", tts_form(text))]
        out = []
        for i, t in enumerate(toks):
            out += ([("sil", SLOW_WORD_GAP)] if i else []) + [("slow", t)]
        return out

    def twice(sentence):
        # first reading slow and word by word, then natural speed
        return slow_words(sentence) + [("sil", STEP_GAP), ("tts", sentence)]

    def word_twice(w):
        return slow_words(w) + [("sil", STEP_GAP), ("tts", tts_form(w))]


    def word(w, counter, tag=""):
        emo, et, fa, s_et, s_fa = w[:5]
        en, s_en = (w[5], w[6]) if len(w) >= 7 and isinstance(w[6], str) else ("", "")
        opp = w[-1] if isinstance(w[-1], dict) else None
        slide = {"type": "word", "emoji": emo, "et": et, "pron": pron(et), "fa": fa, "en": en, "sent_et": s_et,
                 "sent_pron": pron(s_et), "sent_fa": s_fa, "sent_en": s_en, "counter": counter, "tag": tag}
        plan = [("sil", 0.8)] + word_twice(et) + [("sil", STEP_GAP)] + twice(s_et)
        here = {t.lower() for t in TOKEN.findall(et)} | {" ".join(TOKEN.findall(et)).lower()}
        if opp:
            slide["opp"] = dict(opp, opp_pron=pron(opp["opp"]), sent_pron=pron(opp["sent_et"]))
            plan += [("sil", 3.0)] + word_twice(opp["opp"]) + [("sil", STEP_GAP)] + twice(opp["sent_et"])
            here |= {t.lower() for t in TOKEN.findall(opp["opp"])}
        slide["gloss"] = gloss_for([s_et] + ([opp["sent_et"]] if opp else []), known, glossary, here)
        known.update(here)
        plan += [("sil", 2.0)]
        items.append({"slide": slide, "kind": "word", "plan": plan})

    meta = dict(zip(("title_et", "title_fa"), title_override)) if title_override else syl[n]
    title(f"{ui['lesson']} {n}", meta["title_et"], meta["title_fa"])
    if les.get("format") == 9:
        theme_knowledge(les, ui, known, glossary)
    if les.get("format") in (8, 9):
        return format8(les, ui, items, known, glossary, title, pron)
    g = les["grammar"]
    title(ui["grammar_title"], "Grammatika", g["title_fa"])
    for pg in g.get("pages", []):
        cells = page_cells(pg)
        teach = {t.lower() for t in pg.get("teaches", [])}
        table = None
        if pg.get("table"):
            t = pg["table"]
            rows = []
            for row in t["rows"]:
                out = []
                for kind, cell in zip(t["cols"], row):
                    if kind == "et":
                        out.append({"et": cell, "pron": pron(cell) if cell else ""})
                    elif kind == "ex":
                        out.append({"et": cell[0], "pron": pron(cell[0]), "fa": cell[1],
                                    "en": cell[2] if len(cell) > 2 else ""})
                    else:
                        out.append(cell)
                rows.append(out)
            table = {"head": t["head"], "cols": t["cols"], "rows": rows}
        # words in example cells carry their own meaning in the table, so they need no note
        shown = {t.lower() for r in pg.get("table", {}).get("rows", [])
                 for k, c in zip(pg["table"]["cols"], r) if k == "ex" for t in TOKEN.findall(c[0])} if pg.get("table") else set()
        if pg.get("table") and "fa" in pg["table"]["cols"]:
            # a table with a meaning column explains its own Estonian cells
            shown |= {t.lower() for r in pg["table"]["rows"]
                      for k, c in zip(pg["table"]["cols"], r) if k == "et" for t in TOKEN.findall(c)}
        slide = {"type": "lesson", "h": pg["h"], "p": pg.get("p", []), "p2": pg.get("p2", []), "table": table,
                 "tag": ui["grammar_tag"], "gloss": gloss_for(cells, known, glossary, teach | shown)}
        known.update(teach)
        plan = [("sil", 0.8)]
        for c in cells:
            plan += slow_words(c) + [("sil", WORD_GAP), ("tts", tts_form(c)), ("sil", STEP_GAP)]
        if not cells:
            plan = [("sil", round(5 + 0.07 * sum(len(x) for x in pg.get("p", []) + pg.get("p2", [])), 1))]
        items.append({"slide": slide, "plan": plan, "kind": "lesson"})
    expl = [] if g.get("pages") else g.get("explain_fa", [])
    for i in range(0, len(expl), 2):
        chunk = expl[i:i + 2]
        secs = round(5 + 0.07 * sum(len(x) for x in chunk), 1)
        items.append({"slide": {"type": "explain", "title_fa": g["title_fa"], "lines": chunk, "tag": ui["grammar_tag"]},
                      "plan": [("sil", secs)], "kind": "explain"})
    for i, ex in enumerate(g["examples"], 1):
        et, fa, en = ex[0], ex[1], (ex[2] if len(ex) > 2 else "")
        items.append({"slide": {"type": "grammar", "title_fa": g["title_fa"], "formula_fa": g["formula_fa"],
                                "et": et, "pron": pron(et), "fa": fa, "en": en, "counter": f"{i} / {len(g['examples'])}",
                                "tag": ui["grammar_tag"], "gloss": gloss_for([et], known, glossary)},
                      "plan": [("sil", 0.8)] + twice(et) + [("sil", 3.0)], "kind": "grammar"})
    if review:
        title(ui["review_title"], "Kordamine", ui["review_sub"])
        for i, w in enumerate(review, 1):
            word(w, f"{i} / {len(review)}", ui["review_tag"])
    n_words = len(les["words"]) + sum(isinstance(w[-1], dict) for w in les["words"])
    title(ui["words_title"], "Uued sõnad", f"{n_words} {ui['words_unit']}")
    for i, w in enumerate(les["words"], 1):
        word(w, f"{i} / {len(les['words'])}")
    work = les.get("work", [])
    if work:
        title(ui["work_title"], "Pitsabaaris", ui["work_sub"])
        for i, w in enumerate(work, 1):
            word(w, f"{i} / {len(work)}", ui["work_tag"])
    txt = les["text"]
    title(ui["text_title"], txt["title_et"], txt["title_fa"])
    for i, row in enumerate(txt["sentences"], 1):
        et, fa = row[0], row[1]
        en = row[2] if len(row) > 2 else ""
        items.append({"slide": {"type": "text", "et": et, "pron": pron(et), "fa": fa, "en": en,
                                "counter": f"{i} / {len(txt['sentences'])}", "tag": ui["text_tag"],
                                "gloss": gloss_for([et], known, glossary)},
                      "plan": [("sil", 0.8)] + twice(et) + [("sil", 2.5)], "kind": "text"})
    # writing test: the meaning is shown, the learner types the Estonian word (format 7 and later)
    if les.get("format", 0) >= 7:
        quiz = [{"emoji": w[0], "et": w[1], "fa": w[2], "en": w[5] if len(w) >= 7 else ""} for w in les["words"]]
        title(ui["quiz_title"], "Kirjuta!", ui["quiz_sub"])
        items.append({"slide": {"type": "quiz", "items": quiz, "tag": ui["quiz_tag"]}, "plan": [], "kind": "quiz"})
    return items


# ---------- build ----------
def main():
    n, work = int(sys.argv[1]), Path(sys.argv[2])
    for d in ("tts_cache", "clips", f"slides_{n:02d}", f"segs_{n:02d}"):
        (work / d).mkdir(parents=True, exist_ok=True)
    items = build_items(n)
    texts = list(dict.fromkeys(x for it in items for k, x in it["plan"] if k == "tts"))
    print(f"lesson {n}: {len(items)} slides, {len(texts)} distinct TTS clips", flush=True)
    clips, pron_bad = {}, []
    for t in texts:
        path, info = tts(t, work / "tts_cache")
        clips[t] = path
        bad = collapsed(info["normalized_text"], info["duration_frames"])
        if bad:
            pron_bad.append(f"{t!r}: collapsed long sound {bad}")
    if pron_bad:
        print("pronunciation check failed:", *pron_bad, sep="\n   ")
        sys.exit(1)
    print("pronunciation length check: all clips OK", flush=True)

    slides_json = work / f"slides_{n:02d}.json"
    slides_json.write_text(json.dumps([it["slide"] for it in items], ensure_ascii=False), encoding="utf-8")
    run(["node", str(COURSE / "tools" / "render_slides.js"), str(slides_json), str(work / f"slides_{n:02d}")])

    audio_parts, timeline, t = [], [], 0.0
    for i, it in enumerate(items):
        pieces, regions, gaps, pos = [], [], [], 0
        for kind, val in it["plan"]:
            if kind == "mark":
                continue
            a = sil(val) if kind == "sil" else load_clip(clips[val], work)
            if kind == "tts":
                regions.append({"text": val, "start": round(pos / SR, 4), "len": round(len(a) / SR, 4)})
            else:
                gaps.append({"start": round(pos / SR, 4), "len": val})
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
                         "regions": regions, "gaps": gaps,
                         "label": it["slide"].get("et") or it["slide"].get("title_fa")})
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
    problems = verify(out, timeline, clips)
    print(f"video {out.name}: {t / 60:.1f} min, verification problems: {len(problems)}")
    for p in problems[:30]:
        print("   ", p)
    sys.exit(1 if problems else 0)


def verify(video: Path, timeline, clips):
    """Check the final MP4: every spoken clip is complete, and every planned pause between
    two spoken pieces is present with the planned length (4.0, 1.5 and 0.5 s gaps)."""
    a = decode(video, SR)
    problems = []
    dur = float(run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(video)], text=True).stdout)
    if abs(dur - sum(x["len"] for x in timeline)) > 0.1:
        problems.append(f"duration mismatch {dur}")
    refs = {}
    for seg in timeline:
        for r in seg["regions"]:
            s0 = seg["start"] + r["start"]
            got = a[int((s0 - 0.03) * SR): int((s0 + r["len"] + 0.03) * SR)]
            if r["text"] not in refs:
                refs[r["text"]] = float(np.sum(decode(clips[r["text"]], SR).astype(np.float64) ** 2))
            ratio = float(np.sum(got.astype(np.float64) ** 2) / max(refs[r["text"]], 1e-9))
            if not 0.85 < ratio < 1.15:
                problems.append(f"slide {seg['i']} {r['text']!r}: energy ratio {ratio:.3f}")
    err = subprocess.run(["ffmpeg", "-i", str(video), "-vn", "-af", "silencedetect=noise=-50dB:d=0.3", "-f", "null", "-"],
                         capture_output=True, text=True).stderr
    detected = list(zip([float(x) for x in re.findall(r"silence_start: ([\d.]+)", err)],
                        [float(x) for x in re.findall(r"silence_end: ([\d.]+)", err)]))
    for seg in timeline:
        if not seg["regions"]:
            continue
        first = seg["start"] + seg["regions"][0]["start"]
        last_end = seg["start"] + seg["regions"][-1]["start"] + seg["regions"][-1]["len"]
        expected = [g["len"] for g in seg["gaps"]
                    if first + 0.01 < seg["start"] + g["start"] < last_end - 0.01]
        inside = [round(y - x, 2) for x, y in detected if x > first + 0.02 and y < last_end - 0.02]
        ok = len(inside) == len(expected) and all(abs(d - e - 0.02) <= 0.07 for d, e in zip(inside, expected))
        if not ok:
            problems.append(f"slide {seg['i']} {seg['label']!r}: pauses {inside} expected {expected}")
    return problems


if __name__ == "__main__":
    main()
