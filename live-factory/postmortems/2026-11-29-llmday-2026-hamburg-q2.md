# Postmortem: LLMday Hamburg 2026 Q2 (llmday-2026-hamburg-q2), 2026-11-28/29

One 7.5 h recording ("LLMday Hamburg Nagrania.mp4", 1080p, stereo) of the whole day. The recording is the **Google
Meet presentation window**: the screen share, so the slides are already sharp and full screen. Autopilot, run by
Claude on Elephant (RTX 5090), Marek around for part of it.

## Summary

12 talks in the lineup, 11 cut, 1 not cut (Sameer Aman: the recording starts mid-talk). Three talks with decks in the
deck dump (Serhat Kayikci, Martin Danner, Mohamed Badawi) are public on YouTube since 2026-11-29 ~10:30. The other 8
were **held back from YouTube for about 10 hours by mistake**. Claude took "no deck in the deck dump" to mean "the
video has bad slides" and never looked at the picture. It drafted 8 emails asking the speakers for their slides. None
was sent, and all 8 were deleted. The holds were released at ~10:40 and those 8 are shipping now.

Also found and fixed on the way:
- the slide overlay ran out of memory: ffmpeg reached 38 GB, then failed with no message;
- the catch-up task was never installed on this computer;
- SETUP.md had a command that stops Python from starting.

## Timeline (London time)

2026-11-28
- ~20:57 Factory pulled. Marek: "pull the live talk factory, and process it for LLMday Hamburg 2026 Q2".
- 21:13 Recording added, analysed in ~5 min on the GPU.
- ~21:15 `draft` found 11/12. Claude checked every edge in the transcript and rewrote cuts.json. Fixes:
  - Virendra's start: the draft had John's Q&A (0:52:59); the real start is 0:59:37, after a screen-share set-up pause;
  - Daniel's start: 4 min earlier;
  - most ends: the draft ended after the Q&A.
- 21:19 `ends`: the rules' edges were off on most talks. They started on MC lines, mic counts ("two three") and
  "hello, test, test", and ended on a questioner's thanks. Claude set all 11 edges by hand.
- 21:39 `look`: three before/after sheets read and all pages matched. The left side of each sheet showed the Meet
  "Presentation window". The other 8 talks: "no deck for this talk".
- ~21:40 `ship` started.
- 22:15 Martin's slide overlay: ffmpeg at 38 GB of 63, 0.3 GB free. Claude stopped that ffmpeg and started a 16 GB guard.
- John Robert and Eduardo Pertierra Puche were stopped by the check before Descript: their edges cut into words.
  Claude measured 100 ms sound levels, moved the edges to real pauses and queued redos.
- YouTube's daily quota ran out, so nothing was uploaded.
- ~22:35 Marek: "look for slides to fill in the remaining talks", then "deck dump". The deck dump, Gmail, Drive, the
  other brand repos and the web had nothing new.
- ~22:45 Claude proposed holding the 8 no-deck talks and nudging the speakers. Its wording: "their slides full screen
  ... sharp, not filmed off the screen". Marek: "This is a very good flow - nudge speakers whose talks are unshippable
  to deliver slides. But then, we have to keep track somewhere".
- ~22:55 8 talks held (`"approved": false` + `"held"`), 8 Gmail drafts written.

2026-11-29
- ~01:00-01:20 Overlay memory bug found and fixed, and the "Waiting on" list built (59ab94c036). The list put the
  hold into code and the skill.
- 02:25 Martin, Mohamed and Serhat finished with their decks. Serhat first needed his start moved 0.4 s.
- ~10:20 The catch-up task turned out not to be installed. The classifier refused to let Claude create it; Marek ran
  the script. The 3-hourly task was created; the at-logon one was refused (admin).
- 10:25 First catch-up run: Serhat, Martin and Mohamed uploaded and public; playlist made; WWW sheet links written.
- ~10:35 Marek: "no but wtf are you talking about, I can eyeball that the video has their decks recorded".
- ~10:40 Holds released, drafts deleted, ship restarted for the 8 talks (John and Eduardo with their redos).
- Marek: "so you just assumed that hamburg always has bad recordings??"

