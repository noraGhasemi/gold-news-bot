"""Extract vocabulary and example sentences per day from the course HTML file.

Usage: python3 -I course_extract.py <course.html> <out.json>
"""
import html
import json
import re
import sys
import urllib.parse


def strip(s: str) -> str:
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", "", s))).strip()


def main() -> None:
    text = open(sys.argv[1], encoding="utf-8").read()
    days = re.split(r"<h1>", text)[2:]
    out = []
    for i, d in enumerate(days, 1):
        title = strip(d.split("</h1>")[0])
        vocab_block = re.search(r'data-sec="v".*?</table>', d, re.S).group(0)
        vocab = []
        for row in re.findall(r"<tr><td class=\"w\">(.*?)</tr>", vocab_block, re.S):
            cells = [strip(c) for c in re.findall(r"<td[^>]*>(.*?)</td>", '<td class="w">' + row, re.S)]
            vocab.append({"et": cells[0], "pron": cells[1], "fa": cells[2]})
        ex_block = re.search(r'data-sec="e"(.*?)<h2', d, re.S).group(1)
        examples = []
        for ex in re.findall(r'<div class="exr">(.*?)</div></div></div>', ex_block, re.S):
            fa = strip(re.search(r'<div class="ef">(.*?)</div>', ex, re.S).group(1))
            et_html = re.search(r'<span class="ee">(.*?)</span>', ex, re.S).group(1)
            lemmas = [urllib.parse.unquote(h) for h in re.findall(r"dsall/([^/]+)/1/est", et_html)]
            examples.append({"et": strip(et_html), "fa": fa, "lemmas": lemmas})
        out.append({"day": i, "title": title, "vocab": vocab, "examples": examples})
    json.dump(out, open(sys.argv[2], "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    for d in out:
        print(d["day"], len(d["vocab"]), "words", len(d["examples"]), "examples")


if __name__ == "__main__":
    main()
