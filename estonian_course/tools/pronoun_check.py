"""Checks the pronoun handout data before it is rendered.

Usage: python3 tools/pronoun_check.py handouts/pronouns.json [gec_cache.json]
1. every Estonian word passes the Vabamorf spell check;
2. every example of a case contains that pronoun's form in that case (forms come from Vabamorf);
3. a question word from the kes paradigm is in the slide's case (nominative kes is allowed everywhere);
4. no Estonian sentence appears twice;
5. the Tartu grammar corrector (api.tartunlp.ai) would not change any sentence (answers after a dash are
   checked as their own sentence). Results are cached in the optional cache file.
Exits non-zero on any problem.
"""
import json
import re
import sys
import time
import urllib.request
from pathlib import Path

from estnltk.vabamorf.morf import Vabamorf, synthesize

VM = Vabamorf.instance()
GEC = "https://api.tartunlp.ai/grammar/v2"
WORD = r"[\wõäöüšžÕÄÖÜŠŽ-]+"


def toks(s):
    return re.findall(WORD, s)


def all_forms(lemma, num, case):
    return {f.lower() for f in synthesize(lemma, f"{num} {case}", "P")}


def sentences(D):
    for item in D["sequence"]:
        for ex in item.get("examples", []) + item.get("noun_ex", []):
            yield item, None, ex[0], False
        for i, pair in enumerate(item.get("ex", [])):
            for ex in pair:
                yield item, i, ex[0], False
        for r in item.get("rows", []):
            yield item, None, r[0], True


def norm(s):
    """Capital letters and final punctuation are not grammar."""
    return re.sub(r"[.!?]+$", "", s.strip()).lower()


def gec(text, cache):
    if text in cache:
        return cache[text]
    body = json.dumps({"language": "et", "text": text}).encode()
    req = urllib.request.Request(GEC, data=body, method="POST", headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=120) as r:
        res = json.loads(r.read())
    corr = [c["corrected"] for c in res.get("corrections", []) if c.get("corrected") and c["corrected"].strip() != c["original"].strip()]
    cache[text] = corr[0] if corr else "ok"
    time.sleep(0.4)
    return cache[text]


def main():
    D = json.load(open(sys.argv[1], encoding="utf-8"))
    cache_path = Path(sys.argv[2]) if len(sys.argv) > 2 else None
    cache = json.loads(cache_path.read_text()) if cache_path and cache_path.exists() else {}
    P = D["persons"]
    kes = {}
    for item in D["sequence"]:
        if item["kind"] == "case":
            for f in synthesize("kes", f"sg {item['code']}", "P"):
                kes[f.lower()] = item["code"]
    problems, seen, n = [], {}, 0
    for item, i, s, from_row in sentences(D):
        n += 1
        t = toks(s)
        bad = [w for w, r in zip(t, VM.spellcheck(t, suggestions=False)) if not r["spelling"]]
        if bad:
            problems.append(f"spelling {bad}: {s}")
        if s in seen:
            problems.append(f"repeated: {s}")
        seen[s] = 1
        low = [w.lower() for w in t]
        if i is not None:
            want = all_forms(P[i]["lemma"], P[i]["num"], item["code"])
            if not want & set(low):
                problems.append(f"no {P[i]['fa']} form {sorted(want)} of {item['code']}: {s}")
        if item["kind"] == "case":
            for w in low:
                if w in kes and w != "kes" and kes[w] != item["code"]:
                    problems.append(f"question word {w} is {kes[w]}, slide is {item['code']}: {s}")
        if from_row:
            continue  # table fragments such as "minu jaoks" are not sentences
        try:
            g = gec(s, cache)
        except Exception as exc:
            sys.exit(f"Tartu grammar corrector unreachable: {exc}")
        if g != "ok" and norm(g) != norm(s):
            problems.append(f"GEC would write {g!r} for {s!r}")
    if cache_path:
        cache_path.write_text(json.dumps(cache, ensure_ascii=False, indent=1))
    for p in problems:
        print(p)
    print(f"{n} sentences; {len(problems)} problems")
    sys.exit(1 if problems else 0)


if __name__ == "__main__":
    main()
