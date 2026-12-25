# LIVE talk factory - with Claude

<p class="tag-good">Recommended!</p>

The same job as the **No Claude, manual** tab, but you talk to Claude and it runs the factory for you: it adds the recordings,
analyses them, reads the whole day's transcript to find every talk, cuts them, sends them to Descript, exports and
writes the YouTube texts. You only do the two checks a person has to do - approving the cuts and reviewing the talks
in Descript - and the YouTube upload.

Claude knows the factory through the **live-factory skill** that comes with the sreday repo, so any teammate's Claude
works the same way.

---

## 1. One-time setup

1. **Claude Code**: install it from https://claude.com/claude-code (the desktop app, or in a terminal
   `npm install -g @anthropic-ai/claude-code`) and sign in with your Claude account.
2. **The repos**, side by side in one folder (e.g. `Documents/GitHub/`):

    ```
    git clone https://github.com/sreday/sreday.git
    git clone https://github.com/sreday/llmday.git        # for LLMday events
    git clone https://github.com/sreday/platformday.git   # for PLATFORMday events
    ```

3. **The factory itself**, once - this one you run yourself, because it asks for your Descript API token
   (Descript → Settings → API tokens), which should never go through a chat:

    - Mac: `bash sreday/live-factory/setup.sh`
    - Windows: double-click `sreday\live-factory\setup.cmd`

4. **Start Claude in the sreday folder**: open a terminal there and run `claude` (or open the folder in the desktop
   app). Check it with: *"Is the LIVE talk factory ready on this computer?"* - Claude runs the health check and tells
   you what, if anything, is missing.

---

## 2. Ship an event in one go (autopilot)

Say *"Please ship the talks from SREday London 2026 Q1 through the live talk factory"* and give Claude the
recordings (and the separate sound, if any). Claude does everything else without asking:
- it finds the talks and their sharp starts and ends;
- it checks the slides and the sound;
- it approves the cuts itself;
- it runs Descript;
- after the export it checks every finished video itself, in place of your review in Descript: its first and last
  words heard again, no silent stretch, no black picture, loudness, length;
- it uploads each checked talk to the brand's YouTube channel.

On YouTube, each talk gets:
- its title, description and chapters;
- the website's thumbnail and the subtitles;
- a place in the event's playlist, in the order of the schedule;
- a schedule: **private, public exactly 5 weeks after the event at 09:00 local time**. An event older than that is
  public as soon as it is uploaded.

Claude also puts each link into the event's sheet (the website shows the video only from that day). Then it writes
`ship report.md` and a postmortem:
- what is on YouTube and when it goes public;
- how many talks of each track are on video (talks count as missing only when you shipped the whole event);
- which are problematic and what would fix them;
- the Descript credits, and the leftover compositions for you to delete.

It goes in two parts. First, while you're there (about an hour after the recordings are in), Claude makes every
decision: which talk is which, the exact start and end of each, the slides. Then it starts one long job and says *"you
can put the laptop down"*. Leave it plugged in with the lid open: the factory keeps the computer awake by itself, but
a closed lid or an update restart still stops it. Through the night the job:
- cuts, edits, exports, proofreads, checks and uploads every talk;
- tries again whatever failed for a passing reason;
- waits for YouTube's next day if its daily limit is reached.

Talks that are fine are shipped. Talks that are very likely fine but have something to look at (an unsure match, a
long pause, a short blackout) are shipped too, and listed under "Please check" - they stay private until the release
date, so there is time to watch them (not when the event is older than five weeks: those are public at once). Talks that can't be shipped (not recorded, sound lost) are left out, not
shipped broken. When Claude starts the night
job, it asks its one question in the same message: whether you have the missing material. It doesn't wait for the
answer - everything else is already shipping - and whatever you send later goes in as a follow-up. After that it
never stops to ask.

Claude asks you nothing while it runs: every judgment call (an unsure talk, a missing source, a deck from another
version) is made by the rules and written into the report. Afterwards, just say what you want: *"fetch Kevin's talk
from this file"*, *"redo Jay's talk"*. A talk that isn't sure
(its start lost, its sound dying) is never guessed: it waits, and the report says why.

### A new computer in one sentence

Install Claude Code (claude.com/claude-code) and sign in with your account. Open it anywhere and paste this, word for
word:

