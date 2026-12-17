"""Build the course book (HTML, then PDF via Chromium) from syllabus.json and lessons/*.json.

Usage: python3 build_book.py <out.html>
Then:  node print_pdf.js <out.html> <out.pdf>

Text inside [[...]] in lesson JSON is Estonian and is rendered left-to-right.
"""
import datetime as dt
import html
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from translit import pron  # noqa: E402

COURSE = Path(__file__).resolve().parent.parent
FONTS = COURSE.parent / "estonian_video_lesson01" / "src" / "fonts"
FA_DIGITS = str.maketrans("0123456789", "۰۱۲۳۴۵۶۷۸۹")


def lesson_dates(syl):
    """Map lesson number -> date (5 lessons a week, Monday to Friday)."""
    d = dt.date.fromisoformat(syl["start_date"])
    out = {}
    for les in syl["lessons"]:
        while d.weekday() not in syl["lesson_weekdays"]:
            d += dt.timedelta(days=1)
        out[les["num"]] = d
        d += dt.timedelta(days=1)
    return out


LATIN_RUN = re.compile(r"-?[A-Za-zÕÄÖÜõäöüŠšŽž][A-Za-zÕÄÖÜõäöüŠšŽž0-9 ,.!?/…'+-]*[A-Za-zÕÄÖÜõäöüŠšŽž0-9.!?…]|-?[A-Za-zÕÄÖÜõäöüŠšŽž]")


def rich(text):
    """Escape; [[Estonian]] and bare Latin runs become LTR-isolated spans."""
    out = []
    for i, chunk in enumerate(re.split(r"\[\[(.+?)\]\]", text)):
        if i % 2:
            out.append(f'<bdi class="et">{html.escape(chunk)}</bdi>')
        else:
            pos = 0
            for m in LATIN_RUN.finditer(chunk):
                out.append(html.escape(chunk[pos:m.start()]))
                out.append(f'<bdi class="et">{html.escape(m.group(0))}</bdi>')
                pos = m.end()
            out.append(html.escape(chunk[pos:]))
    return "".join(out)


def et(text):
    return f'<bdi class="et">{html.escape(text)}</bdi>'


def etp(text):
    """Estonian text followed by its Persian-script pronunciation guide."""
    return f'{et(text)}<br><span class="pr">{html.escape(pron(text))}</span>'


