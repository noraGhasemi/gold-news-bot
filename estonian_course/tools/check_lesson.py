"""Validate a lesson JSON file.

Checks: structure, required fields, and every Estonian token against the
Vabamorf spellchecker (estnltk). Unknown tokens are reported.
Note: this catches non-words and misspellings, not all grammar errors.

Usage: python3 check_lesson.py <lesson.json> [...]
Exit code 1 if any problem is found.
"""
import json
import re
import sys
from pathlib import Path

from estnltk.vabamorf.morf import Vabamorf

VM = Vabamorf.instance()
# Proper names used in example sentences that the analyser may not know.
ALLOWED = {"Anna", "Mari", "Jüri", "Tamm", "Kask", "Nora", "Mart", "Peeter", "Kati", "Liisa", "Jaan", "Tiit", "Peetri", "Pizza", "Tallinn", "Mere"}


def et_tokens(s):
    return re.findall(r"[A-Za-zÕÄÖÜõäöüŠšŽž]+(?:-[A-Za-zÕÄÖÜõäöüŠšŽž]+)*", s)


def unknown(tokens):
    # a letter with the -ga ending ("e-ga" = with an e) is Keeleklikk's spelling notation (unit 2.4)
    toks = [t for t in tokens if t not in ALLOWED and not re.fullmatch(r"[A-Za-zÕÄÖÜõäöüŠšŽž]-ga", t)]
    if not toks:
        return []
    # spellcheck is strict; analyze() guesses forms even for non-words.
    res = VM.spellcheck(toks, suggestions=True)
    return [(t, r["suggestions"][:3]) for t, r in zip(toks, res) if not r["spelling"]]


def taught_forms(path, lesson):
    """Every word form the learner has been taught up to and including this lesson."""
    forms = set()
    for other in sorted(Path(path).parent.glob("lesson*.json")):
        o = json.load(open(other, encoding="utf-8"))
        if o.get("format") not in (5, 6, 7) or o["num"] > lesson["num"]:
            continue
        if o.get("format") == 7:
            forms.update(kk_range_tokens(o))
            for pg in o["grammar"].get("pages", []):
                forms.update(t.lower() for t in pg.get("teaches", []))
        for w in o["words"] + o.get("work", []):
            forms.update(t.lower() for t in et_tokens(w[1]))
            if isinstance(w[-1], dict):
                forms.update(t.lower() for t in et_tokens(w[-1]["opp"]))
        forms.update(f.lower() for f in o.get("taught_forms", []))
    return forms


KK = Path(__file__).resolve().parent.parent / "keeleklikk" / "order.json"


def kk_entries(lesson):
    """Keeleklikk dictionary entries (course order) this lesson covers."""
    entries = json.load(open(KK, encoding="utf-8"))["entries"]
    return entries[lesson["kk"]["from"]:lesson["kk"]["to"] + 1]


def norm(s):
    return " ".join(et_tokens(s)).lower()


def kk_range_tokens(lesson):
    """Every word form in the Keeleklikk entries of this lesson (headwords and phrases)."""
    return {t.lower() for e in kk_entries(lesson) if not e["name"] for t in et_tokens(e["head"])}


def all_sentences(lesson):
    out = [w[3] for w in lesson["words"]] + [e[0] for e in lesson["grammar"]["examples"]]
    return out + [t[0] for t in lesson["text"]["sentences"]]


