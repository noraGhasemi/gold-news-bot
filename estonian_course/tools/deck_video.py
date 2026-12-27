"""Turn a built lesson deck into files that open anywhere: one self-contained HTML page and one video.

Usage: python3 deck_video.py <lesson_number> <work_dir>
Reads:  deck/lessonNN/index.html and deck/lessonNN/a/*.mp3 (built by deck.py)
Writes: deck/offline/tundNN.html (audio embedded) and deck/offline/tundNN.mp4

Video: every deck page as a still image (phone portrait, 720 px wide) for the length of its own
audio plus 1.5 s; pages without audio stay 3 s. H.264 + AAC, 30 fps.
Checks: every page captured, the video decodes to the end, audio and video lengths agree.
"""
import base64
import json
import re
import subprocess
import sys
from pathlib import Path

COURSE = Path(__file__).resolve().parent.parent
TOOLS = Path(__file__).resolve().parent
HOLD_AFTER_AUDIO, TITLE_SECONDS = 1.5, 3.0


def run(cmd):
    return subprocess.run(cmd, check=True, capture_output=True, text=True)


def small_mp3(path: Path) -> bytes:
    """The clip at 32 kb/s mono: the offline file carries every clip inline, and phones open it more reliably small."""
    return subprocess.run(["ffmpeg", "-v", "error", "-i", str(path), "-ac", "1", "-c:a", "libmp3lame", "-b:a", "32k",
                           "-f", "mp3", "-"], check=True, capture_output=True).stdout


def offline_html(deck: Path, out: Path):
    html = (deck / "index.html").read_text(encoding="utf-8")
    html = re.sub(r'"audio": "(a/[\w-]+\.mp3)"',
                  lambda m: '"audio": "data:audio/mpeg;base64,' + base64.b64encode(small_mp3(deck / m.group(1))).decode() + '"',
                  html)
    head = '<!doctype html>\n<html><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">\n'
    out.write_text(head + html, encoding="utf-8")


def duration(path: Path) -> float:
    return float(run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(path)]).stdout)


def main():
    n, work = int(sys.argv[1]), Path(sys.argv[2])
    deck = COURSE / "deck" / f"lesson{n:02d}"
    off = COURSE / "deck" / "offline"
    off.mkdir(parents=True, exist_ok=True)
    html_out, mp4_out = off / f"tund{n:02d}.html", off / f"tund{n:02d}.mp4"
    offline_html(deck, html_out)

    raw = (deck / "index.html").read_text(encoding="utf-8")
    data = json.loads(re.search(r'<script type="application/json" id="data">(.*?)</script>', raw, re.S).group(1))
    pages = data["pages"]
    shots = work / f"shots{n:02d}"
    shots.mkdir(parents=True, exist_ok=True)
    for old in list(shots.glob("*.png")) + list(shots.glob("*.json")):
        old.unlink()
    print(run(["node", str(TOOLS / "deck_shots.js"), str(html_out), str(shots), str(len(pages))]).stdout.strip())
    if len(list(shots.glob("p[0-9][0-9][0-9].png"))) != len(pages):
        raise SystemExit("not every page was captured")

    seg_dir = work / f"seg{n:02d}"
    seg_dir.mkdir(parents=True, exist_ok=True)
    lines, expected = [], 0.0
    common = ["-vf", "scale=720:-2,format=yuv420p", "-r", "30", "-c:v", "libx264", "-tune", "stillimage",
              "-preset", "veryfast", "-c:a", "aac", "-b:a", "96k", "-ar", "44100", "-ac", "1"]
    def piece(img, seg, audio, start, secs):
        if audio:
            src = ["-ss", f"{start:.3f}", "-i", str(audio), "-af", f"apad=whole_dur={secs:.3f}"]
        else:
            src = ["-f", "lavfi", "-t", f"{secs}", "-i", "anullsrc=r=44100:cl=mono"]
        run(["ffmpeg", "-y", "-v", "error", "-loop", "1", "-framerate", "30", "-t", f"{secs:.3f}", "-i", str(img)]
            + src + common + ["-t", f"{secs:.3f}", str(seg)])
        lines.append(f"file '{seg}'")

    for i, pg in enumerate(pages, 1):
        img = shots / f"p{i:03d}.png"
        if not pg.get("audio"):
            piece(img, seg_dir / f"s{i:03d}.mp4", None, 0, TITLE_SECONDS)
            expected += TITLE_SECONDS
            continue
        audio = deck / pg["audio"]
        total = duration(audio) + HOLD_AFTER_AUDIO
        # (start time, picture): the word being read is shown highlighted at the top of the screen
        cuts = [(0.0, img)]
        if pg.get("marks"):
            cuts = [(float(t), shots / f"p{i:03d}_r{r:02d}.png") for t, r in pg["marks"]]
            cuts[0] = (0.0, cuts[0][1])
        elif (shots / f"p{i:03d}_end.json").exists():
            info = json.loads((shots / f"p{i:03d}_end.json").read_text())
            cuts = [(0.0, img), (total * info["ch"] / info["sh"], shots / f"p{i:03d}_end.png")]
        for k, (start, pic) in enumerate(cuts):
            end = cuts[k + 1][0] if k + 1 < len(cuts) else total
            piece(pic, seg_dir / f"s{i:03d}_{k:02d}.mp4", audio, start, end - start)
        expected += total
    lst = seg_dir / "list.txt"
    lst.write_text("\n".join(lines) + "\n")
    run(["ffmpeg", "-y", "-v", "error", "-f", "concat", "-safe", "0", "-i", str(lst), "-c", "copy",
         "-movflags", "+faststart", str(mp4_out)])

    run(["ffmpeg", "-v", "error", "-i", str(mp4_out), "-f", "null", "-"])
    streams = run(["ffprobe", "-v", "error", "-show_entries", "stream=codec_type,duration", "-of", "json", str(mp4_out)]).stdout
    d = {s["codec_type"]: float(s["duration"]) for s in json.loads(streams)["streams"]}
    if abs(d["video"] - d["audio"]) > 0.5 or abs(d["video"] - expected) > 2.0:
        raise SystemExit(f"length mismatch: {d}, expected {expected:.1f} s")
    print(f"tund{n:02d}: {len(pages)} pages, {d['video'] / 60:.1f} min, {mp4_out.stat().st_size / 1e6:.1f} MB video, "
          f"{html_out.stat().st_size / 1e6:.1f} MB offline page")


if __name__ == "__main__":
    main()