def lesson_html(les, meta, date):
    parts = [f'<section class="lesson"><div class="lhead"><span class="lnum">درس {str(les["num"]).translate(FA_DIGITS)}</span>'
             f'<span class="ldate">{date.isoformat()}</span></div>'
             f'<h2>{html.escape(meta["title_fa"])} <small>{et(meta["title_et"])}</small></h2>']
    for sec in les.get("explain", []):
        parts.append(f"<h3>{rich(sec['h'])}</h3>")
        parts += [f"<p>{rich(p)}</p>" for p in sec.get("p", [])]
        if "table" in sec:
            tb = sec["table"]
            parts.append("<table class='grid'><tr>" + "".join(f"<th>{rich(h)}</th>" for h in tb["head"]) + "</tr>"
                         + "".join("<tr>" + "".join(f"<td>{rich(c)}</td>" for c in row) + "</tr>" for row in tb["rows"])
                         + "</table>")
    parts.append("<h3>لغت‌ها</h3><table class='words'><tr><th></th><th>استونیایی</th><th>فارسی</th><th>مثال</th></tr>")
    for row in les["words"]:
        emo, w, fa, s_et, s_fa = row[:5]
        en, s_en = (row[5], row[6]) if len(row) >= 7 else ("", "")
        en_html = f"<br><span class='en'>{html.escape(en)}</span>" if en else ""
        s_en_html = f"<br><span class='en'>{html.escape(s_en)}</span>" if s_en else ""
        parts.append(f"<tr><td class='emo'>{emo}</td><td class='w'>{etp(w)}</td><td>{html.escape(fa)}{en_html}</td>"
                     f"<td>{etp(s_et)}<br><span class='sfa'>{html.escape(s_fa)}</span>{s_en_html}</td></tr>")
    parts.append("</table>")
    txt = les.get("text")
    if txt:
        parts.append(f"<h3>متن: {html.escape(txt['title_fa'])} <small>{et(txt['title_et'])}</small></h3><table class='dlg'>")
        for row in txt["sentences"]:
            s_et, s_fa = row[0], row[1]
            en_html = f"<br><span class='en'>{html.escape(row[2])}</span>" if len(row) > 2 else ""
            parts.append(f"<tr><td>{etp(s_et)}</td><td class='sfa'>{html.escape(s_fa)}{en_html}</td></tr>")
        parts.append("</table>")
    g = les.get("grammar")
    if g:
        parts.append(f"<h3>{rich(g['title_fa'])}</h3>")
        parts += [f"<p>{rich(x)}</p>" for x in g.get("explain_fa", [])]
        parts.append("<div class='formula'>" + "".join(f"<div>{rich(l)}</div>" for l in g["formula_fa"]) + "</div>")
        parts.append("<table class='dlg'>" + "".join(f"<tr><td>{etp(a)}</td><td class='sfa'>{html.escape(b)}</td></tr>" for a, b, *_ in g["examples"]) + "</table>")
    dlg = les.get("dialogue")
    if dlg:
        parts.append(f"<h3>{html.escape(dlg['title_fa'])}</h3><table class='dlg'>")
        for who, s_et, s_fa in dlg["lines"]:
            parts.append(f"<tr><td class='who'>{et(who)}</td><td>{et(s_et)}</td><td class='sfa'>{html.escape(s_fa)}</td></tr>")
        parts.append("</table>")
    exs = les.get("exercises", [])
    if exs:
        parts.append("<h3>تمرین</h3><ol class='ex'>")
        for ex in exs:
            items = "، ".join(rich(f"[[{i}]]") if re.search(r"[A-Za-zõäöü]", i) and not re.search(r"[؀-ۿ]", i) else rich(i) for i in ex["items"])
            parts.append(f"<li>{rich(ex['q_fa'])}<div class='items'>{items}</div></li>")
        parts.append("</ol>")
        answers = [(n, ex["answers"]) for n, ex in enumerate(exs, 1) if ex.get("answers")]
        if answers:
            parts.append("<div class='answers'><b>جواب‌ها:</b> " + " — ".join(
                f"{str(n).translate(FA_DIGITS)}) " + "؛ ".join(et(a) if not re.search(r"[؀-ۿ]", a) else html.escape(a) for a in ans)
                for n, ans in answers) + "</div>")
    parts.append("</section>")
    return "\n".join(parts)


