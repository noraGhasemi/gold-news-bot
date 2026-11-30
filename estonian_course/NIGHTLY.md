# Daily cycle (all times Europe/Tallinn)

Repository branch: `claude/estonian-vocab-video-lesson1-5tx3k3`. Always fetch and fast-forward first.
Lesson dates: `tools/build_book.py` → `lesson_dates` (lessons Monday–Friday).

| Time | Days | Task |
|---|---|---|
| 00:00 | Tue–Sat | Quiz on the words of the lesson that just ended |
| 01:00 | Tue–Sat | If the quiz is not answered, remind again |
| 02:00 | Mon–Fri | Build today's lesson video |
| 07:45 | Mon–Fri | Deliver today's video + push notification |

## 00:00 — nightly quiz on the lesson that just ended

1. Lesson L = the lesson whose date was yesterday. If none (weekend), do nothing.
2. Build the quiz from L's 40 words (random choice, different every night) and save it with the answer key to
   `review/quiz_LL.json` (`{"lesson": L, "asked_at": ..., "items": [...], "answered": false}`):
   - Part A, 10 items — Persian meaning → write the Estonian word (spelling incl. õ ä ö ü and double letters counts).
   - Part B, 8 items — Estonian word → Persian meaning.
   - Part C, 3 items — short Persian sentence → write it in Estonian, using this lesson's words and grammar formula.
     The key sentence must pass Vabamorf spell check; accept any other correct Estonian answer.
   - Part D, 2 items — read a lesson sentence aloud, then compare with the video (self-check; Claude cannot hear audio).
   Also write `review/state.json`: `{"asked_for_lesson": L, "asked_at": ..., "answered": false}`. Commit, push.
3. Send the quiz here in Persian, numbered (A1…A10, B1…B8, C1…C3, D1–D2), asking for answers in one message
   and, optionally, any other words that felt hard. Then PushNotification ("Lesson L quiz is ready").

## 01:00 — reminder

If `review/state.json` says `answered: false` for the quiz asked at 00:00: send a short reminder here and a PushNotification. Otherwise do nothing.

## When the learner answers the quiz (any time)

1. Grade every item against `review/quiz_LL.json`: case and final punctuation do not matter; a wrong letter,
   missing ä/õ/ö/ü or a single letter where a double is needed (kas/kass) is wrong — say exactly what differs.
   For Part C judge grammar and meaning; check the learner's sentence with Vabamorf and, if useful, the TartuNLP
   grammar/translation services. Give the score per part and in total, and the correct form for every mistake
   (with the Persian pronunciation guide from `tools/translit.py`).
2. Review words for the next lesson R = every word answered wrong in Parts A–B, every lesson word misused in Part C,
   plus any words the learner named as hard. Write `review/lessonRR.json` as `[emoji, et, fa, NEW_sentence_et, NEW_sentence_fa]`
   (new sentence, never used before, spell-checked).
3. Save the answers and score in `review/quiz_LL.json`, set `answered: true` there and in `review/state.json`; commit, push.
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
