"""Extract the Estonian text of Keeleklikk lesson pages, in course order.

Usage: python3 tools/kk_extract.py PAGES_DIR STEPS_FILE OUT_JSON

PAGES_DIR holds the downloaded pages as <unit>.<lesson>.<step>.html, STEPS_FILE lists the
steps in course order (one per line). The output is
  {"segments": [{"step", "et", "en"}...],
   "words": [{"form", "step", "sentence", "sentence_en", "n"}...]}
where "words" lists every distinct word form (lower case) in the order Keeleklikk first shows it,
with the first sentence it appears in. Language of each text piece is decided with Vabamorf:
a piece is Estonian when most of its words are known Estonian words.
"""
import json
import re
import sys
from html.parser import HTMLParser
from pathlib import Path

from estnltk.vabamorf.morf import Vabamorf

VM = Vabamorf.instance()
TOKEN = re.compile(r"[A-Za-zÕÄÖÜŠŽõäöüšž]+(?:-[A-Za-zÕÄÖÜŠŽõäöüšž]+)*")
SKIP_CLASSES = ("klaver", "charBox", "lessonProgress", "lesson-header", "lesson-pg", "vastuscnt", "timeStop")
SKIP_TAGS = {"script", "style", "button", "input", "iframe", "audio", "source", "img", "option"}
VOID = {"img", "input", "br", "source", "hr", "meta", "link"}
# English words Vabamorf happens to accept as Estonian; a piece made only of these is English
EN_STOP = {"a", "i", "is", "in", "on", "it", "at", "to", "the", "and", "you", "me", "do", "be", "no", "so", "see",
           "all", "best", "say", "come", "here", "sit", "take", "seat", "call", "then", "drink", "more", "coffee",
           "good", "morning", "evening", "day", "night", "hello", "bye", "goodbye", "till", "tomorrow", "please",
           "don't", "that", "won't", "anymore", "any", "right", "away", "where", "should", "thanks", "thank", "my",
           "sweetheart", "child", "mother", "father", "man", "woman", "of", "for", "with", "what", "how", "are"}


class Collector(HTMLParser):
    def __init__(self):
        super().__init__()
        self.stack = []  # (tag, skip)
        self.inside = 0  # depth inside #lesson-content
        self.out = []

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        cls = a.get("class") or ""
        if tag in VOID:
            return
        skip = tag in SKIP_TAGS or any(c in cls for c in SKIP_CLASSES)
        if a.get("id") == "lesson-content":
            self.inside += 1
            self.stack.append((tag, skip, True))
            return
        self.stack.append((tag, skip, False))

    def handle_endtag(self, tag):
        if tag in VOID:
            return
        while self.stack:
            t, _, root = self.stack.pop()
            if root:
                self.inside -= 1
            if t == tag:
                break

    def handle_data(self, data):
        if not self.inside or any(s for _, s, _ in self.stack):
            return
        text = re.sub(r"\s+", " ", data).strip()
        if text:
            self.out.append(text)


def is_estonian(text):
    toks = TOKEN.findall(text)
    if not toks:
        return False
    if all(t.lower() in EN_STOP for t in toks):
        return False
    ok = VM.spellcheck(toks, suggestions=False)
    known = sum(1 for t, r in zip(toks, ok) if r["spelling"] and t.lower() not in EN_STOP)
    return known / len(toks) >= 0.6


def main():
    pages, steps, out = Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3])
    segments = []
    for step in steps.read_text().split():
        f = pages / f"{step}.html"
        if not f.exists():
            continue
        c = Collector()
        c.feed(f.read_text(encoding="utf-8"))
        pieces = [p for p in c.out if TOKEN.search(p)]
        i = 0
        while i < len(pieces):
            p = pieces[i]
            if is_estonian(p):
                nxt = pieces[i + 1] if i + 1 < len(pieces) else ""
                en = nxt if nxt and not is_estonian(nxt) else ""
                segments.append({"step": step, "et": p, "en": en})
                i += 2 if en else 1
            else:
                i += 1
    words, seen = [], {}
    for s in segments:
        for t in TOKEN.findall(s["et"]):
            k = t.lower()
            if k in seen:
                words[seen[k]]["n"] += 1
                continue
            seen[k] = len(words)
            words.append({"form": k, "step": s["step"], "sentence": s["et"], "sentence_en": s["en"], "n": 1})
    out.write_text(json.dumps({"segments": segments, "words": words}, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"{len(segments)} Estonian pieces, {len(words)} distinct word forms")


if __name__ == "__main__":
    main()
