"""Build the printable lesson (HTML, then PDF via Chromium) from the same pages as the deck.

Usage: python3 lesson_pdf.py <lesson_number> <out.pdf>
Every word card has: picture (emoji), Estonian, Persian-script pronunciation, Persian meaning, English,
and its example sentence (Estonian, pronunciation, Persian, English), plus notes for words not taught yet.
All Persian text comes from the lesson data and ui.json.
"""
import html
import json
import re
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import video  # noqa: E402

COURSE = Path(__file__).resolve().parent.parent
FONTS = COURSE.parent / "estonian_video_lesson01" / "src" / "fonts"
esc = html.escape
PERSIAN = re.compile("[\u0600-\u06FF]")


def rich(text):
    out = []
    parts = text.split("[[")
    out.append(esc(parts[0]))
    for p in parts[1:]:
        et, _, rest = p.partition("]]")
        out.append(f'<bdi class="et">{esc(et)}</bdi>{esc(rest)}')
    return "".join(out)


def notes(gloss, ui):
    if not gloss:
        return ""
    items = " · ".join(f'<bdi class="et">{esc(k)}</bdi> <span class="pr">{esc(p)}</span> = {esc(m)}' for k, p, m in gloss)
    return f'<div class="notes fa"><b>{esc(ui["pdf_notes"])}</b> {items}</div>'


def table(t):
    head = "".join(f"<th>{esc(h)}</th>" for h in t["head"])
    rows = []
    for row in t["rows"]:
        cells = []
        for kind, c in zip(t["cols"], row):
            if kind == "L":
                cells.append(f'<td class="et big">{esc(c)}</td>')
            elif kind == "fa":
                cells.append(f'<td class="fa">{esc(c)}</td>')
            else:
                et, pr = c["et"], c["pron"]
                fa = f'<div class="fa">{esc(c["fa"])}</div>' if kind == "ex" else ""
                cells.append(f'<td><bdi class="et">{esc(et)}</bdi><div class="pr">{esc(pr)}</div>{fa}</td>')
        rows.append("<tr>" + "".join(cells) + "</tr>")
    return f'<table><tr>{head}</tr>{"".join(rows)}</table>'


