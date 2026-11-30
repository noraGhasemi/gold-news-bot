# Daily cycle (all times Europe/Tallinn)

Repository branch: `claude/estonian-vocab-video-lesson1-5tx3k3`. Always fetch and fast-forward first.
Lesson dates: `tools/build_book.py` → `lesson_dates` (lessons Monday–Friday).

| Time | Days | Task |
|---|---|---|
| 00:00 | Tue–Sat | Ask which words of the lesson that just ended were hard |
| 01:00 | Tue–Sat | If not answered since 00:00, ask again |
| 02:00 | Mon–Fri | Build today's lesson video |
| 07:45 | Mon–Fri | Deliver today's video + push notification |

## 00:00 — hard-words question

1. Lesson L = the lesson whose date was yesterday. If none (e.g. weekend), do nothing.
2. Write `review/state.json`: `{"asked_for_lesson": L, "asked_at": <ISO time>, "answered": false}`; commit, push.
3. Send a short Persian message here listing L's 35 words (Estonian only, comma-separated) and asking which were hard.
4. PushNotification (one line, e.g. "Which words from lesson L were hard? Reply in the chat.").

## 01:00 — reminder

If `review/state.json` says `answered: false` for the lesson asked at 00:00: repeat the question briefly and send a PushNotification. Otherwise do nothing.

## When the learner answers (any time)

1. Match each word they name against all lessons' `words` (Estonian, case-insensitive; accept Persian meanings too). Ask if something is unclear.
2. Next lesson R = the next lesson after L by number. Write `review/lessonRR.json` as a list of
   `[emoji, et, fa, NEW_sentence_et, NEW_sentence_fa]` — the sentence must differ from every earlier example sentence.
   Spell-check the new sentences (Vabamorf, as in `tools/check_lesson.py`).
3. Set `answered: true` in `review/state.json`. Commit, push. Confirm briefly in Persian.
4. If R's video was already built, rebuild it (02:00 steps 3–6).

## 02:00 — build

1. N = `progress.json` → `next_lesson`. If N's date is later than today, stop.
2. If `lessons/lessonNN.json` is missing or not `"format": 3`, write/upgrade it (rules below).
3. `python3 tools/check_lesson.py lessons/lessonNN.json` → 0 problems (Vabamorf spelling, 35 words, no repeated sentences).
   Then `python3 tools/verify_lesson.py N` (TartuNLP grammar correction + Estonian→English translation):
   - any sentence the grammar service would change must be fixed or justified;
   - read every English translation against the Persian meaning; rewrite any sentence that is ambiguous
     or means something else (e.g. «tee» = tea / road / "do!"), then re-run both checks;
   - if a TartuNLP service is down, retry later in the run; never claim a check passed when it did not run.
   (The long-sound pronunciation check runs inside `tools/video.py` on every clip.)
4. `python3 tools/video.py N /tmp/estonian_build` → must exit 0 (pronunciation length check, render,
   clip completeness, and every planned pause: 4.0 s / 1.5 s / 0.5 s between words in sentences).
   Needs api.tartunlp.ai. If the TTS API fails, never use another voice; report at 07:45.
5. Look at 3 frames (a word, a text and a grammar slide): spelling, Persian RTL, nothing cut off.
6. Rebuild the book PDF (`tools/build_book.py` + `tools/print_pdf.js` → `Eesti_keel_kursus.pdf`).
7. `next_lesson` = N+1. Commit video, timeline, lessons, review, PDF, progress; push.
8. No message or notification at night.
9. Buffer: make sure lessons N+1 … N+3 exist in format 3; write/upgrade missing ones, check, commit, push.

## 07:45 — delivery

Find today's lesson; send `videos/lessonNN.mp4` with SendUserFile (status: proactive, Persian caption with number and title), then PushNotification.
If missing: build it now (02:00 steps); if that fails, explain in Persian and notify.

## Writing a lesson (format 3)

- `"format": 3`, follow `syllabus.json` for title and grammar topic; beginner-friendly, cumulative.
- Exactly 40 new words: `[emoji, et, fa, sentence_et, sentence_fa]`. Never repeat an example sentence
  (within the lesson or from earlier lessons). Recognisable emoji, no repeats inside a lesson.
- `text`: title + at least as many sentences as words (≥ 40, aim 45–70) `[et, fa]`; every lesson word appears
  in at least one sentence (checked by lemma); a connected story/letter/dialogue that also recycles earlier words.
  From about lesson 30, model the text type on official Harno B1 sample tasks (personal letter, announcement, dialogue) and cite them.
- `grammar`: `title_fa`, `explain_fa` (4–8 Persian explanation lines, Estonian in `[[...]]`), `formula_fa` (3–6 lines),
  8–12 `examples` `[et, fa]`. Generate case and verb forms with Vabamorf `synthesize` instead of from memory.
- Pronunciation guide lines are generated automatically by `tools/translit.py` (do not write them by hand).
- Speech (`tools/video.py`): normal speed (1.0) everywhere — slowing the voice down degraded its quality.
  Sentences are read word by word with exactly 0.5 s between words; each word is synthesised as a
  one-word sentence («Jää.»). Every clip's TTS durations are checked for collapsed long sounds.
- Avoid sentences whose meaning is ambiguous for a learner (homonyms like «tee», «taevas»); the translation check exposes them.
- Keep `explain`, `dialogue`, `exercises` for the book.
- No Persian in code or code comments.
