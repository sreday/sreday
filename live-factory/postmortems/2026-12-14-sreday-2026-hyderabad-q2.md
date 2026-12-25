# Postmortem: SREday Hyderabad 2026 Q2 (sreday-2026-hyderabad-q2), 2026-12-14

Blameless. Facts from state.json, the ship log and the session. Machine: the Mac. Autopilot. First event whose
material is a partner's YouTube live streams (the SRE Hyderabadi channel, three streams, 6 h 39 min, main room only),
fetched five months after the event (2026-06-27).

## Result

- **2 talks on YouTube** (private, public 2026-12-28 03:30 UTC through `video_release` in metadata.yml, because the
  usual five weeks after the event were long past): Pankaj Jathar (chief guest), the leadership panel. Thumbnails,
  captions, a new public playlist, the links on the site and in the WWW sheet. 27.0 Descript AI credits. No leftovers.
- **8 talks cut, ends confirmed, held for the deck**: Vinay Gattu, Atulpriya Sharma, Chakravarthy Komaravolu, Sathpal
  Singh, Sagar Utekar, Deepanshu Kalra, Ram Iyengar, Rajani Ekunde. The slides are filmed off the projector from a wide
  stage shot; no Hyderabad deck is in the deck dump. Seven nudges drafted in Gmail (Deepanshu Kalra has no address in
  the sheet).
- Not in the streams: the five other training-room talks. Rajani Ekunde's training-room talk was moved into the main
  room and is in stream 3.
- Not cut: the opening ceremony (stream 1, 0:14-0:30).

## What went wrong, and the fix

- **No downloader on the computer.** yt-dlp was put into a temporary folder for this one job (1080p H.264 + m4a came
  down without a JavaScript runtime). If streams become a regular source, it belongs in requirements.txt with an
  `add` that takes a YouTube link.
- **The draft found 4 of 10 talks** and matched the ceremony rows to the keynote and the panel; three afternoon talks
  were "not found". The lineup was written by hand from the brief. The MC introduces every speaker by name and title
  here, which made it sure.
- **The rules' ends ran into the MC** for Atulpriya Sharma (+38 s) and Chakravarthy Komaravolu (+51 s), and Rajani
  Ekunde's start landed on a half sentence before a 3-minute projector silence. All moved by hand with "first"/"last".
- **Sagar Utekar's microphone is off in the stream for 0:22:21-0:25:51** (stream 3). Cut in two parts around it.
- **Vinay Gattu's talk stops for a projector fix** (stream 1, 1:45:09-1:47:43, the MCs fill). Cut from his restart.

## Left

- The eight held talks ship by themselves when their decks land (catch-up), or on Marek's word without decks.
- An email address for Deepanshu Kalra.
- A training-room recording, if one exists, for the five talks not in the streams.

## 2026-12-15/16: the held talks went out on restored decks

- Marek asked for restored decks as the factory's last resort and approved the look on the first one. Shipped with
  restored decks: Atulpriya Sharma, Chakravarthy Komaravolu, Sagar Utekar, Deepanshu Kalra, Ram Iyengar, Vinay Gattu.
  Sathpal Singh shipped as filmed: his whole talk is a live web app in a browser, there is no deck. All private
  until 2026-12-28, with thumbnail, playlist and captions; links on the site and in the sheet.
- **The automatic slide list failed twice**: same-template slides with faint text builds, and a camera that pans.
  Fixed by hand lists (`by_hand`), now a documented practice.
- **The first page covered 116 s of speaker close-up** (Vinay Gattu). New: a first state with `"video": true`.
- **The image model invented small print and redrew logos.** Blurred, painted out; the rule is in the README.
- **Ram Iyengar's end check failed five times**: the expected last words in the cut were wrong, not the time.
- Cost: about 305 ElevenLabs credits a picture from the plan, no overage; Descript as for any talk.
- Left: an address for Deepanshu Kalra; the five training-room talks have no recording; the finished videos were
  checked by sheets and frames, not watched end to end.

## 2026-12-25: out three days early, as they should have been from the start

- Marek saw "Videos available in 3 days" on the June event and asked why. The date was ours, not his rule: "it's always 5
  weeks after the conference date, not after upload date. So an event that waits months to be uploaded, jumps straight
  in". The ten videos went public and the `video_release` line left the event's metadata.yml.
- **Fixed for good:** a `video_release` later than five weeks after the event is not taken any more (`release_at`, and
  `videos_at` on the three sites); the README's advice to set one is gone. The other three events with a date of their own
  (Campinas, Montevideo, London, all Q4) had the right one.
- This computer had no sign-in for the channel, so the cloud repo opened them: `release`, new, README "Late events".
