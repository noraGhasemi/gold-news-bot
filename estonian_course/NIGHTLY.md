# Nightly lesson run (00:00 Europe/Tallinn, Monday–Friday)

Goal: when the learner wakes up, today's lesson video is in the chat.
Repository branch: `claude/estonian-vocab-video-lesson1-5tx3k3`.

## Steps

1. `cd` to the repo, `git fetch origin claude/estonian-vocab-video-lesson1-5tx3k3` and fast-forward to it.
2. Read `estonian_course/progress.json` → `next_lesson` = N.
   Compute today's date in Europe/Tallinn and the date of lesson N
   (`tools/build_book.py` → `lesson_dates`). If lesson N's date is later than today, stop: nothing is due.
3. If `estonian_course/lessons/lessonNN.json` does not exist, write it (see "Writing a lesson" below).
4. Run `estonian_course/make_lesson.sh N` (needs api.tartunlp.ai; ~5–10 min).
   It must exit 0: the lesson spell check and the silence check must both report 0 problems.
   If the TTS API is unreachable: do NOT use any other voice. Report the failure (step 9).
5. Look at 2 frames of `estonian_course/videos/lessonNN.mp4` (one early, one late): Estonian spelling, Persian RTL and joined letters, nothing cut off.
6. Rebuild the book: `python3 tools/build_book.py /tmp/book.html && node tools/print_pdf.js /tmp/book.html estonian_course/Eesti_keel_kursus.pdf`.
7. Set `next_lesson` to N+1. Commit the video, timeline, lesson JSON, PDF and progress file; push to the branch.
8. Send the video to the user with SendUserFile (status: proactive), caption in Persian: lesson number and title.
   Do not send a push notification at night; the 07:45 morning task does that.
9. On any failure: do not send a broken video. Send a short Persian message saying what failed and that the lesson will be retried; leave `next_lesson` unchanged.
10. Keep a buffer: lessons N+1 … N+5 should exist as JSON. Write any missing ones (rules below), check them, rebuild the PDF, commit and push.

## Writing a lesson

- Follow `syllabus.json` for title and grammar topic; keep the lesson self-contained for a beginner.
- 20–25 words. Columns: emoji, Estonian, Persian, example sentence (Estonian), its Persian translation.
- Example sentences: short, using words from this or earlier lessons where possible; natural Estonian.
- Every emoji should be a recognisable picture of the word; avoid repeating an emoji inside a lesson.
- Persian explanation sections (`explain`), a short dialogue, 2–3 exercises with answers.
- Estonian inside Persian text goes in `[[...]]`. No Persian in code or code comments.
- Run `python3 tools/check_lesson.py lessons/lessonNN.json`; it must report 0 problems.
  Generated case/verb forms can be checked with Vabamorf `synthesize` (estnltk).

# Morning delivery (07:45 Europe/Tallinn, Monday–Friday)

1. Fetch and fast-forward the branch.
2. Find today's lesson number from the lesson dates (`tools/build_book.py` → `lesson_dates`).
3. If `estonian_course/videos/lessonNN.mp4` exists: send it with SendUserFile (status: proactive),
   caption in Persian with the lesson number and title, then PushNotification
   (one line: lesson NN video is ready).
4. If it does not exist: run the nightly steps now for that lesson, then deliver; if that fails,
   send a short Persian message explaining the failure and a PushNotification.