def main():
    n, out_pdf = int(sys.argv[1]), Path(sys.argv[2])
    ui = json.load(open(COURSE / "ui.json", encoding="utf-8"))
    les = json.load(open(COURSE / "lessons" / f"lesson{n:02d}.json", encoding="utf-8"))
    syl = {m["num"]: m for m in json.load(open(COURSE / "syllabus.json", encoding="utf-8"))["lessons"]}[n]
    body = [f'<section class="cover"><div class="emo">🇪🇪</div><h1 class="fa">{esc(ui["lesson"])} {n}</h1>'
            f'<div class="et huge">{esc(syl["title_et"])}</div><div class="fa sub">{esc(syl["title_fa"])}</div>'
            f'<p class="fa">{esc(ui["pdf_source"])} <bdi class="et">Keeleklikk {esc(syl.get("keeleklikk", ""))}</bdi></p>'
            f'<p class="fa">{rich(syl.get("grammar_fa", ""))}</p></section>']
    examples, words, text = [], [], []
    titles = 0
    for it in video.build_items(n):
        s, kind = it["slide"], it["kind"]
        if kind == "title":
            titles += 1
            if titles == 1:
                continue  # the cover already shows the lesson title
            brk = " nobreak" if titles == 2 else ""
            body.append(f'<h2 class="fa sec{brk}">{esc(s["title_fa"])} <bdi class="et">{esc(s.get("title_et", ""))}</bdi></h2>')
        elif kind == "lesson":
            body.append(f'<section class="page"><h3 class="fa">{rich(s["h"])}</h3>'
                        + "".join(f'<p class="fa">{rich(p)}</p>' for p in s["p"])
                        + (table(s["table"]) if s.get("table") else "")
                        + "".join(f'<p class="fa">{rich(p)}</p>' for p in s.get("p2", []))
                        + notes(s.get("gloss"), ui) + "</section>")
        elif kind == "grammar":
            if not examples:
                body.append(f'<div class="formula fa"><b>{esc(ui["pdf_formula"])}</b>'
                            + "".join(f'<div{"" if PERSIAN.search(l) else " dir=ltr class=ltr"}>{rich(l)}</div>'
                                      for l in s["formula_fa"]) + "</div>")
            examples.append(s)
            body.append(f'<div class="ex"><span class="num">{esc(s["counter"])}</span> <bdi class="et">{esc(s["et"])}</bdi>'
                        f'<div class="pr">{esc(s["pron"])}</div><div class="fa">{esc(s["fa"])}</div>{notes(s.get("gloss"), ui)}</div>')
        elif kind == "word":
            words.append(s)
            body.append(f'<div class="card"><div class="pic">{esc(s["emoji"])}</div><div class="main">'
                        f'<div class="w"><bdi class="et">{esc(s["et"])}</bdi> <span class="num">{esc(s["counter"])}</span></div>'
                        f'<div class="pr">{esc(s["pron"])}</div><div class="fa m">{esc(s["fa"])}</div><div class="en">{esc(s["en"])}</div>'
                        f'<div class="sent"><bdi class="et">{esc(s["sent_et"])}</bdi><div class="pr">{esc(s["sent_pron"])}</div>'
                        f'<div class="fa">{esc(s["sent_fa"])}</div><div class="en">{esc(s["sent_en"])}</div></div>'
                        f'{notes(s.get("gloss"), ui)}</div></div>')
        elif kind == "text":
            text.append(s)
            body.append(f'<div class="tx"><span class="num">{esc(s["counter"])}</span> <bdi class="et">{esc(s["et"])}</bdi>'
                        f'<div class="pr">{esc(s["pron"])}</div><div class="fa">{esc(s["fa"])}</div><div class="en">{esc(s["en"])}</div>'
                        f'{notes(s.get("gloss"), ui)}</div>')
    font = lambda f: (FONTS / f).as_uri()
    css = f"""
@font-face {{ font-family: Vazirmatn; font-weight: 400; src: url('{font('vazirmatn-arabic-400-normal.woff2')}'); }}
@font-face {{ font-family: Vazirmatn; font-weight: 700; src: url('{font('vazirmatn-arabic-700-normal.woff2')}'); }}
@font-face {{ font-family: EtSans; font-weight: 400; src: url('{font('noto-sans-latin-400-normal.woff2')}'); }}
@font-face {{ font-family: EtSans; font-weight: 700; src: url('{font('noto-sans-latin-700-normal.woff2')}'); }}
@page {{ size: A4; margin: 14mm 13mm; }}
body {{ font-family: EtSans, 'DejaVu Sans', Vazirmatn, 'Noto Color Emoji', sans-serif; color: #111; font-size: 11pt; }}
.fa {{ font-family: Vazirmatn, 'DejaVu Sans', sans-serif; direction: rtl; text-align: right; unicode-bidi: isolate; }}
.et {{ font-family: EtSans, 'DejaVu Sans', sans-serif; color: #1b6e2a; direction: ltr; unicode-bidi: isolate; font-weight: 700; }}
.pr {{ font-family: Vazirmatn, 'DejaVu Sans', sans-serif; color: #666; direction: rtl; unicode-bidi: isolate; font-size: 10pt; }}
.en {{ color: #2b5d8a; font-style: italic; font-size: 10pt; }}
.num {{ color: #999; font-size: 8.5pt; font-weight: 400; }}
.cover {{ text-align: center; page-break-after: always; padding-top: 50mm; }}
.cover .emo {{ font-family: 'Noto Color Emoji'; font-size: 60pt; }}
.cover .fa {{ text-align: center; }}
.huge {{ font-size: 30pt; display: block; margin: 8mm 0 3mm; }}
.sub {{ font-size: 16pt; }}
h2.nobreak {{ page-break-before: avoid !important; }}
.ltr {{ text-align: left; direction: ltr; }}
h2.sec {{ page-break-before: always; color: #0072ce; border-bottom: 2px solid #0072ce; padding-bottom: 2mm; }}
h3 {{ color: #0072ce; margin: 0 0 2mm; }}
.page {{ border: 1px solid #e3e7ec; border-radius: 3mm; padding: 4mm 5mm; margin: 0 0 5mm; }}
table {{ width: 100%; border-collapse: collapse; margin: 2mm 0; direction: rtl; }}
th {{ font-family: Vazirmatn; background: #f1f6fb; padding: 1.5mm; }}
tr {{ page-break-inside: avoid; }}
td {{ border-top: 1px solid #e3e7ec; padding: 1.5mm; text-align: center; vertical-align: top; }}
td.big {{ font-size: 16pt; }}
.formula {{ background: #f1f6fb; border-radius: 3mm; padding: 3mm 5mm; margin-bottom: 4mm; line-height: 1.9; }}
.ex, .tx {{ page-break-inside: avoid; border-bottom: 1px solid #eee; padding: 2mm 0; }}
.card {{ display: flex; gap: 5mm; page-break-inside: avoid; border: 1px solid #e3e7ec; border-radius: 3mm; padding: 3mm 4mm; margin: 0 0 3.5mm; }}
.pic {{ font-family: 'Noto Color Emoji'; font-size: 34pt; width: 18mm; text-align: center; line-height: 1.2; }}
.main {{ flex: 1; }}
.w .et {{ font-size: 18pt; }}
.m {{ font-weight: 700; font-size: 12pt; }}
.sent {{ margin-top: 2mm; padding-top: 2mm; border-top: 1px dashed #ddd; }}
.notes {{ margin-top: 1.5mm; font-size: 8.5pt; color: #555; }}
.notes .et {{ font-weight: 400; }}
"""
    doc = (f'<!doctype html><html><head><meta charset="utf-8"><title>Eesti keel – tund {n}</title>'
           f"<style>{css}</style></head><body>{''.join(body)}</body></html>")
    with tempfile.TemporaryDirectory() as tmp:
        page = Path(tmp) / f"tund{n:02d}.html"
        page.write_text(doc, encoding="utf-8")
        subprocess.run(["node", str(COURSE / "tools" / "print_pdf.js"), str(page), str(out_pdf)], check=True)
    print(f"lesson {n} pdf: {len(words)} word cards, {len(examples)} grammar examples, {len(text)} text sentences -> {out_pdf}")


if __name__ == "__main__":
    main()