def format7(path, lesson):
    """Keeleklikk order, no repeats, every untaught word has a note."""
    problems = []
    lessons = {}
    for other in sorted(Path(path).parent.glob("lesson*.json")):
        o = json.load(open(other, encoding="utf-8"))
        if o.get("format") == 7:
            lessons[o["num"]] = o
    prev = lessons.get(lesson["num"] - 1)
    start = prev["kk"]["to"] + 1 if prev else 0
    if lesson["kk"]["from"] != start:
        problems.append(f"Keeleklikk range must start at entry {start}, starts at {lesson['kk']['from']}")
    entries = kk_entries(lesson)
    heads = {norm(e["head"]) for e in entries if not e["name"]}
    names = {t for e in entries if e["name"] for t in et_tokens(e["head"])}
    cards = [norm(w[1]) for w in lesson["words"]]
    if len(cards) != 50:
        problems.append(f"format 7 needs 50 word cards, has {len(cards)}")
    for w in lesson["words"]:
        if norm(w[1]) not in heads:
            problems.append(f"card {w[1]!r} is not a Keeleklikk entry of this lesson's range")
    sents = all_sentences(lesson)
    sent_norm = [norm(s) for s in sents]
    for e in entries:
        h = norm(e["head"])
        if e["name"] or h in cards:
            continue
        if not any(f" {h} " in f" {s} " for s in sent_norm):
            problems.append(f"Keeleklikk entry {e['head']!r} is neither a card nor inside a sentence")
    dup = sorted({s for s in sents if sents.count(s) > 1})
    if dup:
        problems.append(f"repeated sentences in this lesson: {dup}")
    for num, o in lessons.items():
        if num >= lesson["num"]:
            continue
        again = sorted(set(sents) & set(all_sentences(o)))
        if again:
            problems.append(f"sentences already used in lesson {num}: {again}")
        same = sorted({w[1] for w in lesson["words"]} & {w[1] for w in o["words"]})
        if same:
            problems.append(f"cards already in lesson {num}: {same}")
    forms = taught_forms(path, lesson) | {t.lower() for t in names}
    gloss = {k.lower() for k in lesson.get("gloss", {})}
    texts = sents + [o for w in lesson["words"] for o in [w[1]]]
    missing = sorted({t for s in texts for t in et_tokens(s)
                      if t.lower() not in forms and t.lower() not in gloss and t not in ALLOWED})
    if missing:
        problems.append(f"untaught words without a note (add to gloss or teach them): {missing}")
    if len(lesson["text"]["sentences"]) < 50:
        problems.append("format 7 text needs at least 50 sentences")
    return problems


# Learner (2026-12-25): no person names in new lessons, not as cards and not in sentences, even where
# Keeleklikk says them. Lessons list the names they leave out in "names_skipped".
PERSON_NAMES = {n.lower() for n in ALLOWED - {"Anna", "Pizza", "Tallinn", "Mere", "Tamm", "Kask"}}  # anna = give! | {"jaan", "ants", "piret", "ülle"}


def no_names(path, lesson):
    names = set(PERSON_NAMES)
    for other in Path(path).parent.glob("lesson*.json"):
        names.update(n.lower() for n in json.load(open(other, encoding="utf-8")).get("names_skipped", []))
    names.update(n.lower() for n in lesson.get("names_skipped", []))
    bad = []
    for w in lesson["words"] + lesson.get("extra", []) + lesson.get("review", []):
        hits = [t for t in et_tokens(w[1]) + (et_tokens(w[3]) if len(w) > 3 else []) if t.lower() in names and t[:1].isupper()]
        if hits:
            bad.append(f"{w[1]}: {hits}")
    return [f"person names are not taught or used (learner, 2026-12-25): {bad}"] if bad else []


