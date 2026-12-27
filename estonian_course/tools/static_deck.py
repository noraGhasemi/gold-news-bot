"""Write deck/offline/tundNN_slides.html: the same pages as the scripted deck, but finished HTML that works
with JavaScript switched off (the Claude app preview and phone file viewers run no scripts).

Pages change with hidden radio buttons and CSS; each page has its own audio player; the typing quiz becomes a
self-check list (meaning shown, answer and audio behind a tap).

    python3 tools/static_deck.py N /tmp/estonian_build
"""
import base64
import html
import json
import re
import subprocess
import sys
from pathlib import Path

TOOLS = Path(__file__).resolve().parent
COURSE = TOOLS.parent
sys.path.insert(0, str(TOOLS))
from deck_video import small_mp3  # noqa: E402

EXTRA_CSS = """
html,body{height:auto}
body{overflow:auto;display:block}
.nav{position:absolute;left:-9999px}
.sp{display:none;min-height:100vh;flex-direction:column}
.sp .page{flex:1;display:flex}
.sp audio{display:block;width:calc(100% - 32px);max-width:760px;margin:10px auto 0}
.snav{position:sticky;bottom:0;display:flex;gap:10px;justify-content:center;padding:10px 16px calc(10px + env(safe-area-inset-bottom,0px));background:var(--bg);border-top:1px solid var(--line)}
.snav label{flex:1;max-width:240px;text-align:center;padding:14px 10px;border-radius:14px;border:2px solid var(--blue);color:var(--blue);font:700 18px Vazirmatn,sans-serif;cursor:pointer;user-select:none}
.snav label.nx{background:var(--blue);color:#fff}
.snav label.off{visibility:hidden}
.sp .gt bdi.et{white-space:nowrap}
.hint{max-width:760px;margin:8px auto 0;padding:0 16px;text-align:center;color:var(--pr);font-size:15px}
.sq{max-width:760px;margin:0 auto;padding:6px 16px 20px;text-align:right}
.sq details{border:1px solid var(--line);border-radius:12px;padding:10px 14px;margin:8px 0}
.sq summary{cursor:pointer;font-size:19px;list-style:none}
.sq summary::-webkit-details-marker{display:none}
.sq .ans{direction:ltr;text-align:left;margin-top:8px}
.sq .ans b{font-size:24px}
.sq audio{width:100%;margin-top:6px}
"""


PART_LIMIT = 4_000_000


def data_uri(deck: Path, rel: str) -> str:
    return "data:audio/mpeg;base64," + base64.b64encode(small_mp3(deck / rel)).decode()


