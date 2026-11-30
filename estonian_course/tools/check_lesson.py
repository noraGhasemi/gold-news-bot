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
ALLOWED = {"Anna", "Mari", "Jüri", "Tamm", "Kask", "Nora", "Mart", "Peeter", "Kati", "Liisa", "Jaan", "Tiit"}


def et_tokens(s):
    return re.findall(r"[A-Za-zÕÄÖÜõäöüŠšŽž]+(?:-[A-Za-zÕÄÖÜõäöüŠšŽž]+)*", s)


def unknown(tokens):
    toks = [t for t in tokens if t not in ALLOWED]
    if not toks:
        return []
    # spellcheck is strict; analyze() guesses forms even for non-words.
    res = VM.spellcheck(toks, suggestions=True)
    return [(t, r["suggestions"][:3]) for t, r in zip(toks, res) if not r["spelling"]]


def et_strings(lesson):
    for w in lesson["words"]:
        yield f"word {w[1]}", w[1]
        yield f"sentence of {w[1]}", w[3]
    for et, _fa in lesson.get("text", {}).get("sentences", []):
        yield "text", et
    for et, _fa in lesson.get("grammar", {}).get("examples", []):
        yield "grammar", et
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
    for i, w in enumerate(lesson["words"], 1):
        if len(w) != 5 or not all(x.strip() for x in w):
            problems.append(f"word row {i}: expected 5 non-empty fields: {w}")
    ets = [w[1] for w in lesson["words"]]
    if len(ets) != len(set(ets)):
        problems.append("duplicate words: " + ", ".join(sorted({e for e in ets if ets.count(e) > 1})))
    for where, s in et_strings(lesson):
        # Syllable splits (TE-re) and suffixes (-vad) are teaching notation.
        if re.search(r"[A-ZÕÄÖÜ]{2,}-", s) or s.strip().startswith("-"):
            continue
        toks = [t for t in et_tokens(s) if len(t) > 1]
        bad = unknown(toks)
        if bad:
            problems.append(f"{where}: unknown {bad} in {s!r}")
    if lesson.get("format") == 2:
        if len(lesson["words"]) != 35:
            problems.append(f"format 2 needs 35 words, has {len(lesson['words'])}")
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
    print(f"{path}: {len(lesson['words'])} words, {len(problems)} problems")
    for p in problems:
        print("   ", p)
    return not problems


if __name__ == "__main__":
    ok = all([check(p) for p in sys.argv[1:]])
    sys.exit(0 if ok else 1)