def format8(path, lesson):
    """Every Keeleklikk word form in course order; sentences never repeat; made sentences use only taught words."""
    problems = []
    src = json.load(open(Path(path).parent.parent / lesson["kk_words"]["source"], encoding="utf-8"))["words"]
    order = [w["form"] for w in src]
    lessons = {}
    for other in sorted(Path(path).parent.glob("lesson*.json")):
        o = json.load(open(other, encoding="utf-8"))
        if o.get("format") == 8:
            lessons[o["num"]] = o
    prev = lessons.get(lesson["num"] - 1)
    same_list = prev and prev["kk_words"]["source"] == lesson["kk_words"]["source"]
    start = prev["kk_words"]["to"] + 1 if same_list else 0
    if lesson["kk_words"]["from"] != start:
        problems.append(f"word range must start at {start}, starts at {lesson['kk_words']['from']}")
    # forms an earlier lesson already taught as an extra family word are not cards again
    # (and the work words of earlier lessons: a later Keeleklikk unit does not teach them again)
    taught_extra = {w[1].lower() for num, o in lessons.items() if num < lesson["num"]
                    for w in o.get("extra", []) + o.get("work", [])}
    skipped = {n.lower() for n in lesson.get("names_skipped", [])}
    want = [f.lower() for f in order[lesson["kk_words"]["from"]:lesson["kk_words"]["to"] + 1]
            if f.lower() not in taught_extra and f.lower() not in skipped]
    cards = [w[1].lower() for w in lesson["words"]]
    if cards != want:
        problems.append(f"cards are not the Keeleklikk word forms in order: first difference at "
                        f"{next((i for i, (a, b) in enumerate(zip(cards, want)) if a != b), min(len(cards), len(want)))}")
    if len(cards) != 100 and lesson["kk_words"]["to"] != len(order) - 1:
        problems.append(f"format 8 needs 100 words, has {len(cards)}")
    known = set()
    for num, o in lessons.items():
        if num < lesson["num"]:
            known.update(w[1].lower() for w in o["words"] + o.get("extra", []) + o.get("work", []))
    extra = lesson.get("extra", [])
    work = lesson.get("work", [])
    for w in work:
        if len(w) != 8 or not all(isinstance(x, str) for x in w) or not all(x.strip() for x in w[:7]) or w[7] != "own":
            problems.append(f"work row: expected [emoji, et, fa, s_et, s_fa, en, s_en, 'own'], all filled: {w}")
        elif w[1].lower() in set(cards) | known | {x[1].lower() for x in extra}:
            problems.append(f"work word {w[1]!r} is already a word of this or an earlier lesson")
        if w[1] not in lesson.get("work_forms", {}):
            problems.append(f"work word {w[1]!r} has no singular / plural forms (work_forms)")
    wf = [w[1].lower() for w in work]
    if len(set(wf)) != len(wf):
        problems.append("a work word is listed twice")
    for w in extra:
        if len(w) != 8 or not all(isinstance(x, str) for x in w) or not all(x.strip() for x in w[:3] + [w[5]]):
            problems.append(f"extra row: expected [emoji, et, fa, s_et, s_fa, en, s_en, src]: {w}")
        elif w[1].lower() in set(cards) or w[1].lower() in known:
            problems.append(f"extra word {w[1]!r} is already a card of this or an earlier lesson")
    for a, b in lesson.get("opposites", {}).items():
        forms = {w[1] for w in lesson["words"] + extra}
        if a not in forms or not (b in forms or all(t in forms for t in b.split())):
            problems.append(f"opposite pair {a!r} / {b!r}: both must be words of this lesson")
    gloss = {k.lower() for k in lesson.get("gloss", {})}
    # the order the learner meets the words: Keeleklikk order, or page by page when grouped
    seen_before = {}
    if lesson.get("groups"):
        grouped = [x for g in lesson["groups"] for x in (sum(g["pages"], []) if "pages" in g else g["words"])]
        if sorted(grouped) != sorted(w[1] for w in lesson["words"] + extra + work) or len(set(grouped)) != len(grouped):
            problems.append("groups must hold every word (extra and work word) of the lesson exactly once")
        for g in lesson["groups"]:
            if any(len(p) > 10 for p in g.get("pages", [])):
                problems.append(f"group {g['et']!r}: a page holds more than 10 words")
        sys.path.insert(0, str(Path(__file__).resolve().parent))
        import video
        shown = set(known)
        for _, _, _, ws in video.group_pages(lesson):
            # a card can be a name of several words (Sõpruse puiestee): each of its words is taught with it
            shown |= {w[1].lower() for w in ws} | {t.lower() for w in ws for t in et_tokens(w[1])}
            for w in ws:
                seen_before[w[1]] = set(shown)
    sents = []
    rows = lesson["words"] + extra + work
    merged = lesson.get("merged", {})
    phrases = lesson.get("phrases", {})
    forms_here = {w[1] for w in rows}
    for f, ph in phrases.items():
        if f not in forms_here or len(ph) != 3 or f.lower() not in {t.lower() for t in et_tokens(ph[0])}:
            problems.append(f"phrase for {f!r} must be [phrase containing the form, fa, en]: {ph}")
    for f, host in merged.items():
        if f not in forms_here or host not in phrases or f.lower() not in {t.lower() for t in et_tokens(phrases[host][0])}:
            problems.append(f"merged form {f!r} must sit inside the phrase of {host!r}")
    whole = None
    if lesson.get("list_cats"):
        # (learner, 2026-12-27) the lesson opens with the list of all its words, so a sentence may use any
        # word of the lesson; every word shown has its own everyday sentence, never just the word itself
        whole = known | {w[1].lower() for w in rows} | {t.lower() for w in rows for t in et_tokens(w[1])}
        whole |= {t.lower() for ph in phrases.values() for t in et_tokens(ph[0])}
        for w in rows:
            if w[1] in merged:
                continue
            shown_et = phrases[w[1]][0] if w[1] in phrases else w[1]
            body = re.sub(r"^[A-ZÕÄÖÜŠŽ][a-zõäöüšž ]*: ", "", w[3])
            if not w[3].strip():
                problems.append(f"{shown_et!r} has no sentence (every word in the list needs one)")
            elif norm(body) == norm(shown_et) or norm(body) in {norm(p[0]) for p in phrases.values()}:
                problems.append(f"sentence for {shown_et!r} is only the word or phrase itself: {w[3]!r}")
            elif norm(body) != norm(w[3]):
                problems.append(f"sentence for {shown_et!r} is only a speaker label and a line: {w[3]!r}")
    for i, w in enumerate(rows):
        if i >= len(lesson["words"]) and not seen_before:
            problems.append("extra words need groups (they are shown on their family's page)")
            break
        if len(w) != 8 or not all(isinstance(x, str) for x in w) or not all(x.strip() for x in w[:3] + [w[5]]):
            problems.append(f"word row {i + 1}: expected [emoji, et, fa, s_et, s_fa, en, s_en, src]: {w}")
            continue
        here = whole if whole is not None else seen_before.get(w[1], known | set(cards[:i + 1]))
        if w[3]:
            sents.append(w[3])
            if not (w[4].strip() and w[6].strip() and w[7] in ("kk", "kk_opt", "own")):
                problems.append(f"word row {i + 1}: sentence needs fa, en and source kk/kk_opt/own")
            new = [t for t in et_tokens(w[3]) if t.lower() not in here]
            if w[7] == "own" and [t for t in new if whole is None or t.lower() not in gloss]:
                problems.append(f"made sentence for {w[1]!r} uses words not taught yet: {new}")
            card_words = set(cards) | {t.lower() for c in cards for t in et_tokens(c)}
            missing = [t for t in new if t.lower() not in card_words | {x[1].lower() for x in extra} and t.lower() not in gloss]
            if missing:
                problems.append(f"sentence for {w[1]!r}: no note for {missing}")
    dup = sorted({s for s in sents if sents.count(s) > 1})
    if dup:
        problems.append(f"repeated sentences in this lesson: {dup}")
    for num, o in lessons.items():
        if num < lesson["num"]:
            again = sorted(set(sents) & {w[3] for w in o["words"] + o.get("extra", []) + o.get("work", []) if w[3]})
            if again:
                problems.append(f"sentences already used in lesson {num}: {again}")
    return problems


