# Postmortem: SREday Amsterdam 2026 Q4 (sreday-2026-amsterdam-q4), 2026-12-23, track 1

Blameless. Facts from state.json, youtube.json, the ship logs in `local/` (ams1-*.log, catchup.log), the public pages
and the session. Machine: the 5090 PC. Autopilot. Two zips from the venue (Morning, Afternoon): the recordings of event
hall 1, the main stage. Marek's brief: "ship amsterdam track 1 (double check)". Track 2 went earlier the same day (its
own postmortem), track 4 on the Mac on 2026-12-19; track 3 has not come.

## Result

- **14 of 14 track-1 talks on YouTube, public at once** (the five weeks were over), each with its link on the site,
  its thumbnail and its transcript under the video. 12 went up at 19:06-19:08, the last two (Miko Pawlikowski, Ario
  Afrashteh) at about 19:33, after a second pass.
- **Left for the reset of 2026-12-24, 08:00 UTC** (the day's YouTube allowance ended at 19:33): the captions of Miko's
  and Ario's videos, and three videos back in the event's playlist (Miko, Evgeni Wachnowezki, Ario). The scheduled
  catch-up does it by itself; it is in `waiting`.
- The count per track in the report: track 1: 14 of 14, track 2: 3 of 9, track 3: 0 videos so far, track 4: 8 of 8.
- The 14 links are in the WWW sheet (one job on the SREday seat, a dated copy made first).
- 164.2 Descript AI credits for track 1 (the event so far: 207.7).

## Timeline (local time = UTC)

- 15:49 the brief. The event's work folder from the morning's track-2 run was in the Recycle Bin: put back, so both
  tracks share one state.
- 15:56-16:16 analyse. 16:23-16:31 the sharp-ends pass. Then the lineup (14 of 14 matched), the ends, the covers for
  two talks with addresses on screen, the approvals.
- 17:16 `ship` started from a hidden PowerShell window. Stopped and started again at 17:18 with git on the PATH
  (finding 1).
- 17:24 Ario's talk stopped at the check before Descript (finding 3). 17:35-18:57 twelve edits in Descript, two at a
  time.
- 18:47 Miko's talk flagged for a redo: his Descript edit had been skipped (finding 2). The upload left it out.
- 19:06-19:08 twelve videos up; 19:10 thumbnails, playlist, captions, the playlist sorted, the report. Job ended.
- 19:11 `ship` again for the two talks. 19:13 the first 15 transcripts on the site. 19:28 Miko done, 19:32 Ario done,
  19:33 both public; then "the day's allowance is used up", and the playlist sort stopped half-way (finding 4).
- 19:39 the report again, with two notes' times corrected (finding 6). 19:43 the last two transcripts on the site.
  19:47 the sheet links.

## What went wrong, and the fix

1. **git is not on the PATH of PowerShell and scheduled tasks on this PC.** A `ship` started that way cannot push
   the links to the site; the first one was stopped within two minutes, before any talk went to Descript. The
   catch-up had been logging "site transcripts not done - [WinError 2]" (13:25, 16:25). Fixed and landed during the
   run (791566663e, 17:27): the factory finds git itself. The 19:25 catch-up ran clean.
2. **Descript's edit was skipped for Miko's keynote.** The "already edited" guard compares a composition's length
   with the media files of the Descript project whose name starts like the talk. A file left in the event's project
   by his other talk, "Miko Pawlikowski (2) (redo 2).mp4" (0:52:14), matched "Miko Pawlikowski", so the new
   composition looked already shortened and went out raw: no sound clean-up, nothing trimmed. Found in the second
   look at the finals, before any upload. Fixed and landed (76dcf7521f, 19:07): only the talk's own uploads count
   (`own_media`), and an edit skipped with no paid edit on record is named under "Please check". His talk was redone
   with a real edit (14.49 credits) and went up as the edited version; the raw one never reached YouTube.
3. **Ario's cut ended inside a word.** The check before Descript stopped it (no credits spent). The end was moved to
   a clean one after a rehearsal cut of the last seconds. The same `ship` does not try such a talk again, so it rode
   the second pass.
4. **The playlist sort left three public videos out of the playlist.** The sort took every out-of-place talk out
   first and added them back afterwards. It started right after the pass had said the allowance was used up: it took
   out Miko, Evgeni and Ario, the fourth take-out was refused, and the sort returned without adding the three back.
   Their videos, links and pages are fine; only the playlist lacks them until the reset (the next sort adds whatever
   is missing). Also wasteful: at 19:10 it moved 15 talks (1,500 units) where 3 were out of place (300). Fixed in this
   change: no sort in a pass that ran out of allowance; one talk at a time, out and straight back in, so at most one
   is ever out, and that one's record says "still to add: playlist", which brings the catch-up back for it; the plan
   keeps every talk that is already in the page's order (not only those at the very front), so a sort cut short goes
   on where it stopped. Tests replay the night (tests/youtube_smoke.py; they fail on the old code).
5. **`ship` did not see that the extras had stopped.** It waits or hands the upload to GitHub only when a line says
   "upload limit" or "quota"; the extras' line says "the day's allowance is used up". Nothing was lost (the catch-up
   finishes extras), but the report alone said what was left. Open, below.