> Set up the LIVE talk factory on this computer: clone https://github.com/sreday/sreday into Documents/GitHub and
> follow live-factory/SETUP.md

That's all. Claude installs whatever is missing (Git, Python, ffmpeg), clones the brand repos, installs the factory,
signs it in from your Drive, checks it and opens the progress page. The only thing it may ask: to turn on the Google
Drive connector (claude.ai > Settings > Connectors). Later, on a computer that already has the repo, you can also
start Claude Code in the sreday folder and say *"set up the factory on this computer"*. Claude
clones the other brand repos, installs everything (`live-factory/bootstrap.py` - no questions), fetches your
sign-ins from your private Drive vault through your Claude account's Drive connector (the YouTube channels and the
Descript token - no API key to type), and runs the health check. Needed on the computer: Git, Python 3.9+, Claude Code
signed in with your account (with the Google Drive connector on).

The vault is one file, `live-factory vault.json`, in your owner-only Drive folder "Claude (private)". Claude keeps it
current whenever a sign-in changes. To revoke everything at once: Google account > Security > third-party access
("Conf42 factory"), and Descript > Settings > API tokens.

### Launch checklist: once per computer (by hand, or what Claude checks)

Do these once on every computer that ships events, Mac or Windows. Ask Claude *"Is the factory ready to ship
<event>?"*: it runs the checks and tells you what is missing. A run that starts without them stops at the first
missing piece.

1. **The repos, side by side in one folder** (e.g. `Documents/GitHub/`), all up to date with `git pull`. The
   factory is in the first one; each event's lineup comes from its own brand's repo.
    ```
    git clone https://github.com/sreday/sreday.git
    git clone https://github.com/sreday/llmday.git
    git clone https://github.com/sreday/platformday.git
    git clone https://github.com/Prompt-Engineering-Conference/2026.promptengineering.rocks.git
    ```
2. **Python and ffmpeg.**
    - Mac: `brew install python ffmpeg`.
    - Windows: Python 3.12 from python.org (tick "Add to PATH"), and `winget install Gyan.FFmpeg`.
3. **The setup, by you** (it asks for your Descript API token, which never goes through the chat):
   `bash sreday/live-factory/setup.sh` on the Mac, or double-click `sreday\live-factory\setup.cmd` on Windows.
    - **Run it again after every update that changes `requirements.txt`**; the 2026-11-27 update added `tzdata` and
      `pillow`. Otherwise `doctor` says "Python packages: missing".
4. **YouTube, once per channel, by you:**
    - You need to be the channel's **owner or manager**: an editor can't sign the factory in (PEC, for now).
    - You need the OAuth client file of the Google Cloud project "Conf42 factory" (a "Desktop app" client, JSON).
      Copy it to the computer yourself, from the private folder, e.g. to `~/.claude/private-work/youtube-client.json`.
      Never put it in a repo or a chat.
    - Then, in Claude Code (on Windows use `env\Scripts\python` in place of `env/bin/python`):
      ```
      ! cd sreday/live-factory && env/bin/python -m live_factory youtube-login sreday ~/.claude/private-work/youtube-client.json
      ```
      On Google's "Choose an account or brand account" screen, pick the **SREday channel itself**, not your own
      account. Past the "unverified app" warning, use *Advanced*. Then do the same for `llmday`, `platformday` and
      `pec`.
    - The sign-in stays on that computer only, in `~/.live-factory/youtube/`, outside every repo. A channel other than
      the brand's is refused.
5. **Claude Code on this computer, signed in** - it proofreads the subtitles before they go to YouTube (on your
   subscription, no API key). `doctor` shows "Claude Code (transcript proofread)".
6. **The health check:** *"run the factory doctor"*. Everything must say OK, and "YouTube sign-ins" must list the
   brands you ship.
7. **The first run downloads Whisper** (large-v3, about 3 GB, into `~/.live-factory/whisper`), so it needs the
   internet and the disk space.
8. **Disk:** 150 GB free for a full day: the copied recordings, the cuts, Descript's exports and the finals.
9. **Power:** plugged in, with the lid open. While a job runs the factory keeps the computer from sleeping by itself,
   but a closed laptop lid, a flat battery or an update restart still stop it. On Windows, pause Windows Update for
   the day.
10. **One folder per computer:** always run the factory from the same `sreday/live-factory`. Its `local/` folder keeps
   the ledger of paid Descript edits, which stops an edit being paid for twice.
