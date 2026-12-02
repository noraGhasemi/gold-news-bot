"""Rule-based Estonian -> Persian-script pronunciation guide (rules and characters in translit.json).

Usage as module: from translit import pron; pron("Tere, Anna!")
Usage as script: python3 translit.py "text" ...
"""
import json
import re
import sys
from pathlib import Path

R = json.load(open(Path(__file__).resolve().parent.parent / "translit.json", encoding="utf-8"))
VOWELS = set(R["vowels"])
LETTER = re.compile(r"[a-zõäöüšž]+", re.I)


def word(w: str) -> str:
    w = w.lower()
    if w in R.get("exceptions", {}):
        return R["exceptions"][w]
    out, i, n = [], 0, len(w)
    while i < n:
        c = w[i]
        dg = next((k for k in R.get("digraphs", {}) if w.startswith(k, i)), None)
        if dg:
            out.append(R["digraphs"][dg])
            i += len(dg)
            continue
        if c == "j" and i > 0 and w[i - 1] == "i" and i + 1 < n and w[i + 1] in VOWELS:
            i += 1  # "ija" is written with a single y-sound letter
            continue
        if c in VOWELS:
            long_ = i + 1 < n and w[i + 1] == c
            j = i + (2 if long_ else 1)
            pos = "initial" if i == 0 else ("final" if j >= n else "medial")
            forms = R["vowels"][c]
            prev_vowel = i > 0 and w[i - 1] in VOWELS and w[i - 1] != c
            if prev_vowel and c in R["after_vowel"] and not long_:
                out.append(R["after_vowel"][c])
            elif long_:
                key = "long_initial" if pos == "initial" else ("long_final" if pos == "final" and "long_final" in forms else "long")
                out.append(forms[key])
            else:
                out.append(forms[pos])
            i = j
        elif c in R["consonants"]:
            double = i + 1 < n and w[i + 1] == c
            out.append(R["consonants"][c] + (R["shadda"] if double else ""))
            i += 2 if double else 1
        else:
            out.append(c)
            i += 1
    return "".join(out)


def pron(text: str) -> str:
    """Transliterate a phrase or sentence; punctuation is mapped, other characters kept."""
    parts, pos = [], 0
    for m in LETTER.finditer(text):
        parts.append(text[pos:m.start()])
        parts.append(word(m.group(0)))
        pos = m.end()
    parts.append(text[pos:])
    s = "".join(parts)
    for k, v in R["punctuation"].items():
        s = s.replace(k, v)
    return s


if __name__ == "__main__":
    for a in sys.argv[1:]:
        print(a, "->", pron(a))
