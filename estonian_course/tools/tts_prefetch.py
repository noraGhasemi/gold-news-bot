"""Usage: python3 tools/tts_prefetch.py <lesson_number> <work_dir>
Fill the TTS cache for a lesson deck in parallel (same voice, same keys as tools/video.tts)."""
import sys, json
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
sys.path.insert(0, str(Path(__file__).resolve().parent))
import video
n, work = int(sys.argv[1]), Path(sys.argv[2])
cache = work / 'tts_cache'
items = video.build_items(n, None, None)
speeds = {"tts": video.SPEED, "slow": video.SLOW_SPEED}
jobs = list(dict.fromkeys((x, speeds[k]) for it in items for k, x in it["plan"] if k in speeds))
tap = []
for it in items:
    it = it["slide"]
    for w in it.get("rows", []):
        tap += [w.get("et"), w.get("sent_et"), w.get("opp_et")]
        bd = w.get("bd") or {}
        tap += [c["et"] for c in bd.get("chips", [])]
        tap += [r[0] for t in bd.get("tables", []) for _, rows in t["parts"] for r in rows]
    for r in (it.get("table") or {}).get("rows", []):
        tap += [c["et"] for c in r if isinstance(c, dict) and c.get("et")]
for t in dict.fromkeys(x for x in tap if x):
    jobs.append((video.tts_form(t.replace(" / ", ", ")), video.SPEED))
jobs = [j for j in dict.fromkeys(jobs) if not (cache / ('v' + __import__('hashlib').sha1(f'{video.SPEAKER}|{j[1]}|{video.spoken(j[0])}'.encode()).hexdigest()[:16] + '.json')).exists()]
print(len(jobs), 'texts', flush=True)
done = [0]
def go(j):
    video.tts(j[0], cache, j[1]); done[0] += 1
    if done[0] % 100 == 0: print(done[0], flush=True)
with ThreadPoolExecutor(4) as ex:
    list(ex.map(go, jobs))
print('prefetch done', flush=True)