11. **One computer per event:** the event's work folder, its state and its YouTube record all live on the computer
   that runs it.

How fast it goes:
- **A PC with an NVIDIA card** (Elephant, RTX 5090): an 8-hour day is analysed in about 15 minutes, and the edges
  take about 1 minute a talk.
- **A Mac (M1/M2):** the analysis takes about 35 minutes; the edges run on large-v3 too, a few minutes a talk.

The Descript part and the uploads take the same time on either.

### Launch checklist: before each event

1. `git pull` the brand's repo. The event's `metadata.yml` must have:
    - `start_time` with the UTC offset, e.g. `"2026-10-23T09:00:00-05:00"` - the release date comes from it;
    - `city_name`, whose time zone must be in the factory's `settings.yml` (`youtube.timezones`) - else the release
      can be an hour off in summer time; Claude adds a missing city;
    - the brand's `youtube_url`.
2. **The thumbnails exist:** open `https://<brand>.com/<event>/teasers/` - the YouTube tab must show a picture for
   every talk. The website draws them; a talk added late needs the site rebuilt first.
3. **The decks** came in through the deck dump (`/deckdump`). Claude also checks this and lists the missing ones.
4. **The recordings**, and any separate sound, are on this computer or on a disk plugged into it.
5. Then say *"Please ship the talks from <event> through the live talk factory"* and give the paths.

Things to know during a run:
- **The YouTube limit:** about 100 uploads a day per Google project. A big event or two events in one day can hit
  it; the run says so, and the next run (or *"upload <event>"*) carries on.
- **Leftovers in Descript:** a failed upload can leave a composition behind. The API can't delete one, so they are
  listed in the report for you to delete.
- **The report and the postmortem** come at the end. It counts the videos per track; talks
  that are problematic or held are named, each with why. Say "this is track 2" and the other tracks are just a count;
  say "ship LLMday London" (all the material there is) and talks without a recording are named as missing and get a
  grey "No recording" button on the website.

## 3. Process an event step by step - what to say

Replace the event and paths with yours. Events are named like `sreday-2026-london-q1` or
`platformday-2026-austin-q4`; Claude can find the right one if you just say "PLATFORMday Austin Q4".

