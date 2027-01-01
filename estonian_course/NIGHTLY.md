# Daily cycle (all times Europe/Tallinn)

Repository branch: `claude/estonian-vocab-video-lesson1-5tx3k3`. Always fetch and fast-forward first.
Lesson dates: `tools/build_book.py` → `lesson_dates` (lessons Monday–Friday).

| Time | Days | Task |
|---|---|---|
| 20:00 | Mon–Fri | Exam after every 5 lessons (B1-exam style): only on the day of lesson 5, 10, 15, … |
| 23:00 | Mon–Fri | If the quiz is not answered, remind |
| 00:00 | Tue–Sat | If still not answered, remind again |
| 02:00 | Mon–Fri | Build today's interactive lesson deck (replaces the video) |
| 07:45 | Mon–Fri | Send today's deck link + push notification |

## 20:00 — exam after every 5 lessons (B1-exam style)

The learner (2027-01-01): "I want an exam after every 5 lessons." So there is no nightly quiz any more.
Lesson L = today's lesson. Only when L is a multiple of 5 (5, 10, 15, …) and `review/quiz_LL.json` does not exist,
build ONE exam covering lessons L-4 … L (all their words count; items spread over the five lessons), with the
format below; name it `review/quiz_LL.json` (LL = L). Every other evening: do nothing, send nothing.
The old per-lesson quizzes (`review/quiz_01.json`, `review/quiz_03.json`) stay available; grade them only if the
learner answers them.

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

Only for the 5-lesson exam, and only on the evening it was sent (23:00) and the night after (00:00): if
`review/state.json` shows that exam still `answered: false`, send a short Persian reminder here and a
PushNotification. Otherwise, and on all other nights, do nothing (no reminders for the old per-lesson quizzes).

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
2. Current series (from 2026-12-25): lesson N = Keeleklikk unit N (rules: "Keeleklikk units" below). If
   `lessons/lessonNN.json` is missing, write it. Unit N >= 2 needs the Keeleklikk login (KEELEKLIKK_EMAIL /
   KEELEKLIKK_PASSWORD in the environment settings); without it, stop and report at 07:45 (never invent words).
3. `python3 tools/check_lesson.py lessons/lessonNN.json` → 0 problems (format 9: 100 new words, none taught before, every word with a new sentence, sentences only with known words or noted forms, review rows from earlier lessons).
   Then `python3 tools/verify_lesson.py N` (TartuNLP grammar correction + Estonian→English translation):
   - any sentence the grammar service would change must be fixed or justified;
   - read every English translation against the Persian meaning; rewrite any sentence that is ambiguous
     or means something else (e.g. «tee» = tea / road / "do!"), then re-run both checks;
   - if a TartuNLP service is down, retry later in the run; never claim a check passed when it did not run.
   (The long-sound pronunciation check runs inside `tools/video.py` on every clip.)
