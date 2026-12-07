# Postmortem: LLMday Montevideo 2026 Q4 (llmday-2026-montevideo-q4), 2026-12-06

Blameless. Facts from state.json, the ship logs and the session. Machine: the Mac. Autopilot ("ship llmday montevideo").
Mostly English with some Spanish (Uruguay); poor camera sound with separate sound tracks; track 2 had 3 talks.
First event with zoom sections (Marek 2026-12-05: slides inside window furniture or black bars fill the frame).

## Result

- **All 16 talks on YouTube** (private, public 2027-01-09 12:00 UTC), in the public playlist in the event page's order,
  with thumbnails and captions. The site has the links and the playlist card.
- 208.7 Descript AI credits for the first ship, 90.8 more for the track 1 redo with desk sound. The plan ran out after 162.3 overnight; Lucia Hernandez, Josefina R. Casanova and Martin
  Rojas went up after Marek's "finish montevideo" once credits were back.
- Not cut: Alexandra's organizer slides (track 1 2:14-2:19).

## What went wrong, and the fix

- **The track 1 desk sound was thrown out as silent.** All four desk wavs (Primera parte, Segunda parte, the two
  uirec files) sit at about -57 dB mean, peaks -26 to -32: quiet, but clean. The old -55 dB "silent" threshold rejected
  them, so 8 talks first went out with camera sound. Marek: quiet is not unusable; drop a recording only when it has no
  sound at all, boost it otherwise. Fix: every recording quieter than -12 dB peak gets a boosted copy before anything
  else (+24.8 to +31.3 dB here, raw untouched), and the separate sound is dropped only below -85 dB. The 8 track 1
  talks with desk sound were redone (Marcos Martinez, Lucia, the workshop, Axel & Maika, Josefina, Roger, Gorka, Martin
  Brian): 90.8 credits, the old never-public videos deleted by the factory. Camera sound stays only where no desk
  recording exists: track 1 4:37-8:11 (Martin Rojas, Ben Sterne, Joaquin Bonifacino, Thalita, Fede Rodrigo) and Gorka
  before 10:30.
- **Black screen with only sound.** Axel & Maika (24:59-25:45), Gorka (6 s), Marcos Martinez (1 s), the workshop's first
  3 s. Now filled with the closest picture (the still before the gap, or after it when the clip starts black).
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

- Descript: 3 leftovers to delete by hand: the empty 0:00:06 ones of Axel Labruna & Maika de Jesus Esteves and
  Lucia Hernandez (redo 2), and Roger Abelenda (redo 2), the unedited 0:23:11 duplicate.
- Camera sound only for 5 talks and the start of Gorka; redo them if a desk recording of track 1 4:37-8:11 turns up.
- Old videos that cannot be deleted (ever public) now get a plain video still instead of the custom thumbnail, so they
  are easy to spot; done by hand on 3 old Conf42 chaos2026 videos (Daniel Moya, Govardhan, Mostafa).
- Loudness flags (-15 to -17 LUFS) on 5 finished talks: shipped as is.
