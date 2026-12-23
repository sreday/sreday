# Postmortem: SREday Amsterdam 2026 Q4 (sreday-2026-amsterdam-q4), 2026-12-23, track 2

Blameless. Facts from state.json, the ship logs and the session. Machine: the 5090 PC. Autopilot. Four Teams meeting
recordings of event hall 2 (14:02-16:04, about 27 min each, 1080p, 16 kHz mono sound). Track 4 was done on the Mac on
2026-12-19; tracks 1 and 3 and the rest of track 2 are still to come.

## Result

- **3 talks on YouTube, public at once** (the five weeks were over): Thijs Feryn, Piotr Zaniewski, Ankit Asthana &
  Dastan Oryngali. Thumbnails, captions, the event's existing playlist, links on the site. 43.5 Descript AI credits,
  no leftovers in Descript.
- **Niek van Raaij: not shipped.** His slides are recorded, the room's microphone sent nothing (-94 dB average, -75 dB
  peak; the boost found no speech). Needs another source of sound.
- **Not in the four files**: Nati Cohen, Albert Tanure, Costa Tsaousis, Maxim Schepelin, Iulian Meghea.

## What went wrong, and the fix

- **A dark slide was taken for a black screen.** Thijs has black slides with one line of text; under 2% of the pixels
  are bright, so `fill_black` laid the slide before over 80 s of them. The check before Descript stopped the talk (no
  credits spent), because his deck pages were known. A talk with no deck would have gone through: Piotr's all-black
  terminal deck lost only 2 s, at a window switch. Fixed: `black_stretches` now looks for anything readable at three moments
  before it calls a stretch black (`_has_text`, test in tests/hide_smoke.py). Thijs was redone with
  `"fill_black": false`.
- **The draft was wrong for Piotr** (it said Nati Cohen). The title slides settled all four recordings in one look.

## What worked, to repeat

- **Teams recordings**: the shared screen sits in one fixed box (0, 0.063, 0.872, 0.874 of the frame), with avatars and
  names beside it. One `zoom` section over the whole talk removes the Teams window, demos included. Check that the box
  holds: here it only changed after the talks, when sharing stopped.
- **Private details**: an account menu in a browser demo (Piotr) and the closing contact slide (SQUER) showed email
  addresses. Both covered with `hide`; short test cuts around each switch showed it before the run.

## Left

- `tests/smoke.py --no-whisper` fails on this PC on untouched main too: the same 5 FAILs, then "cutting failed: missing
  or empty", which ends the suite early. Not from this change; owner: the next factory session.
- The old copy of Ozlem's talk (h6OYYOF9oD0) is still in the public playlist until it is deleted in YouTube Studio.
- Tracks 1 and 3, the rest of track 2, and sound for Niek.
