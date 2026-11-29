# Estonian vocabulary, lesson 1 (121 words)

| File | Words | Length |
|---|---|---|
| lesson01_part1.mp4 | 1–31 | 6:28 |
| lesson01_part2.mp4 | 32–62 | 6:39 |
| lesson01_part3.mp4 | 63–92 | 6:16 |
| lesson01_part4.mp4 | 93–121 | 6:13 |
| lesson01_all.mp4 | 1–121 | 25:36 |

Voice: TartuNLP neural TTS (`https://api.tartunlp.ai/text-to-speech/v2`), speaker `mari`, speed `0.75`.
Video: 1920x1080, H.264 High, yuv420p, 30 fps; audio AAC 160 kbit/s mono 44.1 kHz.

Per word: 0.8 s silence, word, 5 s silence, word, 1.5 s silence, sentence, 2 s silence
(each segment padded by < 1 frame so slide changes land on frame boundaries).

## Rebuild

```
python3 src/tts.py <tts_cache>                      # downloads + caches audio
node src/render.js <slides_dir>                     # needs playwright
python3 src/assemble.py <tts_cache> <slides_dir> <work_dir> .
python3 src/check_silence.py <work_dir> .           # verifies word / 5 s / word / 1.5 s / sentence
```

The TartuNLP API terms allow non-commercial use only.
