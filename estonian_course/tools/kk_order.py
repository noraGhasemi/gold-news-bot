"""Build keeleklikk/order.json: the Keeleklikk (A1-A2) dictionary in course order.

Source: https://www.keeleklikk.ee/en/dictionary (public page, saved HTML).
Usage: python3 kk_order.py <dictionary.html>
Each entry: index, head (first form, slashes removed), forms, en, ref, chapter/lesson/step, name flag.
Entries without a lesson reference keep their dictionary position after all referenced ones.
"""
import html
import json
import re
import sys
from pathlib import Path

OUT = Path(__file__).resolve().parent.parent / "keeleklikk" / "order.json"


def clean(s):
    return html.unescape(re.sub(r"<[^>]+>", "", s)).replace("\ufeff", "").strip()


def main():
    src = open(sys.argv[1], encoding="utf-8").read()
    rows = re.findall(r'<tr data-search="[^"]*">\s*<td>(.*?)</td>\s*<td>(.*?)</td>\s*<td>(.*?)</td>', src, re.S)
    out = []
    for pos, (et, en, ref) in enumerate(rows):
        et, en, ref = clean(et), clean(en), clean(ref)
        if re.search(r"[!?.]$", et) or len(et.split(",")) not in (3, 4):
            forms = [et.replace("/", "")]  # a phrase: commas belong to it
        else:
            forms = [f.replace("/", "").strip() for f in et.split(",") if f.strip()]
        head = re.sub(r"\(ne\)$", "", forms[0]).replace("…", "").strip() if forms else ""
        nums = [int(x) for x in re.findall(r"\d+", ref.split(",")[0])][:3]
        out.append({"head": head, "forms": forms, "en": en, "ref": ref,
                    "key": nums + [0] * (3 - len(nums)) if nums else None,
                    "name": bool(re.search(r"\b(male|female|dog's) name\)", en)), "pos": pos})
    out.sort(key=lambda e: (e["key"] is None, e["key"] or [0, 0, 0], e["pos"]))
    for i, e in enumerate(out):
        e["i"] = i
    OUT.parent.mkdir(exist_ok=True)
    json.dump({"source": "https://www.keeleklikk.ee/en/dictionary", "entries": out},
              open(OUT, "w", encoding="utf-8"), ensure_ascii=False, indent=0)
    ref = sum(e["key"] is not None for e in out)
    print(f"{len(out)} entries, {ref} with a lesson reference, {sum(e['name'] for e in out)} names -> {OUT}")


if __name__ == "__main__":
    main()
