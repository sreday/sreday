# Postmortem: SREday Campinas 2026 Q4 (sreday-2026-campinas-q4), 2026-12-04

Blameless. Facts from state.json, the ship logs and the session. Machine: the Mac. Autopilot ("ship this hands-off").
First event in two languages: 15 talks in Brazilian Portuguese, 2 in English.

## Result

- 23 rows in the lineup: **17 talks on YouTube** (private, public 2027-01-06 12:00 UTC), in the playlist, with
  thumbnails and captions in the talk's language. The sheet and the website have the links.
- English captions for the Portuguese talks: 5 up, 10 waiting for the next YouTube day (the catch-up adds them).
- **6 not shipped**: 4 voice only with no deck (Klalter Santos, Igor Muralhes, Leonardo Camara & Pedro Alex da Costa &
  Henrique Gense, Fabricio Veronez), 1 no-show (Joao Hugo Ferreira), 1 in no recording (Felipe Pereira).
  A voice-only talk can still be rebuilt if its speaker sends the deck.
- 131.4 Descript AI credits.

## What went wrong, and the fix

- **Good uploads called broken.** Descript shows a new composition as 6 s long until it has read the file. The factory
  looked once, threw the upload away and sent it again (Camilla Martins, Marcelo Capile, Rod Anami). It now looks again
  for 3 minutes.
- **Uploads cancelled by the factory itself.** The orphan check took another talk's finished upload for an abandoned
  one ("Import was cancelled"). An upload now counts as ours until its import ends.
- **The laptop was closed mid-run** (05:10 to about 14:25). The ship process survived; the talk in flight (Willian
  Bersch Yamashita) and the English captions failed on the missing network and were done again after a restart of `ship`.
- **Private details on screen.** Three talks showed the speakers' own email addresses. New cut field `hide`. The
  covers of Luiz Siqueira & Maria Luiza de Queiroz came from stills at 2 per second, and a scrolling demo slipped
  between them: the address was still readable in the final. Found before the upload, covered again in the final
  itself (a blur over the whole area it scrolls through, on every repeat of the looping demo), checked at 15 stills a
  second: nothing readable.
- **Chapter titles** used Descript's uncorrected transcript ("Floss" for "Floci"). They take the proofread's names now.

## Left

- Descript: 9 leftovers of failed uploads to delete by hand (listed in `ship report.md`).
- Marcelo Capile's final is 65% of the cut: checked, the rest was silence while the demo ran.
- The talk title "Speed up Cloud Learning speding no money" has a typo in the sheet and on the website; YouTube has
  "spending".