def format9(path, lesson):
    """Theme series (pizzeria/kitchen): new words only, every word with a new sentence, sentences only with
    words the learner knows (base lessons, earlier pages, other forms of taught words with a note), review rows
    are earlier words with new sentences."""
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import video
    problems = []
    course = Path(path).resolve().parent.parent
    base = video.base_rows(lesson)
    earlier, old_sents = [], set()
    for other in sorted(Path(path).parent.glob("lesson*.json")):
        o = json.load(open(other, encoding="utf-8"))
        if o.get("format") == 9 and o["num"] < lesson["num"]:
            earlier += o["words"] + o.get("extra", [])
            old_sents |= {w[3] for w in o["words"] + o.get("extra", []) + o.get("review", []) if w[3]}
    old_sents |= {w[3] for w in base if w[3]}
    before = {w[1].lower() for w in base + earlier}
    new_rows = lesson["words"] + lesson.get("extra", [])
    review = lesson.get("review", [])
    for w in new_rows + review:
        if len(w) != 8 or not all(isinstance(x, str) for x in w) or not all(x.strip() for x in w[:7]):
            problems.append(f"row needs [emoji, et, fa, s_et, s_fa, en, s_en, src] with a sentence: {w}")
    forms = [w[1].lower() for w in new_rows]
    dup = sorted({f for f in forms if forms.count(f) > 1})
    if dup:
        problems.append(f"words twice in this lesson: {dup}")
    again = sorted(set(forms) & before)
    if again:
        problems.append(f"words already taught before (put them in review instead): {again}")
    lem = video.lemmas(sorted({w[1] for w in new_rows if len(w[1].split()) == 1} | {w[1] for w in base + earlier if len(w[1].split()) == 1}))
    # only unambiguous old forms count (veel is also a form of vesi); family_ok lists deliberate new forms (mida, te)
    old_lemmas = {l for w in base + earlier if len(lem.get(w[1], ())) == 1 for l in lem[w[1]]}
    same = sorted(w[1] for w in new_rows if lem.get(w[1]) and lem[w[1]] <= old_lemmas
                  and w[1].lower() not in before and w[1] not in lesson.get("family_ok", []))
    if same:
        problems.append(f"only another form of a word taught before (teach it as a family row or review): {same}")
    for w in review:
        if w[1].lower() not in {x[1].lower() for x in earlier}:
            problems.append(f"review word {w[1]!r} was not taught in an earlier lesson of this series")
    sents = [w[3] for w in new_rows + review if len(w) > 3 and w[3]]
    d = sorted({x for x in sents if sents.count(x) > 1})
    if d:
        problems.append(f"repeated sentences in this lesson: {d}")
    a = sorted(set(sents) & old_sents)
    if a:
        problems.append(f"sentences already used before: {a}")
    groups = lesson.get("groups", [])
    paged = [x for g in groups for p in g.get("pages", []) for x in p]
    if sorted(paged) != sorted(w[1] for w in new_rows + review) or len(set(paged)) != len(paged):
        problems.append("group pages must hold every word, extra and review row exactly once")
    if any(len(p) > 10 for g in groups for p in g.get("pages", [])):
        problems.append("a page holds more than 10 words")
    for a_, b_ in lesson.get("opposites", {}).items():
        fs = {w[1] for w in new_rows + review}
        if a_ not in fs or b_ not in fs:
            problems.append(f"opposite pair {a_!r} / {b_!r}: both must be rows of this lesson")
    # every sentence word must be known by the time its page is read, or have a note
    ui = json.load(open(course / "ui.json", encoding="utf-8"))
    known = {t.lower() for w in base + earlier for t in video.TOKEN.findall(w[1])}
    glossary = video.make_glossary(lesson)
    video.theme_knowledge(lesson, ui, set(), glossary)
    shown = set(known)
    for _, _, _, ws in video.group_pages(lesson):
        shown |= {t.lower() for w in ws for t in video.TOKEN.findall(w[1])}
        for w in ws:
            for t in video.TOKEN.findall(w[3]):
                if t.lower() not in shown and t.lower() not in glossary and t not in glossary:
                    problems.append(f"sentence for {w[1]!r}: {t!r} is neither taught yet nor noted")
    return problems