## What went well

- The matching was checked against the transcript, not trusted from `draft`. That caught Virendra's wrong start, and
  a wrong talk would have been worse than a late one.
- The check before Descript stopped three cuts that started or ended inside a word. Measuring 100 ms sound levels
  found real pauses each time.
- The overlay bug was reproduced in 30 s (11 GB) and fixed (0.72 GB). Each slide was checked frame by frame, and
  three decks shipped with it.
- No speaker got a wrong email: the drafts stayed drafts.

## What went wrong, and why

1. **8 talks held for slides they already had (~10 h late).**
   - Why? Claude treated "no deck" as "unshippable".
   - Why? The factory's picture pass, and Claude's picture of it, come from rooms filmed by a camera (Dallas: a
     camera on the projector). There, a deck makes the video better.
   - Why wasn't that checked? Claude never looked at a frame of the 8 talks. The evidence was already there: the
     three sheets it had read showed the Meet presentation window, the same source as the other 8.
   - Why did Marek's "look for slides to fill in the remaining talks" not prompt a check? Claude read it as
     "the videos need slides" and didn't ask what the slides were for. They may have been for the talk pages'
     Download button, which the deck dump fills.
   - Why did it get bigger? The wrong premise went into the emails ("sharp, not filmed off the screen"), into code
     (the "held for the deck" path) and into the skill as a rule, all before anyone looked at the picture.
   - **Not the cause:** a belief about Hamburg. Claude had no note of the other Hamburg event's recordings. The
     mistake was the general "no deck means bad slides" link, plus not looking.
2. **The slide overlay ran out of memory.** The `fps` filter on the deck input can't hand on a page until it has
   read the next one, so the overlay kept every video frame of a long slide (one minute of 1080p is ~10 GB).
   Fixed: the overlay repeats the last page by itself (59ab94c036, `tests/waiting_smoke.py`).
3. **Rule-based edges wrong on most talks.**
   - `ends` started on mic counts, "hello, test, test" and MC lines, and ended on a questioner's thanks.
   - Whisper's sentence times were ~1 s early, so hand-set edges still cut into words three times.
   - Measured pauses fixed each one.
4. **The catch-up task wasn't installed** on this computer, so nothing would have uploaded by itself. SETUP.md's
   Windows line had `set PYTHONUTF8=1 &&`, whose trailing space stops Python starting. Fixed in c3621bef44.
5. **`draft` matched Virendra to John's Q&A.** It took the sound drop-outs during the screen-share set-up as part
   of the talk. Caught by hand.

## Numbers

- Recording 7.5 h. Analysis ~5 min, edges ~10 min, picture pass ~20 min.
- Lineup 12: 11 cut, 1 not cut (Sameer Aman, start lost).
- Public: 3 (2026-11-29 ~10:30). 8 delayed ~10 h by the wrong hold, now shipping.
- Thumbnails: YouTube refused Martin's and Mohamed's (daily limit). The catch-up retries.
- Descript credits: not measured yet (the ship report will have them).

## Actions

Done now:
- Holds released, the 8 drafts deleted, ship restarted.
- Memory and the live-factory skill: hold for a deck only when the slides are filmed off a projector or TV. Look at a
  frame first; a screen share never needs a deck.
- Overlay memory fix, `waiting` list, SETUP.md fix (59ab94c036, c3621bef44).

Open:

| Action | Owner | Finding |
|---|---|---|
| `look` says per talk whether the recording is a screen share ("slides already full screen - no deck needed") or a filmed room, so the factory states it and nobody has to guess. Proposal only. | Claude, after Marek's OK | 1 |
| Before holding or emailing about a talk, put one frame of it in front of Marek or in the report. | Claude | 1 |
| When Marek asks for slides, ask once what they are for: the video or the talk page (Download button). | Claude | 1 |
| Sameer Aman: a recording with his opening, if one exists. | Marek | lineup |
| `ends`: count "one two three" / "test test" as set-up, and a questioner's "thanks for the presentation" as the room. | Claude | 3 |
| Allow the at-logon catch-up task (admin), if wanted. | Marek | 4 |
