"""Draft per-day word lists: pick a matching example sentence from the course file.

Usage: python3 -I course_draft.py <course_data.json> <day>
Prints: et | fa | example_et | example_fa   (example empty when none matches)
"""
import json
import re
import sys


def norm(s):
    return " ".join(re.findall(r"\w+", s.lower()))


data = json.load(open(sys.argv[1], encoding="utf-8"))
day = data[int(sys.argv[2]) - 1]
for v in day["vocab"]:
    w = norm(v["et"])
    cands = []
    for e in day["examples"]:
        ne = norm(e["et"])
        if ne == w:
            continue  # identical to the word itself: not a useful example
        if (" " in w and f" {w} " in f" {ne} ") or (" " not in w and (w in e["lemmas"] or w in ne.split())):
            cands.append(e)
    cands.sort(key=lambda e: len(e["et"]))
    ex = cands[0] if cands else {"et": "", "fa": ""}
    print(f'{v["et"]} | {v["fa"]} | {ex["et"]} | {ex["fa"]}')
