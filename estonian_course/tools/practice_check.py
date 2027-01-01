"""Check practice/lessonNN.tsv: words taught up to lesson N only, every lesson word has a sentence containing it,
no sentence repeated (within practice files or lesson decks), spelling by Vabamorf."""
import json
import re
import sys
from pathlib import Path

COURSE = Path(__file__).resolve().parent.parent
T = lambda s: re.findall(r"[A-Za-zÕÄÖÜŠŽõäöüšž]+(?:-[A-Za-zÕÄÖÜŠŽõäöüšž]+)*", s)


def rows(l):
    return l["words"] + l.get("extra", []) + l["work"]


def main():
    n = int(sys.argv[1])
    allowed, deck = set(), set()
    for k in range(1, n + 1):
        l = json.load(open(COURSE / f"lessons/lesson{k:02d}.json", encoding="utf-8"))
        for w in rows(l):
            allowed |= {t.lower() for t in T(w[1])}
        for ph in l.get("phrases", {}).values():
            allowed |= {t.lower() for t in T(ph[0])}
        allowed |= {g.lower() for g in l.get("gloss", {})}
    for k in range(1, 20):
        p = COURSE / f"lessons/lesson{k:02d}.json"
        if p.exists():
            deck |= {w[3] for w in rows(json.load(open(p, encoding="utf-8")))}
    l = json.load(open(COURSE / f"lessons/lesson{n:02d}.json", encoding="utf-8"))
    S = [x.split("\t") for x in (COURSE / f"practice/lesson{n:02d}.tsv").read_text(encoding="utf-8").splitlines() if x]
    others = set()
    for p in (COURSE / "practice").glob("lesson*.tsv"):
        if p.name != f"lesson{n:02d}.tsv":
            others |= {x.split("\t")[0] for x in p.read_text(encoding="utf-8").splitlines() if x}
    bad = 0
    seen = set()
    for s in S:
        et = s[0]
        if et in seen or et in others or et in deck:
            print("REPEAT", et); bad += 1
        seen.add(et)
        un = [t for t in T(et) if t.lower() not in allowed]
        if un:
            print("UNTAUGHT", et, un); bad += 1
        if len(s) > 3:
            tg = [t.lower() for t in T(s[3])]
            toks = [t.lower() for t in T(et)]
            if not all(t in toks for t in tg):
                print("TARGET MISSING", s[3], "|", et); bad += 1
    targets = {s[3] for s in S if len(s) > 3}
    miss = [w[1] for w in rows(l) if w[1] not in targets] if targets else []
    if miss:
        print("NO OWN SENTENCE", miss); bad += 1
    from estnltk.vabamorf.morf import Vabamorf
    sp = Vabamorf.instance().spellcheck(sorted({t for s in S for t in T(s[0])}))
    wrong = [x["text"] for x in sp if not x["spelling"]]
    if wrong:
        print("SPELLING", wrong); bad += 1
    print(f"lesson {n}: {len(S)} sentences, {bad} problems")


if __name__ == "__main__":
    main()
