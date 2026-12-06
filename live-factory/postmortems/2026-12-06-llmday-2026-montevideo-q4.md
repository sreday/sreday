# Postmortem: LLMday Montevideo 2026 Q4 (llmday-2026-montevideo-q4), 2026-12-06

Blameless. Facts from state.json, the ship logs and the session. Machine: the Mac. Autopilot ("ship llmday montevideo").
Mostly English with some Spanish (Uruguay); poor camera sound with separate sound tracks; track 2 had 3 talks.
First event with zoom sections (Marek 2026-12-05: slides inside window furniture or black bars fill the frame).

## Result

- 16 talks cut: **13 on YouTube** (private, public 2027-01-09 12:00 UTC), in the new public playlist, with thumbnails
  and captions. The site has the links and the playlist card.
- **3 waiting for Descript AI credits**: Josefina R. Casanova and Martin Rojas stopped at the Descript edit
  ("Insufficient AI credits", 402); Lucia Hernandez is cut and checked but not uploaded yet. All three go on with the
  next `ship` once the plan has credits again; nothing else is needed from them.
- 162.3 Descript AI credits used, then the plan ran out.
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

## Left

- Descript AI credits: Marek's call; then `ship llmday-2026-montevideo-q4` finishes Lucia, Josefina and Martin Rojas.
- Descript: 1 leftover to delete by hand (Axel Labruna & Maika de Jesus Esteves, the empty one, 0:00:06).
- Loudness flags (-15 to -17 LUFS) on 5 finished talks: shipped as is.
