"""Restored decks (restore.py), without a brand repo, Descript or YouTube.

  env/bin/python tests/restore_smoke.py          (Windows: env\\Scripts\\python.exe tests\\restore_smoke.py)

A generated clip with three "slides" on a lit screen: the slide area and the three states are found and a frame is
written for each; a deck.json becomes a PDF with the same number of pages and no label drawn on them (needs Chrome;
skipped with a line without it); `waiting` says "proposed from <date>" before the month is up and "proposed" after;
`serve` writes the cut and releases the hold, uploading nothing; a real deck arriving afterwards makes `waiting`
suggest the replacement and `replace` puts the cut back; the old public video is set unlisted with a pointer.
"""
import datetime
import json
import os
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, HERE)
import numpy as np  # noqa: E402
from live_factory import media, restore, waiting, youtube, ytupload  # noqa: E402

FAILS = []


def check(what, ok, detail=""):
    print("  %s %s%s" % ("ok  " if ok else "FAIL", what, (" - " + str(detail)) if detail else ""))
    if not ok:
        FAILS.append(what)


class FakeRun:
    def __init__(self, folder, clip, start_time):
        self.dir, self.clip, self.cfg = folder, clip, {}
        csv_path = os.path.join(folder, "talks.csv")
        with open(csv_path, "w", encoding="utf-8") as f:
            f.write("YouTube,status,name,track,day,organization,photo,linkedin,linkedin2,twitter,twitter2,title,abstract,"
                    "description,bio\n")
        self.ev = {"title": "TESTday Testcity", "path": os.path.join(folder, "no-repo"), "id": "testbrand-x", "csv": csv_path,
                   "breaks": [], "rooms": ["main"], "start_time": start_time, "date": start_time[:10], "days": 1}
        self.data = {"cuts": [{"key": "Ann Lee", "parts": [{"rec": "r1", "start": 0.0, "end": 30.0}], "approved": False,
                               "held": {"why": "waiting for the deck: filmed off the projector", "since": start_time[:10]}}],
                     "skipped": []}
        self.state = {"talks": {"Ann Lee": {"finished": True, "steps": {}}}}
        self.redone, self.approved = [], []

    def cuts(self):
        return json.loads(json.dumps(self.data))

    def save_cuts(self, data):
        self.data = data
        with open(os.path.join(self.dir, "cuts.json"), "w", encoding="utf-8") as f:
            json.dump(data, f)

    def fname(self, key):
        return key

    def rec_path(self, rid):
        return self.clip

    def transcript_segments(self, rid):
        return [{"start": 1.0, "end": 4.0, "text": "Hello everyone"}, {"start": 12.0, "end": 15.0, "text": "next slide"}]

    def request_redo(self, key, why):
        self.redone.append(key)

    def approve(self, keys, by):
        for c in self.data["cuts"]:
            if c["key"] in keys:
                c["approved"] = True
        self.approved += keys
        return keys, {}

    def job(self, name):
        import contextlib
        return contextlib.nullcontext()


def make_clip(path):
    """30 s, 640x360: a dark room with a lit screen; the screen shows three different block patterns, 10 s each."""
    parts = []
    for boxes in (["80:60:120:40", "80:130:200:20"], ["300:60:90:150", "80:200:160:30"], ["120:90:260:60"]):
        vf = "drawbox=x=60:y=40:w=420:h=240:color=0xDDDDDD:t=fill," + ",".join(
            "drawbox=x=%s:y=%s:w=%s:h=%s:color=0x333333:t=fill" % tuple(b.split(":")) for b in boxes)
        parts.append(vf)
    srcs, graph = [], []
    for i, vf in enumerate(parts):
        srcs += ["-f", "lavfi", "-t", "10", "-i", "color=c=0x101010:s=640x360:r=5"]
        graph.append("[%d:v]%s[v%d]" % (i, vf, i))
    graph.append("".join("[v%d]" % i for i in range(len(parts))) + "concat=n=%d:v=1:a=0" % len(parts))
    r = subprocess.run([media.tool("ffmpeg"), "-hide_banner", "-loglevel", "error", "-y"] + srcs +
                       ["-filter_complex", ";".join(graph), "-pix_fmt", "yuv420p", path], capture_output=True, text=True)
    if r.returncode != 0:
        raise RuntimeError(r.stderr[-400:])


