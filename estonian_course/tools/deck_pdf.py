"""Write deck/offline/tundNN_slides.pdf from the script-free slide files: one slide per page, readable in any
PDF viewer (the Claude app shows HTML files as source text on some devices). Run after static_deck.py.

    python3 tools/deck_pdf.py N /tmp/estonian_build
"""
import json
import subprocess
import sys
from pathlib import Path

from pypdf import PdfWriter

TOOLS = Path(__file__).resolve().parent
COURSE = TOOLS.parent


def main():
    n, work = int(sys.argv[1]), Path(sys.argv[2])
    off = COURSE / "deck" / "offline"
    parts = sorted(off.glob(f"tund{n:02d}_slides_*.html")) or [off / f"tund{n:02d}_slides.html"]
    tmp = work / f"pdf{n:02d}"
    tmp.mkdir(parents=True, exist_ok=True)
    res = subprocess.run(["node", str(TOOLS / "deck_pdf.js"), str(tmp), str(COURSE / "ui.json"), *map(str, parts)],
                         check=True, capture_output=True, text=True)
    pdfs = json.loads(res.stdout.strip().splitlines()[-1])
    w = PdfWriter()
    for f in pdfs:
        w.append(f)
    out = off / f"tund{n:02d}_slides.pdf"
    with open(out, "wb") as fh:
        w.write(fh)
    print(f"{out.name}: {len(w.pages)} pages, {out.stat().st_size / 1e6:.1f} MB")


if __name__ == "__main__":
    main()