| Step | Say to Claude | What happens |
|---|---|---|
| Launch | *"Launch the factory."* | Claude starts the app if needed and opens the progress page (http://localhost:8043) in your browser: bars per stage and per talk, then only what needs you. The detailed workbench is http://localhost:8043/workbench. |
| Add | *"Add the recordings from /Volumes/CARD/DCIM for PLATFORMday Austin 2026 Q4, day 1."* (more rooms: *"…room 2 is track 2"*) | The files are copied in as a checked, read-only backup. Your originals are never touched. |
| Separate sound | *"The sound was recorded on the desk too: D:\ZOOM0001.wav, day 1."* | Added as separate sound. After the analysis it is placed on the videos by itself (different start, clock drift, files split in pieces - all fine); the talks it covers get its sound. |
| Analyse | *"Analyse them."* | Sound, transcript, stills - free, on your computer. About 35 min for an 8-hour day; Claude runs it in the background and tells you when it's done. |
| Find the talks | *"Match the lineup."* | Claude reads the whole day: greetings, "I'm …", the MC, closing lines, Q&A, pauses, titles and abstracts. It gives you a table of every talk with start, end and anything doubtful, and asks you what only someone who was there knows ("who spoke last?"). |
| Sharp ends | *"Check the starts and ends."* (Claude does it anyway before the run) | The factory listens closely at both ends of every talk; Claude reads each one and gives you its first and last sentence: the speaker's first words to the room, their last finished sentence before the Q&A (ideally the closing "thank you"). The Q&A is always out; a talk never stops mid-sentence. Anything unsure, Claude asks you. |
| Saturated sound | *"Which talks have saturated sound?"* | The talks whose sound is clipped (cracking on loud words), with the minutes where. In the run: the clean track where there is one; else the repair tools tried on 30 s and judged, the best one repairs the talk (normal Studio Sound); Studio Sound 100% only when none helps. |
| Slides check | *"Look at the slides."* | For every cut: which deck pages it found on screen and will show full screen, build steps, night mode, the separate sound - with a before/after picture per talk. Claude names any deck that looks like another version than the one presented: if only the fonts differ it can still use it (*"use Kevin's deck anyway"*); if the words differ, ask the speaker for the deck they presented. |
| Approve | Claude approves every cut that works by itself (Marek 2026-11-29: "if the talk works, don't wait for me") and names the ones it holds. You can still check the workbench (http://localhost:8043/workbench). | Nothing goes to Descript before this. |
| Descript | *"Run the factory."* | Claude says how many talks and roughly how many Descript credits (8-30 per talk), then cuts, uploads and edits them. Watch it on http://localhost:8043/status or ask *"how is it going?"*. |
| Review | Claude marks the talks that passed every check reviewed by itself and exports them; the factory checks each final video (first and last words, silences, black picture, loudness, length) and names any that fail. Watch any talk in Descript if you want - say *"redo X"*. | Only reviewed talks are exported. |
| Export | *"Export the reviewed talks."* | Final light MP4s, subtitles, chapters, YouTube loudness. |
| YouTube | *"Write the YouTube items."* | Titles, descriptions and thumbnail links, ready to paste. You upload. |

## 4. Handy things to ask

- *"What's the status of PLATFORMday Austin?"* / *"Which talks are waiting for my review?"*
- *"Why is Daniel flagged?"* - Claude reads the flags and the transcript and explains.
- *"What are we waiting on?"* - Claude runs `waiting` (every event on this computer) and reads you the list: held
  talks, talks not cut, stopped talks, reviews waiting in Descript, your own notes (`waiting <event> add "..."`).
- *"Which talks weren't recorded?"*
- *"Thomas's end is cut off - redo it with 2 more minutes."* - Claude fixes the cut and flags the talk for a redo: it
  is cut again and uploaded as a fresh composition "Thomas Cameron (redo 2)"; the old one stays in Descript.
- *"Edits are paused - what happened?"* - Claude reads the edit reports and tells you what to check in Descript
  before it resumes.
- *"Publish the status."* - updates the Factory logs tab of this page.
- *"Which compositions do I delete in Descript?"* - Claude lists the leftovers failed uploads left behind (same name
  as the talk, so it gives the length of the one to delete).

## 5. What Claude won't do on its own

- Approve or mark reviewed a talk that does NOT work (flagged, unsure, failed a check) - those it names and holds.
  Talks that work it approves and marks reviewed itself (Marek, 2026-11-29).
- **The exception: Reliaburger talks always ship** (Marek, 2026-12-16: "publish all burger-related videos - bypass
  the live factory requirements for all burger content"). A keynote, talk or workshop about Reliaburger is never
  held: not for a missing deck, a loose slide match, a failed check or a waiting review. Claude approves it, marks
  it reviewed and uploads it, and names what was off in the report as a note, never as a hold. A talk that was not
  recorded at all still has no video.
- Touch, move or delete your recordings, or free disk space by deleting things on its own. When your disk is low it offers to clean up junk and cache
  files: it shows you what they are and how big, and deletes only what you pick.
- Handle your Descript token or any password.
- Upload to YouTube - except when you ask it to ship an event, and then only to the brand's own channel, private
  until the release.

If something looks off, just describe it - *"the sound on Raul's talk is only on the left"* - and Claude finds out why.

---

## Changelog

- **2026-12-25** - Late events (Marek: "it's always 5 weeks after the conference date, not after upload date. So an event that waits months to be uploaded, jumps straight in"): a `video_release` later than five weeks after the event is not taken any more, by the factory (`release_at`) or by the sites (`videos_at`). New: `release <event> [--dry]` makes videos public that sit private past their date; the cloud repo can do it for a computer without the sign-in (README, "Late events").
- **2026-12-23** - Playlist order (`ytupload.playlist_order`, `readd_plan`): one talk at a time, every talk already in the page's order stays, a sort cut short goes on where it stopped, and no sort in a pass that said "the day's allowance is used up". The day's figures are in the skill ("YouTube order").
- **2026-12-23** - "Please check": the cut's own note, an edit skipped with no paid edit on record, then the final's doubts - the same from the run and from `selfcheck <event> "<talk>" --again` (`Run.doubts_for`). A note that names a moment gives what is on screen or the final's time.
- **2026-12-23** - Recordings come track by track: name a track ("this is track 2") and the others are just a count ("Track 1: 0 videos so far"), never "missing" and never asked for - in the report, the progress page, the Waiting list and the Factory tab. Ship the whole event ("ship LLMday London") and talks without a recording count as missing.
- **2026-12-23** - A talk confirmed to have no recording gets a grey **No recording** button on the website, in place of Watch. It is set only when the whole event was shipped (`whole <event> on`). If the talk turns up later, ship it: the video replaces the button by itself.
- **2026-12-18** - A computer without the GitHub command line (`gh`) no longer stops the health check with an error: the cloud upload line just says it can't reach the cloud, and the run keeps the upload on the laptop.
- **2026-12-16** - Reliaburger talks always ship (Marek: "bypass the live factory requirements for all burger
  content"): no hold for a deck, a check or a review; what was off goes in the report as a note. See section 5.
- **2026-12-06** - Black screen in the middle of a talk (the picture gone, only the sound) is filled with the closest picture: the slide or shared screen before it stays up, or the first picture after when the talk opens on black.
- **2026-12-06** - A very quiet recording (desk recordings at -57 dB, LLMday Montevideo) is made louder before anything else reads it - a boosted copy in the work folder, the recording itself untouched. A separate sound recording is only left out where it has no sound at all; low is never "silent" any more.
- **2026-12-07** - Old videos waiting to be deleted in YouTube Studio now get a **golden bin** thumbnail (same in the Conf42 factory), so every one to remove looks the same.
- **2026-12-06** - A talk redone after it went public goes up as a new video; the old one, left for you to delete in YouTube Studio, gets a plain still of the talk as its thumbnail instead of the designed one, so it is easy to spot.
- **2026-12-06** - A Descript edit that ended in an error ("Insufficient AI credits") is marked failed in the ledger: the next run starts a fresh edit instead of waiting on the dead job again, and a failed job never counts as paid.
- **2026-12-05** - Slides shown inside an app window (Google Slides editor, a desktop) or in black bars are zoomed to fill the frame, section by section (`"zoom"` in the cut); demos before and after stay as they are. The deck from the deck dump still comes first.
- **2026-12-12** - Missing talks (Marek: "live events have hiccups so it's OK ... Single video per track gets a mention and no big deal"): `progress.missing_lines` - under 30% of the lineup, one plain line, nothing to fix; 30%+ (`MISSING_ASK`) asks whether a recording was left out. Never chase missing talks.
- **2026-12-12** - Transcripts on the site (`sitetext.py`, Marek: "so that people can't read them but the robots can read and reference them"): as soon as a talk's video is uploaded (no waiting for the release - the page only shows it once the video is out; Marek: "skip the delay for transcripts so it's easier to manage"), its proofread `srt/<talk>.srt` becomes paragraphs in `<brand repo>/<event>/_db/transcripts/<YouTube id>.txt` for every event whose talks.csv shows that video (PEC London gets LLMday London's), committed by path and pushed to main. The site build (`_build/transcripts.py`, same file in the SREday, LLMday, PLATFORMday and PEC repos) folds it under the video, closed - never hidden text, which Google treats as spam. The catch-up does it every round; by hand: `sitetext <event> [--dry]`.
- **2026-12-05** - Spanish joins Portuguese as a second language (LLMday Montevideo 2026 Q4, mostly English): Spanish talks are heard by themselves, keep their "este"/"bueno" (no filler removal) and get English captions next to the Spanish ones.
- **2026-12-04** - Until the videos are out, each talk on the website has a grey Watch button with the date on hover,
  instead of the countdown.
- **2026-12-03** - Events in two languages (`language.py`, settings `event_languages`): each talk's language is heard from
  its sound; `"language": "pt"` in its cuts.json entry sets it by hand.
- **2026-11-29** - The upload leaves the laptop by itself: when `ship` meets YouTube's daily limit and every approved
  talk is finished and checked, the state and the finals go to the private repo sreday/live-factory-cloud and its
  GitHub workflow uploads (08:10 and 20:10 UTC); the laptop's copy is marked `youtube_elsewhere` and uploads nothing,
  the catch-up brings the links home (`cloud.py`, settings `cloud`). Once per brand: the secret YOUTUBE_<BRAND>
  (doctor line "Cloud upload" says which are missing).
- **2026-11-29** - `ship` waits for YouTube's next day also when the quota is already used up at its first read of the
  channel (it ended at once before - another event's uploads had used the day).
- **2026-11-29** - `factory-windows.ps1` (Windows twin of factory-mac.sh, doctor "No sleep, no auto-restarts", the
  35-day pause renewed by running it again); factory-mac.sh also clears the queued update and scheduled restarts.
- **2026-11-29** - `factory-mac.sh` (no sleep, no auto-updates; doctor line "No sleep, no auto-updates") and the
  battery floor (`battery_floor`, default 10%: no new step on a dying battery).
- **2026-11-29** - Catch-up after a restart: a line in local/catchup.log every round, the app started again
  (`serve --no-browser`), a cut-off `run` resumed on step-by-step events too (`ship` stays autopilot only).
- **2026-11-29** - Both gates are Claude's when the talk works (Marek: "you approve these automatically next time -
  if the talk works, don't wait for me"): approve every cut that passed the lineup, ends and slides checks; mark
  reviewed every talk in Descript whose pre-upload check passed and whose edit report is clean, then export; hold and
  name only the ones that don't work.
- **2026-11-29** - `audiosync.dead_ends`: a chosen recorder's dead lead-in / tail (5 s+) goes to the next best one or the
  camera. Precheck "starts on 'you'" on a separate-sound talk can mean a dead mic, not a late cut - check the levels.
- **2026-11-29** - "cutting failed:" with nothing after it = ffmpeg stopped by the stall guard. Slide lists now hold a
  page in 5 s entries; a cut with one page up for minutes no longer hangs.
- **2026-11-29** - `waiting [<event>] [--fetch]` = the Waiting on list (waiting.py), also on the progress page and in
  status.json. Hold a talk for its deck: in its cut `"approved": false` + `"held": {"why": "waiting for the deck ...",
  "since": "YYYY-MM-DD"}` - the uploader skips it, the list shows it (nudge again after 7 days), and `catchup` puts
  it through when the deck turns up (work folder decks/, the site's slides/, or the brand repo's origin/main where the
  deck dump ships): deck copied in, redo, approve, ship. Rule (Marek 2026-11-28): a talk that would ship without its
  slides -> hold it and nudge the speaker. Deck overlay fix: no `fps` filter on the deck input (Hamburg Q2: 38 GB,
  then "cutting failed:" with no message).
- **2026-11-28** - Black camera, deck at hand: cut `"picture": "deck"` + `"slides": [{"at": "h:mm:ss", "page": n}]`
  (recording time, 1-based). Write the slide times yourself from the transcript vs the deck text (`deck_text`);
  without `"slides"` the factory drafts them from the words (`plan_from_words`), which can drift on samey decks.
- **2026-11-28** - Several recorders over one room: the clearest recorder with speech wins per stretch
  (`audiosync.best_pieces`), not the first one placed. Zoom `.TAKE` folders: add their WAVs by name.
- **2026-11-28** - Each uploaded video and the event's playlist go onto the website at once. Until the release the
  talk page says the video is ready, with a countdown to its premiere and the next event to attend; the player
  appears by itself at the release.
- **2026-11-28** - Every bar on the progress page shows the estimated time left ("about 25 min left"), from its own pace, or from how long this event's talks usually take.
- **2026-11-28** - On a laptop running from its battery, the factory says so: a yellow banner on the progress page,
  a line in the log and in the health check, and Claude mentions it when it starts the night job.
- **2026-11-28** - "Survival of the fittest": good talks ship; very likely good ones ship too, listed under "Please
  check" (private until the release); unshippable ones are left out and asked about at launch.
- **2026-11-28** - Overnight shipping: Claude makes all decisions first, then one job runs the whole night (retries,
  and a wait for YouTube's next day when its limit is hit). Unshippable talks are left out, and the question about
  missing material comes only at the end.
- **2026-11-28** - Shipping an event asks no questions mid-run. Claude decides with the factory's rules (an unsure
  talk is cut when the evidence is clear, otherwise skipped) and writes every call into the report. You say "fetch X"
  or "redo Y" afterwards.
- **2026-11-28** - PEC is on the shelf: it's a friend's channel, so the factory makes PEC's finished videos and leaves
  them in the final videos folder to hand over, with no upload and no sign-in.
- **2026-11-28** - A new computer in one sentence: *"set up the factory on this computer"*. Claude installs
  everything with no questions and brings the YouTube sign-ins and the Descript token from your private Drive vault,
  so no per-computer keys or sign-ins.
- **2026-11-27** - The app opens on a plain progress page (bars, then only the real issues); the workbench is at
  /workbench. The subtitles are proofread by Claude in the talk's context before they go to YouTube. After a full
  review of the factory with Claude Fable, about 40 problems were fixed, among them:
  - no Descript edit paid for twice after a network blip;
  - a damaged recording no longer hangs the cut;
  - portrait phone videos are no longer squashed;
  - a talk from two cameras of different sizes is joined properly;
  - a talk with no sound stops before Descript;
  - the Windows crash after about 100 Whisper uses is gone;
  - the speaker's own "on stage" / "next up" is no longer taken for the MC;
  - one job per event at a time.
- **2026-11-27** - Launch checklist for shipping a whole conference on any Mac or Windows computer (section 2). The
  factory now keeps the computer awake while a job runs. The upload got tougher too: a talk YouTube refuses no
  longer stops the others, and a rerun uploads what the day's limit left.
- **2026-11-27** - Autopilot: *"ship the talks from <event> through the live talk factory"* runs the whole way to
  the brand's YouTube channel. Claude approves the cuts, the factory checks each final video itself, and the upload
  carries the title, description, chapters, thumbnail, subtitles and playlist. Each talk goes up private and becomes
  public 5 weeks after the event at 09:00 local. Then come the sheet links, a ship report and the postmortem.
- **2026-11-27** - Sharp starts and ends: the factory sets every talk's first and last words itself (Q&A always out,
  never mid-sentence, a close that trails off ends on the firm sentence before it); no extra footage to trim in
  Descript.
- **2026-11-27** - Saturated sound: clipped talks are found (also before the run: *"which talks have saturated
  sound?"*); the clean track is used where there is one, else the best repair tool that proves itself on a sample;
  Studio Sound 100% in Descript only as the last resort.

- **2026-11-27** - Every cut is checked before Descript (pages in the picture, the recorder's sound in sync, the
  camera's pilot sound gone); a failing talk stops before any credits are spent and Claude tells you why.
- **2026-11-27** - Best slides and best sound: deck pages replace the slides on screen (Presenter View, taskbar,
  headshot, a TV in the room), builds kept, demos stay video; night mode put right; sound recorded on its own device
  is placed on the videos and used. Ask *"look at the slides"* before a run to see it per talk.

- **2026-11-25** - Fixed: a speaker with a dot in their name (e.g. "Funmilade A. Lesi") no longer fails at the Descript
  upload. Claude also watches for an emptied room picking up sound from the other room, and knows the m4a in a Zoom
  Drive zip can't fill a muted stretch.

- **2026-11-24** - Talks that arrive already edited (one file per talk, from a partner) go to Descript whole: no trim,
  their Q&A kept. Fixed: a talk with only a short title and no abstract no longer makes every other talk look like a
  "swapped slot".

- **2026-11-10** - Claude checks which room each recording shows (the Meet/Zoom tile name on the frames), because one
  recording can switch rooms during the day (PLATFORMday San Francisco: the keynotes, then the mini room).
- **2026-10-29** - Claude cuts every closing Q&A (you can put one back from the 60 s margin), asks before adding a
  talk that isn't in the lineup, sends talks it is unsure of to Descript when you say so, and tells you when a Zoom
  recording has stretches with the mic muted. Runs on Windows with an NVIDIA card. After every event Claude writes a postmortem
  (`live-factory/postmortems/`) and acts on what it finds.

- **2026-10-19** - Claude's morning report lists the leftover Descript compositions from the factory's own check
  (with lengths), and the factory checks disk space before every cut and export, not only at the start.

- **2026-10-17** - When the disk is low, Claude offers to clean up junk and cache files and shows you what first.
- **2026-10-17** - Each event gets its own Desktop folder named after the conference (`video factory - LLMday Austin
  2026 Q4`).
- **2026-10-17** - "Launch the factory" opens the workbench on the event you're working on.
- **2026-10-17** - "Launch the factory" now always opens the workbench in your browser. Claude also writes each new
  practice it learns on a real day into the factory's README and these manuals straight away.
- **2026-10-16** - Tabs renamed and reordered: **Run with Claude** (first), **No Claude, manual**, **Factory logs**.
- **2026-10-16** - First version, with the live-factory skill in the sreday repo.
