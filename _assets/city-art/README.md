# City art for the event cards

Engraved skylines in the Pune card style (December 20 2026), made with Nano Banana 2 on ElevenLabs, with the Pune card as the style reference.
White on black: `make_cards.py` lays them under the card text in each brand colour, at least 24 px below the date.
One drawing per city, shared by SREday, LLMday and PLATFORMday. Not deployed.

Past cards (December 22 2026): the 2026 NYC, San Francisco and London cards of LLMday and PLATFORMday use these drawings too.
Cities without a drawing here keep their own, lowered until the text is clear (`own:` in `make_cards.py`): Austin 40 px on LLMday, 60 px on PLATFORMday, Bangalore 20 px.
Always start from the card as it was before (git history): lowering twice moves the drawing twice.

These are the cards of the home page, of the 2027 events too (Marek, December 23 2026: "For the main website, we'll roll back the old visuals for now, I like them more"). The events' link previews and the thumbnails on `/<event>/teasers/` are another picture, "on stage", which the build makes by itself: `_assets/stage-cards/make_cards.py`.