def main():
    tmp = tempfile.mkdtemp(prefix="live-factory-restore-")
    clip = os.path.join(tmp, "clip.mp4")
    make_clip(clip)
    today = datetime.date.today()
    fresh = (today - datetime.timedelta(days=3)).isoformat() + "T09:00:00+00:00"
    run = FakeRun(tmp, clip, fresh)
    run.save_cuts(run.data)

    print("prepare")
    frames = restore.watch(clip, 0, 30)
    area = restore.slide_area(frames)
    w, h = restore.LOW
    check("the slide area is the lit screen, not the whole picture",
          area[0] < 0.2 * w and area[2] < 0.85 * w and area[3] < 0.9 * h and (area[2] - area[0]) > 0.2 * w, area)
    states = restore.slide_states(frames, area)
    check("three slides -> three states", len(states) == 3, states)
    check("changes near 10 s and 20 s", len(states) == 3 and abs(states[1][0] - 10) <= 1.5 and abs(states[2][0] - 20) <= 1.5, states)
    thin = np.full((40, 90, 160), 200, np.float32)           # a line of thin text replaced: a few cells change
    thin[20:, 30:34, 40:100] = 150
    check("a thin line of text changing is a slide change", len(restore.slide_states(thin.astype(np.uint8), (0, 0, 160, 90))) == 2)
    rec = restore.prepare(run, "Ann Lee")
    base = restore.folder(run, "Ann Lee")
    check("a frame per state on disk", len(rec["states"]) == 3 and all(os.path.exists(os.path.join(base, s["frame"])) for s in rec["states"]))
    brief = open(os.path.join(base, "restore_brief.md"), encoding="utf-8").read()
    check("the brief lists the states and the words spoken", "State 3" in brief and "Hello everyone" in brief)
    check("prepared, nothing proposed yet", restore.stage(run, "Ann Lee") == "prepared" and
          "to be read" in (restore.proposal(run, run.data["cuts"][0]) or ""))
    check("the clip was only read", os.path.getsize(clip) > 0 and not any(f.endswith(".tmp") for f in os.listdir(tmp)))

    print("build")
    deck = {"theme": {"bg": "#ffffff"}, "pages": [
        {"from": [1], "layout": "title", "title": "Budgets Beat Alerts", "subtitle": "Ann Lee"},
        {"from": [2], "title": "Why", "title_side": "left", "body": [{"bullets": ["One **bold** thing", {"text": "Two", "sub": ["a", "b"]}]}]},
        {"from": [3], "title": "Numbers", "columns": [[{"bars": {"items": [{"label": "a", "value": 100}, {"label": "b", "value": 50, "text": "50%"}]}}],
                                                      [{"cards": [{"heading": "Card", "text": "text"}]}, {"steps": ["A", "B"]},
                                                       {"table": {"head": ["x", "y"], "rows": [["1", "2"]]}}, {"code": "port: 80"},
                                                       {"image": {"state": 3, "crop": [0.1, 0.1, 0.9, 0.9]}}]], "unread": ["small print"]}]}
    with open(os.path.join(base, "deck.json"), "w", encoding="utf-8") as f:
        json.dump(deck, f)
    page = restore.deck_html(deck, {})
    check("no restoration label is drawn on the pages", "restored with AI" not in page and page.count("<section") == 3)
    check("text is escaped", "&lt;" in restore._inline("<b>"))
    check("marks follow the states", restore.marks(run, "Ann Lee") == [{"at": rec["states"][0]["t0"], "page": 1},
                                                                         {"at": rec["states"][1]["t0"], "page": 2},
                                                                         {"at": rec["states"][2]["t0"], "page": 3}], restore.marks(run, "Ann Lee"))
    if restore.find_chrome() and not restore.picture.available():
        pdf, notes = restore.build(run, "Ann Lee")
        check("the PDF has the deck's pages", os.path.exists(pdf) and notes[0].startswith("3 page(s)"), notes)
        check("the unread list is counted", any("could not be read" in n for n in notes), notes)
        check("built -> proposed from a date (3 days after the event)",
              "proposed as last resort from" in restore.proposal(run, run.data["cuts"][0]))
    else:
        print("  skip the PDF (no Chrome or no pypdfium2 here)")
        with open(restore.pdf_path(run, "Ann Lee"), "wb") as f:
            f.write(b"%PDF-1.4 stand-in")

    print("propose")
    cut = run.data["cuts"][0]
    day = restore.due(run, cut)
    check("due a month after the event", day == today - datetime.timedelta(days=3) + datetime.timedelta(days=restore.LAST_RESORT_DAYS), day)
    check("before the day: proposed from the date", ("from %s" % day.isoformat()) in restore.proposal(run, cut))
    check("after the day: proposed", "say the word" in restore.proposal(run, cut, today=day + datetime.timedelta(days=1)))
    old = dict(cut, held={"why": "waiting for the deck", "since": today.isoformat()})
    run.ev["date"] = (today - datetime.timedelta(days=200)).isoformat()
    check("an old event still gives the speaker a week from the ask",
          restore.due(run, old) == today + datetime.timedelta(days=restore.ASK_DAYS), restore.due(run, old))
    rows = {(r["kind"], r["talk"]): r for r in waiting.items(run)}
    check("waiting shows the proposal on the held talk", "restored deck" in rows[("held", "Ann Lee")]["next"], rows[("held", "Ann Lee")])
    check("nothing is ready for the catch-up to ship by itself", waiting.ready_decks(run, copy=False) == [])

    print("serve")
    restore._save(os.path.join(base, "preview.json"), {"shown": 0.8})
    lines = restore.serve(run, "Ann Lee")
    cut = run.data["cuts"][0]
    check("the cut takes the restored deck", cut.get("deck") == "restored/Ann Lee.pdf" and cut.get("deck_restored") is True and
          cut.get("deck_match") == "loose", cut)
    check("the hold is cleared and the talk approved", "held" not in cut and cut.get("approved") and run.approved == ["Ann Lee"], lines)
    check("a backup of cuts.json was kept", any(f.startswith("cuts.before-restored-") for f in os.listdir(tmp)))
    title, desc = youtube.block({"title": "T", "brand_name": "B", "brand": "b", "event_url": "", "site_url": "", "cfp_url": "",
                                 "channel_url": ""}, {"youtube": {"title_max": 100, "description": ["{event}"]}},
                                {"name": "Ann Lee", "title": "Budgets", "page": "x"}, [{"at": "00:00", "title": "Intro"}],
                                None, [restore.DESCRIPTION_LINE])
    check("the description says the slides were restored, above the chapters",
          restore.DESCRIPTION_LINE in desc and desc.index(restore.DESCRIPTION_LINE) < desc.index("Chapters"), desc)

    run.data["cuts"][0].pop("deck_match")
    run.data["cuts"][0]["held"] = {"why": "waiting for the deck", "since": fresh[:10]}
    run.data["cuts"][0]["approved"] = False
    restore._save(os.path.join(base, "preview.json"), {"shown": 0.1})
    restore.serve(run, "Ann Lee")
    cut = run.data["cuts"][0]
    check("a picture that matches too little -> pages timed by the slide changes", cut.get("picture") == "deck" and len(cut.get("slides") or []) == 3, cut)

    print("the real deck arrives")
    check("no replace suggestion without a real deck", not any(r["kind"] == "replace" for r in waiting.items(run)))
    try:
        restore.replace(run, "Ann Lee")
        check("replace refuses without a real deck", False)
    except ValueError:
        check("replace refuses without a real deck", True)
    os.makedirs(os.path.join(tmp, "decks"), exist_ok=True)
    with open(os.path.join(tmp, "decks", "Ann Lee.pdf"), "wb") as f:
        f.write(b"%PDF-1.4 the real one")
    rep = [r for r in waiting.items(run) if r["kind"] == "replace"]
    check("waiting suggests replacing the video", len(rep) == 1 and "--replace" in rep[0]["next"], rep)
    before = len(run.redone)
    restore.replace(run, "Ann Lee")
    cut = run.data["cuts"][0]
    check("the cut is back to the normal way", not any(k in cut for k in ("deck", "deck_restored", "slides", "picture", "deck_match")) and
          cut.get("deck_restored_was"), cut)
    check("the talk is flagged for a redo and approved", len(run.redone) == before + 1 and cut.get("approved"))
    check("the suggestion is gone", not any(r["kind"] == "replace" for r in waiting.items(run)))
    try:
        restore.serve(run, "Ann Lee")
        check("serve refuses once the real deck is in", False)
    except ValueError:
        check("serve refuses once the real deck is in", True)

    print("the old public video")
    calls = []

    class Resp:
        def __init__(self, code, body):
            self.status_code, self._b, self.text = code, body, json.dumps(body)

        def json(self):
            return self._b

    yt = ytupload.YouTube.__new__(ytupload.YouTube)

    def call(method, url, **kw):
        calls.append((method, kw))
        if method == "GET":
            return Resp(200, {"items": [{"id": "old1", "status": {"privacyStatus": "public"},
                                         "snippet": {"title": "Budgets | Ann Lee | T", "description": "T - June 1", "categoryId": "28",
                                                     "tags": ["sre"]}}]})
        return Resp(200, {})
    yt.call = call
    ok, _ = yt.retire("old1", "A better version of this talk, with the speaker's own slides: https://youtu.be/new1")
    put = next((kw for m, kw in calls if m == "PUT"), {})
    body = put.get("json") or {}
    check("the old video goes unlisted, not deleted", ok and body.get("status", {}).get("privacyStatus") == "unlisted" and
          not any(m == "DELETE" for m, _ in calls), body)
    check("its description starts with the pointer and keeps the rest",
          body.get("snippet", {}).get("description", "").startswith("A better version") and "T - June 1" in body["snippet"]["description"])
    check("title, category and tags are kept", body.get("snippet", {}).get("title") == "Budgets | Ann Lee | T" and
          body["snippet"].get("categoryId") == "28" and body["snippet"].get("tags") == ["sre"])

    print("the catch-up's list")
    run2 = FakeRun(tempfile.mkdtemp(prefix="live-factory-restore2-"), clip, (today - datetime.timedelta(days=5)).isoformat() + "T09:00:00+00:00")
    check("a five-day-old event: nothing prepared yet", restore.to_prepare(run2) == [])
    run2.ev["date"] = (today - datetime.timedelta(days=restore.PREPARE_DAYS)).isoformat()
    check("three weeks on: the held talk is prepared", restore.to_prepare(run2) == ["Ann Lee"])
    run2.data["cuts"][0]["held"] = {"why": "the speaker asked us to wait", "since": "2026-01-01"}
    check("a talk held for another reason is left alone", restore.to_prepare(run2) == [])

    print("\n%s" % ("ALL OK" if not FAILS else "FAILED: " + "; ".join(FAILS)))
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