4. The learner asked for an interactive deck instead of a video (2026-12-01). Build it:
   `python3 tools/deck.py N /tmp/estonian_build` → must finish without errors (it runs the per-clip
   long-sound pronunciation check). Each page loops (see the audio rule below), then 5 s of silence while the page stays open. Publish `deck/lessonNN/index.html` as a new Artifact
   (icon "book", `root` = deck/lessonNN, `files` = every a/*.mp3) and add its URL to `deck/links.json`.
   Then `python3 tools/deck_video.py N /tmp/estonian_build` → `deck/offline/tundNN.mp4` (and a self-contained
   `tundNN.html`). The learner cannot open the deck link in their app (2026-12-15): always send the MP4 with
   SendUserFile (display "render") together with the link.
   Needs api.tartunlp.ai. If the TTS API fails, never use another voice for Estonian; report at 07:45.
   Audio pattern (learner's request 2026-12-18, format 8): the word twice, then its sentence twice, all at
   NORMAL speed (no slow reading). Meanings are NOT spoken; they are written in Persian AND English
   everywhere: word cards (fields 2 and 5), "gloss_en" beside "gloss", grammar examples [et, fa, en],
   table "ex" cells [et, fa, en] and an "en" column next to every meaning column.
   The deck ends with a writing test (built automatically from the lesson's words): the learner sees the
   meaning, types the Estonian word (buttons for õ ä ö ü š ž), presses check; wrong letters are marked.
   Audio files carry a content hash in their name, so publish new names and remove the old ones.
4b. Speaking practice (learner, 2026-12-29 and 2027-01-01): `practice/lessonNN.tsv` = one everyday sentence for
   EVERY word of the lesson (columns: Estonian, Persian, English, the lesson word it practises), real and common,
   only words taught in lessons 1…N (plus their noted forms), never a sentence already used in any lesson deck or
   practice file. Check: `python3 tools/practice_check.py N` → 0 problems (e-ga style lesson forms may be flagged
   by the speller only); TartuNLP grammar + back-translation on every sentence, fix real errors (e.g. mass nouns
   after «Kas siin on …?» need the partitive; «vii» = take away, not bring). Then
   `python3 tools/practice.py N /tmp/estonian_build` and a new Artifact (icon "chat", all files), URL in
   `deck/links.json` → `practice`.
5. Open the deck at 390x844 in Playwright (wrap it in a doctype/charset/viewport page): no page errors,
   no horizontal scroll; screenshot a word, a text and a grammar page and look at them.
6. No PDF (learner, 2026-12-17: "I do not want a PDF"). Deliver the interactive slides instead: send
   `deck/offline/tundNN.html` with SendUserFile (display "render") together with the MP4 and the deck link.
7. `next_lesson` = N+1. Commit video, timeline, lessons, review, PDF, progress; push.
8. No message or notification at night.
9. Buffer: only when the next units' Keeleklikk pages are available (login); never guess a unit's words.

## 07:45 — delivery

Find today's lesson; send its deck link from `deck/links.json` here (Persian, with number and title), then
PushNotification. If it is missing: build it now (02:00 steps); if that fails, explain in Persian and notify.

## Keeleklikk units (current series, learner 2026-12-25)

The learner studies Keeleklikk at the same pace: "lesson 1 = all of chapter 1 (Tere!), lesson 2 = chapter 2 (Let's
get acquainted), lesson 3 = chapter 3, lesson 4 = chapter 4 …; Keeleklikk has 16 units for A2, so 16 lessons".
- `lessons/lessonNN.json`, `"format": 8`, `"series": "keeleklikk"`, `"unit": N`, `kk_words` = the WHOLE unit list
  (`keeleklikk/unitNN_words.json`, from 0 to its last index): every word form of the unit in Keeleklikk order, in
  one lesson, however many there are. Never a word of a later unit as a card or extra.
- Videos: dialogue and grammar videos are YouTube embeds with no transcript on the page. Words said only in a
  video must be added too (the learner: months, weekdays). Check the video subtitles when www.youtube.com is
  reachable; otherwise say plainly which videos were not checked.
  2026-12-25: www.youtube.com was allowed, but YouTube answers this cloud server with "Sign in to confirm you're
  not a bot" (yt-dlp); of the first 4 unit-1 videos, 2 have only automatic captions and 2 have none. Not done:
  needs the learner's own computer (Remote Control) or the transcripts. Never ask for YouTube/Google cookies.
  Cross-check that does work: the Keeleklikk dictionary (scratchpad keeleklikk/order.json, refs N.x.y) — all
  102 non-name unit-1 entries (every word of multi-word heads) are in lesson 1.
- No person names (learner): not as cards, not in sentences, even where Keeleklikk says them; list them in
  `names_skipped` (check_lesson removes them from the expected order and rejects names in sentences). Replace a
  Keeleklikk line with a name by another Keeleklikk line without one, or a made sentence.
- No word twice; no sentence twice; extras allowed and wanted (synonyms, opposites, family forms, pizzeria words)
  as long as they are not from a later unit and not already a card of this series.
- Keep the word-by-word notes and the verb tables (ma/sa/ta/me/te/nad, negative, imperative): the learner likes them.
- Quiz: every word once (the deck drops a second item with the same form or the same meaning); full on-screen
  Estonian keyboard (q…ü õ / a…ö ä / z…m š ž, shift, backspace, hyphen, space); a 🎤 button uses the browser's
  speech recognition in Estonian (et-EE) where the browser offers it, otherwise the keyboard is used.
- The pizza series (format 9, 3 lessons) is archived in lessons/archive_v9, deck/archive_v9, review/archive_v9;
  its words count as known.

## Writing a lesson (format 9 — pizzeria and kitchen words, from 2026-12-22)

The learner (2026-12-22): "you do not give the Keeleklikk words correctly and in order, so drop that; I read
Keeleklikk myself. Make slides the same way (examples and all), but teach me the words used in a pizzeria or a
kitchen: food ingredients, taking orders and so on, words and verbs around that theme. Do not keep repeating
words; every word gets a new sentence, never a sentence used before; but review later."
- Series: lessons/lessonNN.json with `"format": 9`, `"series": "pizza"`, `"known_base"` = the archived Keeleklikk
  lessons (lessons/archive_v8/lesson01.json, lesson02.json: unit 1 of Keeleklikk, which the learner knows).
- 100 new words per lesson, none taught before in the base lessons or earlier format-9 lessons (check_lesson
  compares forms and Vabamorf lemmas; deliberate new forms of an old word, e.g. mida ← mis, te ← sina, go in
  `family_ok`). Rows `[emoji, et, fa, s_et, s_fa, en, s_en, ""]`: EVERY row has a sentence, never used before
  anywhere in the course (base lessons included). Same deck as format 8: `groups` with explicit `pages` (≤ 10),
  families and opposites side by side (`opposites`), each row read word ×2 + sentence ×2 at normal speed,
  typing test at the end. Card meanings in Persian and English.
- Sentence words: words on the same or earlier pages, earlier lessons, base lessons; another case form of one
  of those (restorani ← restoran) gets an automatic note (`form_of` in ui.json, found with Vabamorf lemmas);
  verb forms the learner has not seen (tuleb, teeb, tahab, sööb …) and anything else need a `gloss` + `gloss_en`
  entry. check_lesson reports any word that is neither taught nor noted. Prefer known words; few notes.
- Review (from lesson 2): a first group «Kordamine» (fa «مرور») with ~10–20 rows in `review` = words of earlier
  format-9 lessons (wrong quiz answers and words the learner called hard first, then the oldest unreviewed ones),
  each with a NEW sentence. Review rows are not counted in the 100 and appear in the typing test.
- Topic plan (one lesson per line, 100 words each; adjust if a theme runs dry, never pad with off-theme words):
  1 pizzeria basics, pizza, toppings, ordering, paying (done 2026-12-22) · 2 kitchen: utensils, appliances,
  cooking verbs (wash, boil, fry, mix, chop, pour, open, close, clean), quantities · 3 drinks, desserts, breakfast
  and bread, more ingredients (milk, eggs, butter, cream …) · 4 phone and delivery orders: address, street, time,
  "how long", problems (late, cold, wrong order), apologies · 5 work in the kitchen: shift, colleague, boss, tasks,
  hygiene, allergies, vegetarian/vegan, gluten-free · then mix themes the learner asks for.
- Deck links: publishing deck/lessonNN/index.html from this session updates the artifact that path had before
  (lesson 1 reused the old Keeleklikk lesson-1 link; its old content is version 5 in that link's history).
  Always record the URL in deck/links.json and remove the previous version's audio files (null in `files`).
- GEC is not deterministic: a made sentence it flags in the full run must be rewritten until a full run passes.
- Checks: check_lesson, verify_lesson (every GEC flag fixed; MT read against the meaning), Vabamorf spelling,
  deck build, Playwright; then quiz at 20:00 as before (only words of this series + base lessons).

## Writing a lesson (format 8 — archived 2026-12-22; Keeleklikk words in course order, from 2026-12-18)

The learner (2026-12-18): "exactly all the words Keeleklikk says, in the order Keeleklikk says them; 100 words per
lesson; a sentence for each word where possible, on the same slide, read twice; no slow reading, normal speed".
- Source: the Keeleklikk lesson pages themselves (https://www.keeleklikk.ee/en/A/lesson/U/L/S), NOT the dictionary:
  the dictionary's section numbers do not match the pages, and it has no number for words such as the weekdays
  and months that unit 1 teaches. Units 2–16 need a Keeleklikk login (see below).
  `tools/kk_extract.py PAGES STEPS OUT` lists every distinct Estonian word form in order of first appearance
  (dialogues, speaker names, vocabulary and exercise pages; instruction lines are left out; Estonian is told from
  English with Vabamorf). Clean the list by hand: drop English leftovers (it, s, test, ok); where Keeleklikk teaches
  a set in a grammar video and only shows it scrambled in an exercise (months, 1.2.20), use the taught order.
  Save it as `keeleklikk/unitUU_words.json`.
- Lesson N = forms `kk_words.from`…`kk_words.to` of that list (100 per lesson; `from` = previous `to` + 1).
  Rows `[emoji, et, fa, s_et, s_fa, en, s_en, src]`; `et` = the form exactly as listed (names capitalised).
- Sentence: Keeleklikk's own line containing the word (`src` "kk"), the first one not yet used anywhere in the
  course. If none is left, a made sentence (`src` "own") that uses ONLY words taught on earlier cards (or the card
  itself) — never words from later in Keeleklikk. If no natural sentence is possible (weekdays, months, single
  interjections), leave `s_et`, `s_fa`, `s_en`, `src` empty. Words of a Keeleklikk sentence that come later get a
  note (`gloss` + `gloss_en`; card meanings are used automatically).
- No sentence appears twice in the course. Speaker lines («Mees: Tere!») count as Keeleklikk sentences.
- Groups (learner, 2026-12-18): put the lesson's words into topic groups in `groups`
  (`[{"et","en","fa","words":[...]}]`: greetings, people/family, goodbyes, times of day, weekdays, months,
  commands, "I …" verb forms, thanks/sorry, food and drink, small words, exclamations …). Every word in exactly one
  group; inside a group keep Keeleklikk order; groups ordered by their first word in Keeleklikk order. One page per
  group (split into pages of at most 8 words); each row is read word ×2 + sentence ×2 and highlighted while read.
  A made sentence may only use words on this page or earlier pages (check_lesson follows the page order).
- Families and opposites (learner, 2026-12-18): "hommik, then Tere hommikust, then Head hommikut … related words
  and opposites next to each other; extra words beyond the lesson are fine; never drop a lesson word". So:
  - Each group lists explicit `pages` (`[[form, …], …]`, at most 10 per page). Put a word's whole family together
    (base word → greeting form → wish form: päev, päevast, päeva) and each opposite pair side by side.
  - Family members or opposites that Keeleklikk has not reached yet go in `extra` (same 8-field rows; shown with
    the "extra" tag; read like any row; part of the typing test). An extra must not be a card of this or an
    earlier lesson. Later lessons do NOT make a card again for a form already taught as an extra (check_lesson
    drops those forms from the expected Keeleklikk order); `kk_words.to` still counts list positions.
  - `opposites` `{form: opposite}` shows "↔ opposite" on both rows; both forms must be in the lesson.
  - New extras: Vabamorf spelling check + Tartu GEC/MT (verify_lesson includes them).
- No grammar pages and no story in format 8 (the learner wants the word list itself); the deck is title, 100 cards,
  typing test. Checks: check_lesson, verify_lesson (flags on Keeleklikk's own lines are kept and reported; made
  sentences must pass or be rewritten), deck build (misread/long-sound checks), Playwright.
- Lesson 2 (2026-12-21) took the last 40 unit-1 forms (100–142; 3 were extras in lesson 1), so it is shorter than
  100. Lesson 3 starts unit 2: it needs the login below and a `keeleklikk/unit02_words.json` (check_lesson reads
  one source list per lesson; lesson 3 sets `kk_words.source` to the unit-2 list and `from` 0).
- Keeleklikk login: units 2–16 redirect to /en/login. The learner must create the account and put the e-mail and
  password in the environment's settings as variables KEELEKLIKK_EMAIL / KEELEKLIKK_PASSWORD (never in chat).
  Download politely (one page at a time, ≥ 0.3 s apart) and keep the pages out of the repository.

### Unit 2 (lesson 2, built 2026-12-26)
- The learner's Keeleklikk login worked on 2026-12-26 (given in chat by the learner's own choice; not stored
  anywhere; the cookie and the password file were deleted after the download). Units 3–16 need the login again:
  ask the learner (environment variables preferred). Login is a form post that the plain HTTP client gets
  "Access denied" for: log in with Playwright (scratchpad kklogin.js: fill #name/#pass, press Enter), save the
  storage state, fetch the pages with request.newContext({storageState}).
- keeleklikk/unit02_words.json: 113 forms after cleaning; "dropped" lists names (70), English leftovers, letter
  names (alphabet note) and the other letter-with-ga forms (a-ga, õ-ga … taught on the alphabet note; e-ga is
  the card). Surnames that are also nouns (Karu, Rebane, Lind, Põder, Kamm) count as names in this unit.
- 2.2.16 "Click on the correct translation" lists Estonian sentences whose translation is wrong: kk_audit
  rejects them as "kk"; use them only as "own" (with taught words) or take another page's line.
- check_lesson accepts a letter + "-ga" (e-ga) as Keeleklikk's spelling notation.
- Notes (explanation slides) sit at the 9 grammar videos: 2.1.11, 2.1.13, 2.1.17, 2.2.20, 2.2.24, 2.2.28,
  2.3.15, 2.4.7, 2.4.10 (videos not watched: YouTube blocks this server).

## Writing a lesson (format 7 — archived, replaced by format 8 on 2026-12-18)

The learner asked (2026-12-17) for all words of the free Keeleklikk course (A1–A2), then Keeletee (B1), in the
course's own order, 50 per lesson, nothing repeated. Lessons in `lessons/archive_v6/` are the old series.
- Source: `keeleklikk/order.json` (built by `tools/kk_order.py` from https://www.keeleklikk.ee/en/dictionary;
  entries sorted by the course reference chapter.lesson.step). Lesson N covers entries `kk.from`…`kk.to`;
  `kk.from` = previous lesson's `kk.to` + 1. Every non-name entry in that range is either one of the 50 cards
  (card `et` = the entry's head) or, for a long phrase that only repeats card words («Tule siia!»), the card's
  example sentence. Personal names get no card; they may be used in sentences and are explained in `gloss`.
- Rows `[emoji, et, fa, sentence_et, sentence_fa, en, sentence_en]`, no opposites, no work words (the course has
  its own café/restaurant chapters: Keeleklikk 4, Keeletee 3–4).
- No repetition: a sentence appears once in the whole course (cards, grammar examples, text); a card never returns.
- A word that is not taught yet may appear in a sentence only with a meaning in `gloss` (shown as a note on the page).
  Grammar structures are still taught before use on `grammar.pages` (as in format 6).
- `text`: at least 50 new sentences using every card. `tools/check_lesson.py` enforces all of this.
- Checks as before: check_lesson (0 problems), verify_lesson (TartuNLP grammar + translation; flags on
  Keeleklikk's own phrases are kept and reported), pron_check (long sounds), deck build checks; then the slides (deck) and the MP4. No PDF.
- Unreferenced dictionary entries (761, no lesson number) come after the referenced ones; before reaching them,
  regroup them by topic instead of alphabetical order.

## Writing a lesson (format 6 — archived series, teach before use, from A1 up to B1)

The learner starts at A1 (2026-12-15). Nothing may appear in a sentence before it has been taught.
- Words go from easy to hard, slowly: the first lessons use only very frequent, concrete A1 words; each lesson
  has one everyday theme (greetings, numbers, family, food, time, shop, home, body/health, travel, work …) and its
  30 words belong to that theme so they support each other. Harder (A2, then B1) words come only after the
  basic ones of the same theme. Lesson 1 (format 6) is the model.
- Order inside a lesson: grammar rules first, then the words, then the work words, then the text.
- Grammar is taught like a textbook for a true beginner (learner's request, 2026-12-02): `grammar.pages`, one topic
  per page, numbered, each with a short explanation in Persian, a table (`cols`: "L" letter, "et" Estonian with
  generated pronunciation, "fa" Persian, "ex" [et, fa] example) whose Estonian cells are read aloud, and `teaches`
  (the forms the page teaches with their meaning). Every form gets its meaning in a table; never just list forms.
  Then `formula_fa` + `examples`. Lesson 1 is the model.
- Every page shows a small "new word" note for each word in its sentences that has not been taught on an earlier page
  (built automatically from headwords, opposites, page tables and the lesson's `gloss` map; the build stops if a
  word has no meaning). Names are explained once.
- Never guess: verify every form with Vabamorf (`synthesize`), every sentence with the TartuNLP translation, and every
  recording with the build's checks (long vowels; the voice's normalized text must equal the written text — a
  different reading, like «Pizza» → «pitsa», needs a `translit.json` exception so the pronunciation guide matches).
- Every word form in every sentence (word, opposite, work, text, grammar examples) must be a taught form:
  a headword or opposite of this or an earlier format-5/6 lesson, or a form listed in `taught_forms` of this or an
  earlier lesson. `tools/check_lesson.py` enforces this ("untaught form" = error). Names (Anna, Peeter, …) are allowed.
- New grammar comes as a rule before use: e.g. a verb first in its dictionary form, then a table of its forms
  (ma …-n, sa …-d, ta …-b, me …-me, te …-te, nad …-vad) generated with Vabamorf `synthesize`; a case ending
  first as a rule with a few examples (tüdruk → tüdrukule = «به دختر»). Then list those exact forms in
  `taught_forms` and only then use them in sentences. Introduce at most one or two new structures per lesson.
- General words, opposites included: lesson 1 has 30 (26 rows + 4 opposites); from lesson 2 on, 50 per lesson
  (learner's choice, 2026-12-17). Saturdays and Sundays have no new lesson: they are for practice, review,
  questions to the learner and the hard words. Rows
  `[emoji, et, fa, sentence_et, sentence_fa, en, sentence_en]` plus an optional 8th element
  `{"opp","opp_fa","opp_en","sent_et","sent_fa","sent_en"}` for adjectives (and other words) with a clear opposite:
  same sentence with the opposite. Avoid ambiguous opposites (e.g. «must» = black/dirty).
- `work`: exactly 10 words (opposites included) for the learner's job at Peetri Pizza (taking orders in person and by phone, menu, sizes,
  toppings, drinks, waiting time, address/delivery, payment, opening hours …), same 7-field rows, practical sentences.
  Never repeat earlier work words.
- `text`: at least as many sentences as word rows + work rows `[et, fa, en]`, every word used at least once,
  only taught forms; a connected story or dialogue (ideally at the pizzeria or at home).
- Sentences must be natural, everyday Estonian that people really say (work, home, family, shopping, phone),
  not textbook filler like «Kas raamat on halb?». Vary the subjects: do not reuse the same nouns (maja, auto …)
  across many sentences; each opposite pair uses its own subject.
- English for every word and sentence (not in grammar); keep names as names. Avoid homonym ambiguity (e.g. «tee»
  alone can be tea / road / "do!"; give context such as «kohv ja tee»).
- Pronunciation guide lines are generated by `tools/translit.py`. No Persian in code or code comments.
- Audio (format 6, learner's request 2026-12-15; `tools/video.py`): every word and every sentence is read twice,
  first slowly (the voice's own slow mode, `SLOW_SPEED` 0.7), then at normal speed, with 2 s gaps:
  word slow, 2 s, word, 2 s, sentence slow, 2 s, sentence [, 3 s, opposite slow, 2 s, opposite, 2 s, opposite
  sentence slow, 2 s, opposite sentence]. Grammar-table cells: slow, 1 s, normal, 2 s. Words are sent as
  one-word sentences («Jää.»).
- Pizzeria language often: besides the 10 work words, use real Peetri Pizza phrases in general-word sentences and in
  the text wherever the taught grammar allows (greeting on the phone, sizes, ready/order/bill, address, number).
- Grammar order (proposed 2026-12-02, awaiting the learner's approval) is in `syllabus.json` → `grammar_plan`.

## Word-by-word notes under every sentence (from 2026-12-22, user request)
Every lesson sentence gets notes built by tools/breakdown.py from forms.json: each word with its meaning;
a changed form with its base form (taha → tahtma) and what changed (person, negative, imperative, case and
WHY that case: number/amount word, negative clause, object of a partitive verb, Head + partitiiv, Palun
request). Verbs get the full table (both infinitives, ma/sa/ta/me/te/nad present, ei-negative, imperative and
ära/ärge), pronouns the same case for every person; a table is open the first time, folded later.
- A new verb in a sentence must be added to forms.json "verbs" (Persian meaning and stems) — the build does
  not know it otherwise. Check Vabamorf's generated forms when adding one.
- An ambiguous case (same spelling, e.g. sg g / sg p / short illative) that the rules cannot settle stops
  the build: decide it and add forms.json "case_overrides" ("sentence||word": "sg p").
- Read the generated notes (dump the deck's rows) before delivery; Vabamorf's context guess can be wrong.
- The archived Keeleklikk lesson 1 is rebuilt with:
  python3 tools/deck.py 1 /tmp/estonian_build lessons/archive_v8/lesson01.json deck/archive_v8/lesson01 "Keeleklikk 1" "<title_fa from git>"
  and lives at deck/links.json archive_v8."1".
- Sentences marked as Keeleklikk's own ("kk") must pass tools/kk_audit.py against the saved Keeleklikk
  pages. On 2026-12-22 five were found to be WRONG options of Keeleklikk exercises (data-vastus="false"):
  "Ei joo rohkem kohvi!" (also not proper Estonian) was replaced by "Ma ei joo kohvi." (1.3.17); the four
  correct ones are marked "kk_opt" and say so on the slide. Never take a sentence from an exercise option list.
- Persian meanings of Keeleklikk words are checked against the Keeleklikk dictionary's English
  (scratchpad keeleklikk/order.json); reisisaatja was corrected to Keeleklikk's "conductor".
- forms.json "lemma_fix" lists Vabamorf lemma errors found by reading the notes (tomatikaste, taignas).
- Learner (2026-12-26): the offline slides sent with display "render" did not start (the app's preview does not run
  the page's script). Send tundNN.html with display "attach" (open it in a browser) and ALWAYS the MP4 too (plays
  inside the app): python3 tools/deck_video.py N /tmp/estonian_build.
- Learner (2026-12-26, again): even the attached tundNN.html did not start: the Claude app and phone file viewers
  open HTML with scripts off, and the scripted deck builds every page in JavaScript. ALWAYS also build the
  script-free copy (pages pre-rendered, CSS radio navigation, an audio player per page, quiz as a tap-to-reveal
  list): python3 tools/static_deck.py N /tmp/estonian_build -> deck/offline/tundNN_slides.html (run after
  deck_video.py). Check it with JavaScript disabled in Playwright (next/prev through every page, one audio plays).
  Deliver tundNN_slides.html FIRST (the one that opens everywhere), then tundNN.html (full player + typing quiz,
  Chrome only) and the MP4, all with display "attach".
- Learner (2026-12-27): lesson 2's tund02_slides.html (9.0 MB) showed only source code in the app, while
  lesson 1's (8.85 MB) rendered; the preview apparently has a size limit near 9 MB. static_deck.py now cuts the
  deck into parts of at most 4 MB (tundNN_slides_1.html, _2, ...; one file if it fits). Each part says which
  part comes next. Deliver every part, in order, with display "render".
- Learner (2026-12-27, again): the split HTML parts ALSO showed only source code. On the learner's device the app
  never renders HTML files. Deliver instead, in this order: (1) the artifact link (real slides, voice reads each
  word twice and the sentences, next/previous); (2) tundNN.mp4 (voice; the picture now follows the word being read,
  one frame per word row, deck_shots.js + deck_video.py); (3) tundNN_slides.pdf for reading (python3
  tools/deck_pdf.py N /tmp/estonian_build after static_deck.py; one word per page, each verb table once).
  The HTML files are only for Chrome on the MacBook.
- Learner (2026-12-27, final word): NO PDF. The lesson format is FIXED and must not change between lessons: the
  slide deck of lesson 1 (tundNN.html from deck_template.html): each word with a sentence, word read twice, sentence
  read twice, play and stop buttons, next/previous, then the quiz. Every lesson = that deck with the unit's words.
  Deliver tundNN.html (display "attach", the same way as lesson 1) and the artifact link; the MP4 only as an extra.
  Do not send tundNN_slides*.html or tundNN_slides.pdf unless the learner asks for them.
- Learner (2026-12-27, standing rule): every lesson is delivered as the ARTIFACT LINK of its deck (create one per
  lesson, record it in deck/links.json) — that is the form that works for the learner: next/previous, play, stop.
  New in the deck (deck.py tap_clips + deck_template.html): tap any Estonian word, sentence, word-by-word chip,
  verb-table form or explanation-table example to hear just that text once (normal speed, inline clip; the page's
  playback pauses, ▶ resumes it). New tap texts are fetched from Tartu TTS and get the same spelling check.
- Check every meaning against the Keeleklikk dictionary (sõnastik page, saved as kkdl/dict.html, ~2900 entries
  with English and step) and every kk sentence translation against the page's own English line.
- Learner (2026-12-23): "always give the finished file after your explanations". Every message that delivers a
  file: write the explanation first, then call SendUserFile as the LAST step of the turn (no text after it).

- Lesson 2 (2026-12-24, built at 07:45 because the 02:00 run did not happen): TartuNLP GEC rewrites every
  "praen" to "prae" (imperative); Vabamorf synthesize('praadima','n') = 'praen', so "Ma praen sibulat." is kept
  (recorded in the lesson's gec_note). "pitsalabidas" was dropped: no use of the word could be found; replaced by
  "pajakindad" (a shop category name on an Estonian kitchenware site). breakdown.py: a forced non-partitive case
  in case_overrides no longer carries the partitive "why" text.

## Lesson 3 notes (2026-12-27)
- Before `deck.py`, run `python3 tools/tts_prefetch.py N /tmp/estonian_build` (4 parallel requests to the same Tartu voice; deck.py then only checks and assembles). Run it twice: the second run fetches the tap-to-hear texts.
- Names of several words (Sõpruse puiestee, Kalda tee, Vaikse ookeani ääres) are one card; check_lesson counts each word of such a card as taught.
- Numbers Keeleklikk teaches only as audio + digits (3.3.11-3.3.17) are cards too (number words).
- TartuNLP GEC is not reliable on house numbers (asks for digits or ordinals); check number words with Vabamorf spellcheck instead. Its other disagreements are recorded in the lesson's gec_note.

## Word list pages and the work section (2026-12-27, user request, applies to every lesson)

- Every deck starts with the title, then one or two "list" pages: every word of the lesson
  with its Persian meaning, each tappable (data-say). Keeleklikk words first (extras marked +),
  then the 20 work words as their own section. Built by `word_list` in tools/video.py.
- Every lesson has 20 work words (restaurant, ordering, ingredients, pizzeria), in the lesson
  keys `work` (8-field rows, src "own"), `work_forms` and a final group with chapter "work".
  Source: SP/work.tsv + SP/add_work.py (Vabamorf synthesize for plural / partitive;
  check irregular stems by hand: pearoog -> pearoad, tööpind -> tööpinnad).
  Count nouns show singular, plural and "kaks + partitive"; mass nouns show "palju + partitive".
- Pick work words that are NOT in the Keeleklikk dictionary (SP/kkdict.json, strip the "/"
  compound marker before matching) and not in any earlier lesson, so a later Keeleklikk
  chapter never repeats them. pitsa, juust, restoran, kokk, leib ... are in Keeleklikk and
  therefore come with their chapter.
- Work sentences use only words already taught (check_lesson enforces it).
- TartuNLP GEC is unreliable on rare words (pune -> punane, pearoog -> Pärn, salaami -> salaam);
  TartuNLP MT also mistranslates them (kandik, põll, kulp, kaas). Check meanings against a
  dictionary, not MT alone, and record every rejected GEC rewrite in gec_note.
- The quiz contains every card including work words: answer button, skip, no repeats.
- (2026-12-27, user request) The word list is grouped by topic: lesson key `list_cats`
  = {"kk": [[Persian heading, [words]], ...], "work": [...]}. Every word of the lesson must be in
  exactly one group, or tools/video.py stops the build. Groups used in lesson 1: greetings,
  times of day, "... bekhair" wishes, farewells, please/thanks, apologies, yes/no, family,
  people, jobs, weekdays, months, when-words, numbers, clock, verbs, adjectives with opposites,
  quantity, food and drink, question words, pronouns, small words, interjections.
  Write list_cats for every new lesson.
- (2026-12-27, user request, every lesson) Every entry of the word list has an everyday example
  sentence under it (tap to hear) with its Persian translation; the list shows the card's sentence,
  so every card needs one, and never just the word itself or "Speaker: line". check_lesson enforces it
  for lessons with list_cats.
- No half words: a form that is only used inside a fixed phrase is shown, read and quizzed as the
  phrase (lesson key "phrases": form -> [phrase, fa, en], e.g. hommikust -> "Tere hommikust!").
  Two forms of one phrase are one entry: "merged": {"ööd": "head"} hides the ööd card and shows
  head as "Head ööd!". The cards stay the Keeleklikk forms in order (check_lesson format 8).
- With the word list up front, a sentence may use any word of its own lesson (not only words on
  earlier pages); a form of a listed word that is not itself a card (jaanuaris, tuleb) needs a
  gloss entry. Never a word of a later lesson (check_lesson caught "ja" in lesson 1).
- Before adding a sentence: Vabamorf spellcheck, Tartu GEC and MT. GEC wrongly rewrites
  "Augustis joon ma ..." to "jood ma" and "Reisisaatja" to "Reisijuhile"; GEC is right that
  "palju" takes the plural partitive with countable nouns (palju banaane, not banaani).
- (2026-12-27, learner) Quiz: "👁 جواب" and "بعدی ⏭" sit right under the typing box (on a phone they
  were below the keyboard, behind the bottom bar). "👁 جواب" writes the answer into the box. Top bar and
  start screen have "📝 آزمون" (jump to the quiz) and "📋 لغت‌ها" (jump to the word list); labels in
  ui.json jump_*.
- (2026-12-27, learner) Lessons 2 and 3 rebuilt on the lesson 1 rules: list_cats (16 + 4 and 24 + 5
  topics), a sentence under every list entry, phrases for half words (L2: Saage/Saame tuttavaks!, Samad
  sõnad!, ei ole / ei oska / ei räägi / ei saa aru, with tuttavaks and aru merged; L3: Tänan küsimast!,
  Paha lugu!, Pagan küll!, Kirjuta üles!, Miks ka mitte?, Palju õnne!). L3 colour cards had bare noun
  phrases ("roosa roos") as sentences; replaced by full sentences. Word list pages: about 80 words a page
  (video.word_list), so L3 has 3 KK pages + 1 work page.
