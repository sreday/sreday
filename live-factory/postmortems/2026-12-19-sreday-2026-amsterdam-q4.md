# Postmortem: SREday Amsterdam 2026 Q4 (sreday-2026-amsterdam-q4), 2026-12-19, track 4

Blameless. Facts from state.json, the ship log and the session. Machine: the Mac. Autopilot. One recording,
`ams track 4.mp4` (one capture-card screen feed, about 5 h 45 min); tracks 1-3 are still to come.

## Result

- **8 talks on YouTube, public at once** (the event was 2026-11-02, so its five weeks were long past): Gergely Daroczi,
  Ozlem Tanrikulu, Miko Pawlikowski (the Reliaburger workshop), Rob Akershoek, Vanshika Gupta, Ralph Meijer, Renato
  Losio and Mladen Maric. Thumbnails, captions, a new public playlist (PLDFWDhImfPPg) in page order. Links in the WWW
  sheet; the workshop's link is in both of its rows. 98.5 Descript AI credits. No leftovers in Descript.
- **One old public video to delete**: Ozlem's first upload, h6OYYOF9oD0 (golden bin thumbnail); tVbrDzXasko replaces it.
- **Not on the website**: no GitHub sign-in on this Mac, so the site pushes, the status page and the playlist hook
  (`youtube_playlist` in home/metadata.yml) all wait.

## What went wrong, and the fix

- **doctor crashed when `gh` was missing** (FileNotFoundError in cloud._run). Fixed: a missing tool is a failed call,
  and the run keeps the upload on the laptop (commit 55217cc73, not pushed).
- **The draft refused the lineup**: Ralph and Renato overlapped at 4:47:23. The cuts were written by hand from the
  transcript.
- **The ends ran into the room**:
  - Ozlem's final opened on "I can switch like this" (the MC handover).
  - Vanshika's precheck stopped twice. Her "Hello" is off-mic at 3:21:48.7, after the host's "you can spare more
    time"; the start was moved by listening to the right channel.
  - The workshop's end sat on a word tail: word timings were about 0.3 s early, so it moved into the quiet at
    2:44:11.05.
- **A cut changed after its talk finished waits for the next run.** `sync_talks` runs only when a run starts. Ozlem's
  corrected start, made mid-run, was not picked up, and her first version went public. The rule: an edit to a talk
  that is already finished, while a ship runs, means the ship is started again before its YouTube pass, or the talk
  is held. Worth a guard in the code: before uploading, compare the cut's signature with the cut it was made from.
- **Pre-existing smoke-test failures upstream** (5 FAILs, not from this run's change).

## Please check

- **Mladen, Rob, Vanshika, Ozlem**: the edge sound is over the room's quiet, but the words are intact.
- **Workshop**: the zooms, 1:55:00-2:00:42 and 2:02:00-2:11:16, on the Google Slides editor window.
- **Renato**: listed as track 1 in the sheet but recorded in track 4.

## Left

- A GitHub sign-in, then the site push and the playlist hook.
- Delete h6OYYOF9oD0 in YouTube Studio.
- Tracks 1-3, when their recordings arrive.
