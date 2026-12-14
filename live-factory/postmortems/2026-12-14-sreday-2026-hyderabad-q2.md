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
