"""Convert lessons/lessonNN.json into the pipe-separated word list used by the video scripts.

Usage: python3 lesson_words.py <lesson.json> <out.txt>
"""
import json
import sys

les = json.load(open(sys.argv[1], encoding="utf-8"))
with open(sys.argv[2], "w", encoding="utf-8") as f:
    f.write("part|num|emoji|et|fa|sent_et|sent_fa\n")
    for i, (emo, et, fa, s_et, s_fa) in enumerate(les["words"], 1):
        f.write(f"1|{i}|{emo}|{et}|{fa}|{s_et}|{s_fa}\n")
print(len(les["words"]), "words")
