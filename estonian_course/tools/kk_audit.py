"""Check that every sentence a lesson marks as Keeleklikk's own ("kk") is really Keeleklikk text.

Usage: python3 tools/kk_audit.py <keeleklikk_pages_dir> lessons/....json [...]
The pages dir holds the saved Keeleklikk step pages (<step>.html; kept out of the repository).
A sentence passes when it appears in a page's text (a "Speaker:" label and its line may be two pieces).
Wrong options of an exercise (data-vastus="false") do not count: such a sentence must be marked
"kk_opt" (correct Estonian, only wrong for that situation) or replaced; an ungrammatical one is replaced.
"""
import glob
import html
import json
import re
import sys


def norm(s):
    return re.sub(r"\s+", " ", html.unescape(s)).strip().strip("-–— ").strip()


def load(pages_dir):
    pages, false = {}, set()
    for f in sorted(glob.glob(pages_dir.rstrip("/") + "/*.html")):
        h = open(f, encoding="utf-8").read()
        opt = r'data-vastus="false"></div>\s*<span>(.*?)</span>'
        false.update(norm(m.group(1)) for m in re.finditer(opt, h, re.S))
        h = re.sub(opt, "", h, flags=re.S)
        h = re.sub(r"<script.*?</script>|<style.*?</style>", "", h, flags=re.S)
        pages[f] = [n for n in (norm(t) for t in re.split(r"<[^>]+>", h)) if n]
    return pages, false


def found(s, pages):
    for nodes in pages.values():
        for i, n in enumerate(nodes):
            if s in n:
                return True
            if ":" in s:
                speaker, rest = s.split(":", 1)
                if n == speaker + ":" and i + 1 < len(nodes) and nodes[i + 1].startswith(rest.strip()):
                    return True
    return False


def main():
    pages, false = load(sys.argv[1])
    bad = 0
    for path in sys.argv[2:]:
        les = json.load(open(path, encoding="utf-8"))
        for w in les["words"] + les.get("extra", []):
            if len(w) > 7 and w[7] == "kk" and w[3] and not found(w[3], pages):
                bad += 1
                why = "a WRONG exercise option in Keeleklikk" if w[3] in false else "not found in Keeleklikk"
                print(f"{path}: {w[1]!r}: {w[3]!r} is marked as Keeleklikk's sentence but is {why}")
    print(f"{len(pages)} pages; {bad} problems")
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
