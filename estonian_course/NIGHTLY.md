# Daily cycle (all times Europe/Tallinn)

Repository branch: `claude/estonian-vocab-video-lesson1-5tx3k3`. Always fetch and fast-forward first.
Lesson dates: `tools/build_book.py` → `lesson_dates` (lessons Monday–Friday).

| Time | Days | Task |
|---|---|---|
| 20:00 | Mon–Fri | Quiz on today's lesson (B1-exam style) |
| 23:00 | Mon–Fri | If the quiz is not answered, remind |
| 00:00 | Tue–Sat | If still not answered, remind again |
| 02:00 | Mon–Fri | Build today's interactive lesson deck (replaces the video) |
| 07:45 | Mon–Fri | Send today's deck link + push notification |

## 20:00 — quiz on today's lesson (B1-exam style)

The quiz looks like the Harno B1 exam: everything in Estonian, no Persian↔Estonian translation tasks.
Exam conventions: multiple choice with 3 options (a/b/c, sometimes pictures), recordings played twice,
gap-fill with a word bank, short writing tasks. Difficulty and length follow the lesson's level and only use
words/grammar taught up to lesson L (plus the review words).

1. Lesson L = today's lesson. If none, or `review/quiz_LL.json` already exists, do nothing.
2. Write `review/quiz_LL.json` with the answer key (`"answered": false`), choosing different items every night:
   - **I Kuulamine** (4–6 items): each item has `audio` (1–3 short sentences, natural speech) and a question with
     3 options; for early lessons options may be emoji pictures (like the exam's picture options).
     Make the MP3: `python3 tools/quiz_audio.py review/quiz_LL.json review/quiz_LL_listening.mp3 /tmp/estonian_build`.
   - **II Lugemine** (6–10 items): a short text built from the lesson (3-option questions about it); match short
     messages/signs to situations or pictures; gap-fill with a word bank (bank has 1–2 extra words).
   - **III Grammatika ja sõnavara** (6–10 items): put scrambled words in order; transform a sentence
     (jaatav ↔ eitav; statement ↔ kas-question; later: present ↔ past, singular ↔ plural, as taught so far);
     choose the correct form (3 options).
   - **IV Kirjutamine** (1 task): lessons 1–10: 3–5 sentences about a picture/situation using the lesson's formula;
     lessons 11–34: a message/form of about 30–50 words; from lesson 35: the exam task — letter or story of about 100 words.
   - **V Rääkimine** (2–3 exam-style personal questions, e.g. «Mis su nimi on?»): answer aloud first, then type the
     answer; the typed answer is graded, pronunciation is a self-check with the video (Claude cannot hear audio).
   Instructions are in Estonian (exam wording: «Kuulake ja valige õige vastus.», «Lugege teksti.», «Pange sõnad
   õigesse järjekorda.», «Muutke lause eitavaks.», «Kirjutage.»). Lessons 1–10 only: a short Persian hint after
   each instruction line. Every Estonian line must pass the Vabamorf spell check; answer keys must be unambiguous.
   Also write `review/state.json`: `{"asked_for_lesson": L, "asked_at": ..., "answered": false}`. Commit, push.
3. Send the listening MP3 with SendUserFile, then the quiz text here (numbered: I.1…, II.1…, III.1…, IV, V.1…),
   asking for all answers in one message (e.g. «I.1 b, I.2 a, …»), plus any words that felt hard.
   Then PushNotification ("Lesson L quiz is ready").

## 23:00 and 00:00 — reminders

L = today's lesson at 23:00, yesterday's lesson at 00:00. If `review/state.json` shows the quiz for L is
still `answered: false`, send a short Persian reminder here and a PushNotification. Otherwise do nothing.

## When the learner answers the quiz (any time)

1. Grade every item against `review/quiz_LL.json`. Multiple choice: exact. Word order / transformation / gap-fill:
   case and final punctuation do not matter; a wrong letter, missing ä/õ/ö/ü or a single letter where a double is
   needed (kas/kass) is wrong — say exactly what differs. Writing and typed speaking answers: judge task completion,
   grammar and vocabulary like the exam (check with Vabamorf and, when useful, the TartuNLP grammar/translation
   services); list each error with the correct form and its Persian pronunciation guide (`tools/translit.py`).
   Give points per part and a total percentage; note that the real exam needs ≥ 60 % and no part at 0.
2. Review words for the next lesson R = lesson words behind every wrong answer, plus words the learner named as hard.
   Write `review/lessonRR.json` as `[emoji, et, fa, NEW_sentence_et, NEW_sentence_fa]` (new, never-used, spell-checked sentence).
3. Save answers and score in `review/quiz_LL.json`, set `answered: true` there and in `review/state.json`; commit, push.
4. If R's video was already built, rebuild it (02:00 steps 3–6).

## 02:00 — build

1. N = `progress.json` → `next_lesson`. If N's date is later than today, stop.
2. If `lessons/lessonNN.json` is missing or not `"format": 4`, write/upgrade it (rules below).
3. `python3 tools/check_lesson.py lessons/lessonNN.json` → 0 problems (Vabamorf spelling, 35 words, no repeated sentences).
   Then `python3 tools/verify_lesson.py N` (TartuNLP grammar correction + Estonian→English translation):
   - any sentence the grammar service would change must be fixed or justified;
   - read every English translation against the Persian meaning; rewrite any sentence that is ambiguous
     or means something else (e.g. «tee» = tea / road / "do!"), then re-run both checks;
   - if a TartuNLP service is down, retry later in the run; never claim a check passed when it did not run.
   (The long-sound pronunciation check runs inside `tools/video.py` on every clip.)
4. The learner asked for an interactive deck instead of a video (2026-12-01). Build it:
   `python3 tools/deck.py N /tmp/estonian_build` → must finish without errors (it runs the per-clip
   long-sound pronunciation check). Each page loops: word, 4 s, word, 1.5 s, sentence (0.5 s between words),
   then 5 s of silence while the page stays open. Publish `deck/lessonNN/index.html` as a new Artifact
   (icon "book", `root` = deck/lessonNN, `files` = every a/*.mp3) and add its URL to `deck/links.json`.
   Make a video with `tools/video.py` only if the learner asks for one.
   Needs api.tartunlp.ai. If the TTS API fails, never use another voice; report at 07:45.
5. Open the deck at 390x844 in Playwright (wrap it in a doctype/charset/viewport page): no page errors,
   no horizontal scroll; screenshot a word, a text and a grammar page and look at them.
6. Rebuild the book PDF (`tools/build_book.py` + `tools/print_pdf.js` → `Eesti_keel_kursus.pdf`).
7. `next_lesson` = N+1. Commit video, timeline, lessons, review, PDF, progress; push.
8. No message or notification at night.
9. Buffer: make sure lessons N+1 … N+3 exist in format 4; write/upgrade missing ones, check, commit, push.

## 07:45 — delivery

Find today's lesson; send its deck link from `deck/links.json` here (Persian, with number and title), then
PushNotification. If it is missing: build it now (02:00 steps); if that fails, explain in Persian and notify.

## Writing a lesson (format 4)

- `"format": 4`, follow `syllabus.json` for title and grammar topic; beginner-friendly, cumulative.
- Exactly 40 new words: `[emoji, et, fa, sentence_et, sentence_fa, en, sentence_en]`, plus an optional 8th element
  `{"opp","opp_fa","opp_en","sent_et","sent_fa","sent_en"}` when the example sentence has an adjective with a clear
  opposite (hot/cold, big/small, open/closed, new/old, long/short, hard/easy, good/bad, clean/dirty, black/white,
  interesting/boring …): same sentence with the opposite adjective. Avoid ambiguous opposites (e.g. «must» = black/dirty).
- `work`: exactly 5 extra words for the learner's job in a pizzeria (ordering, opening hours, waiting time, toppings,
  «without …», payment, delivery …), same 7-field rows, practical sentences a customer or colleague would say.
  Never repeat earlier work words; build up a pizzeria vocabulary over the course. Never repeat an example sentence
  (within the lesson or from earlier lessons). Recognisable emoji, no repeats inside a lesson.
- `text`: title + at least as many sentences as words (≥ 40, aim 45–70) `[et, fa, en]`; every lesson word appears
  in at least one sentence (checked by lemma); a connected story/letter/dialogue that also recycles earlier words.
  From about lesson 30, model the text type on official Harno B1 sample tasks (personal letter, announcement, dialogue) and cite them.
- `grammar`: `title_fa`, `explain_fa` (4–8 Persian explanation lines, Estonian in `[[...]]`), `formula_fa` (3–6 lines),
  8–12 `examples` `[et, fa]`. Generate case and verb forms with Vabamorf `synthesize` instead of from memory.
- English: natural English for every word, example sentence and text sentence (written by Claude, cross-checked against
  the TartuNLP translation in `verify/`); keep personal names as names (Tamm, Kask). No English in the grammar section.
- Pronunciation guide lines are generated automatically by `tools/translit.py` (do not write them by hand).
- Speech (`tools/video.py`): normal speed (1.0) everywhere — slowing the voice down degraded its quality.
  Sentences are read word by word with exactly 0.5 s between words; each word is synthesised as a
  one-word sentence («Jää.»). Every clip's TTS durations are checked for collapsed long sounds.
- Avoid sentences whose meaning is ambiguous for a learner (homonyms like «tee», «taevas»); the translation check exposes them.
- Keep `explain`, `dialogue`, `exercises` for the book.
- No Persian in code or code comments.