def controlled_vocabulary(path, lesson):
    """Teach before use: sentences may only contain taught word forms (or names)."""
    forms = taught_forms(path, lesson)
    sentences = []
    for w in lesson["words"] + lesson.get("work", []):
        sentences.append(w[3])
        if isinstance(w[-1], dict):
            sentences.append(w[-1]["sent_et"])
    sentences += [t[0] for t in lesson["text"]["sentences"]]
    sentences += [e[0] for e in lesson["grammar"]["examples"]]
    for pg in lesson["grammar"].get("pages", []):
        t = pg.get("table")
        for row in (t["rows"] if t else []):
            for kind, cell in zip(t["cols"], row):
                if kind == "et" and cell:
                    sentences.append(cell)
                elif kind == "ex":
                    sentences.append(cell[0])
    bad = {}
    for s in sentences:
        for t in et_tokens(s):
            if t not in ALLOWED and t.lower() not in forms:
                bad.setdefault(t, s)
    return [f"untaught form {t!r} in {s!r}" for t, s in bad.items()]


def lemmas(text):
    """All candidate lemmas (lowercase) of the Estonian tokens in text."""
    toks = [t for t in et_tokens(text)]
    out = set()
    for t, a in zip(toks, VM.analyze(words=toks, guess=True, phonetic=False, compound=True, disambiguate=False)):
        cands = {x["lemma"].lower().replace("=", "").replace("_", "") for x in a["analysis"]} or {t.lower()}
        out.add(frozenset(cands))
    return _flat(out)