6. **Two "please check" notes pointed about 50 seconds late.** I wrote their times from the cut; the finished video
   is shorter. Lewis Isaac's covered lists are at 0:11:58-0:12:10 and 0:12:38-0:12:46, Michael Cote's covered slide
   at 0:07:38-0:08:25 and the closing slide from 0:27:20. Corrected in the report at 19:39, checked on stills of the
   finals. Rule in the skill: name what is on screen, and take a time from the final. Related: `selfcheck --again`
   dropped a cut's own note from the report; fixed here (`doubts_for`), so that is now the way to refresh one.
7. **My forecast of the upload limit was wrong** ("about 6 a day"). Uploads have their own limit of 100 a day; 17
   went up today. The 10,000 units go on the extras: 500 a talk, and 100 for each talk the playlist sort moves. The
   figures are in the skill now.
8. **The test suite was red on this PC** (the open item of the track-2 postmortem). Two causes, neither in the
   factory's working code: the tone fixture of `tests/smoke.py --no-whisper` peaks at -28 dB, so since the boost of
   very quiet recordings (e73381ab21, 2026-12-06) it was boosted and five checks failed; and a check in
   `tests/autopilot_smoke.py` depended on today's date (its release date, December 10 2026, had passed). Both fixed:
   louder tones, a pinned clock. All three suites pass: smoke 74, YouTube 66, autopilot 22.

## What worked, to repeat

- **A second look at every final before the upload** (length against the cut, loudness, peak, first and last
  words, stills): it caught the raw keynote while the job was still running.
- **A redo flag holds one talk back while a job runs.** `redo` is refused then, but the workbench's flag is read by
  the upload, which leaves the talk out; the next `ship` redoes it.
- **A rehearsal cut before moving an end**: cut the last seconds with the new end and listen, then save.
- **Covers checked twice**, in a test cut and in the final. A reader's hit that was left turned out to be the
  speaker's website link, read as an address: zoom in before widening a cover.
- **Videos first**: all 14 videos were public before the allowance ended; only two captions and the playlist waited.
- **One folder per event across tracks**: with the folder back from the bin, the report, the playlist and the upload
  record cover tracks 1 and 2 together.

## Left

| What | Owner |
|---|---|
| After the reset: captions for Miko and Ario, the three videos back in the playlist, then mark the `waiting` note done. The PC has to be awake at a catch-up after 08:00 UTC (the next is about 10:25) | the catch-up / Claude |
| `ship` could say "extras wait for the reset" itself and put it in `waiting`, instead of ending silently. Small, but it changes when a ship hands off or waits: a proposal, not done | Claude, after Marek's nod |
| A sort cut short exactly at a take-out leaves every talk in the playlist and nothing "still to add", so the catch-up has no reason to come back: the order is finished by the next pass that runs for the event. A mark on the playlist's record would close it | Claude |
| One loud click over full scale in Miko's final (+0.7 dBTP, three samples at 0:26:13); the check names it. A limiter after the export would remove such clicks for every talk: a change to the sound of all talks, so a proposal only | Marek decides |
| Descript dropped Giovanni Pepe's very quiet "Hi everyone," (the video starts on his name), and captions keep some sentence starts in lower case. Idea: capitals after a full stop in the proofread | Claude |
| Two helpers of this session deserve to be factory commands: a rehearsal cut of a talk's new end with the end check, and a second look at the finals (length, loudness, peak, first and last caption lines, stills). They were scratch scripts with this PC's paths in them | Claude |
| In the WWW sheet Miko's keynote row has an older title than the site, and his hands-on row is there twice | Marek |
| On the event page Miko's speaker card opens his hands-on talk; the keynote video is on the schedule row and on its own page | Marek decides |
| Track 4's eight talks (cut on the Mac) have no transcript on their pages. Not found why: the Mac's catch-up should add them; check `sitetext sreday-2026-amsterdam-q4 --dry` there | Claude on the Mac |
| The old copy of Ozlem's talk (h6OYYOF9oD0) is still in the playlist, and the Mac's nine videos sit in front of track 1 (the sort only orders this computer's talks) | Marek (Studio) / Claude |
| In Descript, to delete by hand (`leftovers` names it): the unedited duplicate of "Miko Pawlikowski (2) (redo 2)", 0:46:22. The raw first composition of the keynote stays there, as every redone talk's old one does | Marek |
| Track 3, the rest of track 2, and a sound source for Niek van Raaij | when they come |

## Numbers

- 14 of 14 talks; finals from 0:10:49 to 0:40:01; all 1920x1080, about -14 LUFS.
- From the brief to 12 public: 3 h 19 min; to 14 public: 3 h 44 min. First job 17:18-19:10, second 19:11-19:33.
- Descript: 164.2 AI credits for track 1 (the 12 of the first pass 140.07, Miko's redo 14.49, Ario 9.66).
- YouTube: 17 uploads on the day (3 of track 2, 14 of track 1); the 10,000 units ended at 19:33.
- GitHub Actions: nothing used (no hand-off).