def main():
    n, work = int(sys.argv[1]), Path(sys.argv[2])
    deck = COURSE / "deck" / f"lesson{n:02d}"
    scripted = COURSE / "deck" / "offline" / f"tund{n:02d}.html"
    out = COURSE / "deck" / "offline" / f"tund{n:02d}_slides.html"
    ui = json.loads((COURSE / "ui.json").read_text(encoding="utf-8"))
    raw = (deck / "index.html").read_text(encoding="utf-8")
    data = json.loads(re.search(r'<script type="application/json" id="data">(.*?)</script>', raw, re.S).group(1))
    pages, meta = data["pages"], data["meta"]

    work.mkdir(parents=True, exist_ok=True)
    dump = work / f"static{n:02d}.json"
    subprocess.run(["node", str(TOOLS / "deck_static_dump.js"), str(scripted), str(dump)], check=True)
    rendered = json.loads(dump.read_text(encoding="utf-8"))
    if len(rendered["pages"]) != len(pages):
        raise SystemExit("rendered page count differs from the deck data")

    esc = html.escape
    total = len(pages)
    title = f"Tund {n} · {meta.get('title_et', '')}"
    cells = []
    for i, (pg, inner) in enumerate(zip(pages, rendered["pages"])):
        if pg.get("kind") == "quiz":
            items = []
            for k, q in enumerate(pg["items"], 1):
                player = f'<audio controls preload="none" src="{data_uri(deck, q["audio"])}"></audio>' if q.get("audio") else ""
                items.append(f'<details><summary>{k}. {esc(q.get("emoji", ""))} <span class="fa">{esc(q["fa"])}</span>'
                             f' · <bdi class="en">{esc(q.get("en", ""))}</bdi></summary>'
                             f'<div class="ans"><b class="et">{esc(q["et"])}</b>{player}</div></details>')
            inner = (f'<div class="sq"><div class="gt fa">{esc(ui["static_quiz_title"])}</div>'
                     f'<p class="fa">{esc(ui["static_quiz_hint"])}</p>{"".join(items)}</div>')
            player = ""
        else:
            player = f'<audio controls preload="none" src="{data_uri(deck, pg["audio"])}"></audio>' if pg.get("audio") else ""
            inner = f'<section class="page">{inner}</section>'
        cells.append((player, inner))

    # The app's file preview shows a large page as source text instead of rendering it (lesson 2 at 9.0 MB),
    # so the deck is cut into consecutive parts of at most PART_LIMIT bytes, each a complete page of its own.
    parts, cur, size = [], [], 0
    for i, (player, inner) in enumerate(cells):
        sz = len(player) + len(inner) + 2000
        if cur and size + sz > PART_LIMIT:
            parts.append(cur)
            cur, size = [], 0
        cur.append(i)
        size += sz
    parts.append(cur)

    old = sorted(out.parent.glob(f"tund{n:02d}_slides*.html"))
    for f in old:
        f.unlink()
    for k, idx in enumerate(parts, 1):
        name = out if len(parts) == 1 else out.with_name(f"tund{n:02d}_slides_{k}.html")
        body = []
        for j, i in enumerate(idx):
            player, inner = cells[i]
            notes = []
            if i == 0:
                notes.append(ui["static_hint"])
            if j == 0 and k > 1:
                notes.append(ui["static_prev_part"].format(k=k, j=k - 1))
            if j == len(idx) - 1 and k < len(parts):
                notes.append(ui["static_next_part"].format(k=k + 1))
            hint = "".join(f'<p class="hint fa">{esc(t)}</p>' for t in notes)
            prev_l = f'<label for="r{j - 1}">← {esc(ui["static_prev"])}</label>' if j else '<label class="off">.</label>'
            next_l = (f'<label class="nx" for="r{j + 1}">{esc(ui["static_next"])} →</label>' if j < len(idx) - 1
                      else '<label class="off">.</label>')
            part_l = f' · {esc(ui["static_part"].format(k=k, n=len(parts)))}' if len(parts) > 1 else ""
            tail = hint if j == len(idx) - 1 and k < len(parts) else ""
            head_hint = hint if not tail else ""
            body.append(f'<div class="sp" id="p{j}"><header class="top"><h1>{esc(title)}</h1>'
                        f'<div class="meta"><span>{i + 1} / {total}{part_l}</span></div></header>{player}{head_hint}{inner}{tail}'
                        f'<nav class="snav">{prev_l}{next_l}</nav></div>')
        radios = "".join(f'<input class="nav" type="radio" name="s" id="r{j}"{" checked" if j == 0 else ""}>'
                         for j in range(len(idx)))
        show = ",".join(f"#r{j}:checked~#p{j}" for j in range(len(idx))) + "{display:flex}"
        doc = ('<!doctype html>\n<html lang="et"><head><meta charset="utf-8">'
               '<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">'
               f'<title>{esc(title)}</title>'
               '<link href="https://fonts.googleapis.com/css2?family=Noto+Sans:ital,wght@0,400;0,700;1,400&family=Vazirmatn:wght@400;700&display=swap" rel="stylesheet">'
               f'<style>{rendered["css"]}\n{EXTRA_CSS}\n{show}</style></head><body>{radios}{"".join(body)}</body></html>')
        if "<script" in doc.lower():
            raise SystemExit("a script slipped into the static page")
        name.write_text(doc, encoding="utf-8")
        print(f"{name.name}: pages {idx[0] + 1}-{idx[-1] + 1} of {total}, no scripts, {name.stat().st_size / 1e6:.1f} MB")

if __name__ == "__main__":
    main()