def _flat(sets):
    return {l for c in sets for l in c}


def et_strings(lesson):
    for w in lesson["words"] + lesson.get("work", []):
        yield f"word {w[1]}", w[1]
        yield f"sentence of {w[1]}", w[3]
        if isinstance(w[-1], dict):
            yield f"opposite of {w[1]}", w[-1]["opp"]
            yield f"opposite sentence of {w[1]}", w[-1]["sent_et"]
    for t in lesson.get("text", {}).get("sentences", []):
        yield "text", t[0]
    for ex in lesson.get("grammar", {}).get("examples", []):
        yield "grammar", ex[0]
    for pg in lesson.get("grammar", {}).get("pages", []):
        t = pg.get("table")
        if t:
            for row in t["rows"]:
                for kind, cell in zip(t["cols"], row):
                    if kind == "et" and cell:
                        yield f"page {pg['h']}", cell
                    elif kind == "ex":
                        yield f"page {pg['h']}", cell[0]
        for p in pg.get("p", []) + pg.get("p2", []):
            for m in re.findall(r"\[\[(.+?)\]\]", p):
                yield f"page {pg['h']}", m
    for line in lesson.get("dialogue", {}).get("lines", []):
        yield "dialogue", line[1]
    for ex in lesson.get("exercises", []):
        for a in ex.get("answers", []):
            yield "answer", a.split("(")[0].split(";")[0]
    for sec in lesson.get("explain", []):
        for p in sec.get("p", []):
            for m in re.findall(r"\[\[(.+?)\]\]", p):
                yield "explain", m
        for row in sec.get("table", {}).get("rows", []):
            for cell in row:
                for m in re.findall(r"\[\[(.+?)\]\]", cell):
                    yield "table", m


