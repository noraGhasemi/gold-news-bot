"""Verify each segment's audio pattern in the final MP4s with ffmpeg silencedetect."""
import json, re, subprocess, sys
work, vdir = sys.argv[1], sys.argv[2]
tl = json.load(open(f"{work}/timeline.json"))
bad_total = 0
for name, segs in tl.items():
    err = subprocess.run(["ffmpeg", "-i", f"{vdir}/{name}.mp4", "-vn", "-af",
                          "silencedetect=noise=-50dB:d=0.9", "-f", "null", "-"],
                         capture_output=True, text=True).stderr
    starts = [float(x) for x in re.findall(r"silence_start: ([\d.]+)", err)]
    ends = [float(x) for x in re.findall(r"silence_end: ([\d.]+)", err)]
    sil = list(zip(starts, ends + [None] * (len(starts) - len(ends))))
    gaps5, gaps15, bad = [], [], []
    for s in segs:
        a = s["start"]; b = a + s["length"]
        w = s["word_sec"]
        # expected silences strictly inside the segment after the lead-in
        exp5 = (a + 0.8 + w, a + 0.8 + w + 5.0)
        exp15 = (a + 0.8 + 2 * w + 5.0, a + 0.8 + 2 * w + 6.5)
        inside = [(x, y) for x, y in sil if y is not None and x > a + 0.4 and y < b - 0.4]
        if len(inside) != 2:
            bad.append((s["num"], "count", len(inside), inside)); continue
        (x1, y1), (x2, y2) = inside
        gaps5.append(y1 - x1); gaps15.append(y2 - x2)
        if abs(x1 - exp5[0]) > 0.15 or abs(y1 - exp5[1]) > 0.15 or abs(x2 - exp15[0]) > 0.15 or abs(y2 - exp15[1]) > 0.15:
            bad.append((s["num"], "timing", inside, exp5, exp15))
    bad_total += len(bad)
    print(f"{name}: {len(segs)} segments, 5s-gap {min(gaps5):.2f}-{max(gaps5):.2f}s, "
          f"1.5s-gap {min(gaps15):.2f}-{max(gaps15):.2f}s, problems {len(bad)}")
    for x in bad[:10]: print("   ", x)
print("TOTAL PROBLEMS", bad_total)
sys.exit(1 if bad_total else 0)
