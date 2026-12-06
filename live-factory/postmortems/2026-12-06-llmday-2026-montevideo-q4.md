# Postmortem: LLMday Montevideo 2026 Q4 (llmday-2026-montevideo-q4), 2026-12-06

Blameless. Facts from state.json, the ship logs and the session. Machine: the Mac. Autopilot ("ship llmday montevideo").
Mostly English with some Spanish (Uruguay); poor camera sound with separate sound tracks; track 2 had 3 talks.
First event with zoom sections (Marek 2026-12-05: slides inside window furniture or black bars fill the frame).

## Result

- **All 16 talks on YouTube** (private, public 2027-01-09 12:00 UTC), in the public playlist in the event page's order,
  with thumbnails and captions. The site has the links and the playlist card.
- 208.7 Descript AI credits. The plan ran out after 162.3 overnight; Lucia Hernandez, Josefina R. Casanova and Martin
  Rojas went up after Marek's "finish montevideo" once credits were back.
- Not cut: Alexandra's organizer slides (track 1 2:14-2:19).

## What went wrong, and the fix

- **Camera sound only for 7 talks.** The separate sound has nothing for Lucia Hernandez and for track 1 4:37-8:11
  (Martin Rojas, Ben Sterne, Joaquin Bonifacino, Thalita, Fede Rodrigo, the start of Gorka Ludlow). The factory kept the
  camera sound on its own and said so per talk. Asked Marek whether another desk recording exists.
- **Spanish was missing.** Added to language.py (phrases for greetings, MC, Q&A, thanks, filler) and
  `event_languages: Montevideo: [en, es]`.
- **Zoom sections, new cut field `zoom`.** Ben (PowerPoint editor), Gorka (Safari window), Roger (Google Slides editor,
  two stretches around a demo), the workshop (one editor stretch, a 10 s terminal flash left out), Axel & Maika (black
  bars). Stretches found by comparing the top band of the frame to a reference still every 10 s, then every 1-3 s at
  the edges.
- **The black-bar auto zoom missed Axel & Maika** ("no black bars worth a zoom") though about 5% bars stood on every
  side. Measured by hand. Axel's upload was already running, and a running `ship` only reads cuts.json when a run starts:
  the ship was stopped and started again (state backed up, the stale job.lock moved aside). The changed cut was redone
  and its half-done upload cancelled.
- **5 talks held by the precheck** because Claude's "first"/"last" words were off: an edge a second early (Lucia,
  Josefina, Federico Novelli), a 24 s walk-on song before the greeting (Martin Rojas), words that were never said (Gorka).
  All five found by listening to the source around each edge and fixed. Lesson: write "first"/"last" only from a close
  listen at the exact edge time, never from the brief.
- **The precheck's transcript dropped a short closing "thank you"** at Lucia's end, run together with the sentence
  before. Heard by ear, `"precheck": "off"` for that talk.
- **Private details on screen.** Emails on Gorka's 12/13 slide and Leon Achata's thank-you slide, covered with `hide`.

- **A failed Descript edit was waited on forever.** The ledger kept Josefina's "Insufficient AI credits" job as
  unfinished, so every run re-read the dead job, even with credits back. A job that ends in an error is now marked
  failed and the next run starts a fresh edit (7869e7409).

## Left

- Descript: 2 leftovers to delete by hand (the empty 0:00:06 ones of Axel Labruna & Maika de Jesus Esteves and
  Lucia Hernandez (redo 2)).
- Camera sound only for 7 talks; redo them if a desk recording of track 1 4:37-8:11 (or Lucia's slot) turns up.
- Loudness flags (-15 to -17 LUFS) on 5 finished talks: shipped as is.