def main():
    syl = json.load(open(COURSE / "syllabus.json", encoding="utf-8"))
    dates = lesson_dates(syl)
    metas = {m["num"]: m for m in syl["lessons"]}
    lessons = {}
    for p in sorted((COURSE / "lessons").glob("lesson*.json")):
        les = json.load(open(p, encoding="utf-8"))
        lessons[les["num"]] = les
    ex = syl["exam"]
    rows = "".join(
        f"<tr class='{'done' if m['num'] in lessons else ''}'><td>{str(m['num']).translate(FA_DIGITS)}</td><td class='d'>{dates[m['num']].strftime('%d.%m')}</td>"
        f"<td>{html.escape(m['title_fa'])}</td><td>{et(m['title_et'])}</td><td>{rich(m['grammar_fa'])}</td></tr>"
        for m in syl["lessons"])
    body = [f"""<section class="cover"><h1>استونیایی از صفر تا B1</h1><p class="sub">{et('Eesti keel nullist B1-tasemeni')}</p>
<p>{len(syl['lessons'])} درس، ۵ درس در هفته (دوشنبه تا جمعه)، شنبه و یکشنبه برای مرور.</p>
<table class='grid'><tr><th>امتحان B1</th><td>{ex['date']}</td></tr>
<tr><th>ثبت‌نام</th><td>{ex['registration_open']} تا {ex['registration_deadline']} (سایت Harno)</td></tr>
<tr><th>مشاورهٔ رایگان قبل از امتحان</th><td>{ex['consultation']}</td></tr></table>
<p>ساختار امتحان: نوشتن ۳۵ دقیقه، شنیدن ۳۰–۳۵ دقیقه، خواندن ۵۰ دقیقه، صحبت ۱۵ دقیقه؛ هر بخش ۲۵ امتیاز. قبولی: حداقل ۶۰٪ کل امتیاز و هیچ بخشی صفر نباشد. نمرهٔ زیر ۴۵٪ یعنی ۶ ماه انتظار تا ثبت‌نام بعدی.</p>
<p class="note">جمله‌های این کتاب ساده نگه داشته شده‌اند. همهٔ کلمه‌های استونیایی با غلط‌یاب رسمی Vabamorf بررسی شده‌اند؛ این غلط املایی را می‌گیرد ولی همهٔ غلط‌های دستوری را نه.</p></section>
<section><h2>برنامهٔ درس‌ها</h2><table class='grid syl'><tr><th>#</th><th>تاریخ</th><th>موضوع</th><th></th><th>دستور زبان</th></tr>{rows}</table></section>"""]
    for n in sorted(lessons):
        body.append(lesson_html(lessons[n], metas[n], dates[n]))
    font = lambda f: (FONTS / f).as_uri()
    doc = f"""<!doctype html><html lang="fa" dir="rtl"><head><meta charset="utf-8"><title>Eesti keel B1</title><style>
@font-face {{ font-family: Vazirmatn; font-weight: 400; src: url('{font('vazirmatn-arabic-400-normal.woff2')}'); }}
@font-face {{ font-family: Vazirmatn; font-weight: 700; src: url('{font('vazirmatn-arabic-700-normal.woff2')}'); }}
@font-face {{ font-family: EtSans; font-weight: 400; src: url('{font('noto-sans-latin-400-normal.woff2')}'); }}
@font-face {{ font-family: EtSans; font-weight: 700; src: url('{font('noto-sans-latin-700-normal.woff2')}'); }}
@page {{ size: A4; margin: 16mm 14mm; }}
body {{ font-family: Vazirmatn, EtSans, sans-serif; font-size: 11.5pt; line-height: 1.75; color: #111; background: #fff; }}
bdi.et {{ font-family: EtSans, sans-serif; direction: ltr; unicode-bidi: isolate; color: #1b5e20; }}
h1 {{ font-size: 28pt; margin: 30mm 0 4mm; }} h2 {{ font-size: 17pt; border-bottom: 2px solid #1b5e20; padding-bottom: 2mm; }}
h2 small {{ font-size: 11pt; font-weight: 400; }} h3 {{ font-size: 13pt; margin: 6mm 0 2mm; color: #1b3a5e; }}
.sub {{ font-size: 14pt; }} .note {{ font-size: 9.5pt; color: #555; }}
section {{ break-before: page; }} section.cover {{ break-before: auto; }}
.lhead {{ display: flex; justify-content: space-between; color: #666; font-size: 10pt; }}
table {{ border-collapse: collapse; width: 100%; margin: 2mm 0; }}
th, td {{ border: 1px solid #cfd6df; padding: 1.5mm 2.5mm; vertical-align: middle; }} th {{ background: #eef3f8; }}
tr {{ break-inside: avoid; }}
table.words td.emo {{ font-family: 'Noto Color Emoji'; font-size: 20pt; text-align: center; width: 12mm; }}
table.words td.w bdi {{ font-weight: 700; font-size: 13pt; }}
.sfa {{ color: #444; font-size: 10.5pt; }} .pr {{ color: #777; font-size: 9.5pt; }} .en {{ color: #2b5d8a; font-style: italic; font-size: 9.5pt; direction: ltr; unicode-bidi: isolate; font-family: EtSans, sans-serif; }} table.dlg td.who {{ width: 8mm; text-align: center; }}
table.syl td {{ font-size: 9.5pt; padding: 1mm 2mm; }} table.syl td.d {{ white-space: nowrap; direction: ltr; }} table.syl tr.done td:first-child {{ background: #e3f3e6; }}
.formula {{ background: #f1f6fb; border-radius: 3mm; padding: 2mm 4mm; margin: 2mm 0; font-size: 12pt; }} .items {{ margin: 1mm 0 2mm; }} .answers {{ margin-top: 4mm; font-size: 9.5pt; color: #444; border-top: 1px dashed #aaa; padding-top: 2mm; }}
</style></head><body>{''.join(body)}</body></html>"""
    Path(sys.argv[1]).write_text(doc, encoding="utf-8")
    print("lessons in book:", sorted(lessons))


if __name__ == "__main__":
    main()