def check(path):
    lesson = json.load(open(path, encoding="utf-8"))
    problems = []
    for i, w in enumerate(lesson["words"] + lesson.get("work", []), 1):
        if lesson.get("format") in (8, 9):
            break  # format 8/9 rows are checked in format8() / format9()
        want = 7 if lesson.get("format", 0) >= 4 else 5
        opp = w[7] if len(w) == want + 1 and isinstance(w[-1], dict) else None
        base = w[:want] if opp else w
        if len(base) != want or not all(isinstance(x, str) and x.strip() for x in base) or \
                (opp is not None and not all(opp.get(k, "").strip() for k in ("opp", "opp_fa", "opp_en", "sent_et", "sent_fa", "sent_en"))):
            problems.append(f"word row {i}: expected {want} non-empty fields: {w}")
    ets = [w[1] for w in lesson["words"]]
    if len(ets) != len(set(ets)):
        problems.append("duplicate words: " + ", ".join(sorted({e for e in ets if ets.count(e) > 1})))
    for where, s in et_strings(lesson):
        # Syllable splits (TE-re) and suffixes (-vad) are teaching notation.
        if re.search(r"[A-ZÕÄÖÜ]{2,}-|-[A-ZÕÄÖÜ]{2,}", s) or s.strip().startswith("-"):
            continue
        # letter pairs such as «ee» illustrate sounds, not words
        toks = [t for t in et_tokens(s) if len(t) > 1 and len(set(t.lower())) > 1]
        bad = unknown(toks)
        if bad:
            problems.append(f"{where}: unknown {bad} in {s!r}")
    fmt = lesson.get("format")
    if fmt in (2, 3, 4):
        need = 35 if fmt == 2 else 40
        if len(lesson["words"]) != need:
            problems.append(f"format {fmt} needs {need} words, has {len(lesson['words'])}")
        sents = [w[3] for w in lesson["words"]]
        dup = sorted({s for s in sents if sents.count(s) > 1})
        if dup:
            problems.append(f"repeated example sentences: {dup}")
        earlier = set()
        for other in sorted(Path(path).parent.glob("lesson*.json")):
            o = json.load(open(other, encoding="utf-8"))
            if o.get("num", 0) < lesson["num"]:
                earlier.update(w[3] for w in o["words"])
        again = sorted(set(sents) & earlier)
        if again:
            problems.append(f"example sentences already used in earlier lessons: {again}")
        if not lesson.get("text", {}).get("sentences") or not lesson.get("grammar", {}).get("examples"):
            problems.append("format 2 needs text and grammar sections")
    if fmt in (3, 4, 5, 6, 7):
        sents_t = lesson["text"]["sentences"]
        if fmt >= 4 and any(len(x) != 3 or not x[2].strip() for x in sents_t):
            problems.append("format 4: every text sentence needs [et, fa, en]")
        n_all = len(lesson["words"]) + len(lesson.get("work", []))
        if len(sents_t) < max(20, n_all):
            problems.append(f"text needs at least {max(20, n_all)} sentences, has {len(sents_t)}")
        text_lemmas = lemmas(" ".join(t[0] for t in sents_t))
        missing = [w[1] for w in lesson["words"] + lesson.get("work", [])
                   if not all(lemmas(t) & text_lemmas for t in et_tokens(w[1]))]
        if missing:
            problems.append(f"words not used in the text: {missing}")
        g = lesson["grammar"]
        if len(g.get("examples", [])) < 8 or not (g.get("explain_fa") or g.get("pages")):
            problems.append("grammar needs explain_fa and at least 8 examples")
    if fmt == 7:
        problems += format7(path, lesson)
    if fmt == 8:
        problems += format8(path, lesson)
    if fmt in (8, 9) and (fmt == 9 or lesson.get("names_skipped") is not None):
        problems += no_names(path, lesson)
    if fmt == 9:
        problems += format9(path, lesson)
    if fmt == 6:
        problems += controlled_vocabulary(path, lesson)
        count = lambda ws: len(ws) + sum(isinstance(w[-1], dict) for w in ws)
        need = 30 if lesson["num"] == 1 else 50  # learner's choice 2026-12-17: 50 general words from lesson 2
        if count(lesson["words"]) != need or count(lesson.get("work", [])) != 10:
            problems.append(f"format 6 needs {need} general words and 10 work words (opposites count)")
    if fmt == 5:
        problems += controlled_vocabulary(path, lesson)
        if len(lesson["words"]) != 35 or len(lesson.get("work", [])) != 10:
            problems.append("format 5 needs 35 general words and 10 work words")
    print(f"{path}: {len(lesson['words'])} words, {len(problems)} problems")
    for p in problems:
        print("   ", p)
    return not problems


if __name__ == "__main__":
    ok = all([check(p) for p in sys.argv[1:]])
    sys.exit(0 if ok else 1)
