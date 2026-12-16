"""Restored decks: the last resort for a talk whose deck never came (Marek, 2026-12-15).

"How feasible is it to recreate decks in a simpler version, based on the video, if we have the video but the deck is
missing, say, 1 month after the event? We could then add a sticker saying 'deck restored with AI'" - then: "add to
factory as last resort - make the factory prepare these as needed, to be then proposed to get served after one month
elapses" and "suggest replacing the truncated video properly if the actual decks make it into the dump".

A talk held with "waiting for the deck" (slides filmed off a projector, unreadable) goes through five steps:

  1. prepare  (the factory, local, free; the catch-up does it by itself once the event is PREPARE_DAYS old)
       the slide area of the picture is found, every slide change in it, and one sharp frame per slide state is
       written to <work>/restored/<talk>/frames/ with restore_brief.md (the frames, their times, the words spoken).
  2. read     (Claude) the frames are read into <work>/restored/<talk>/deck.json - only what can be read; what
       cannot goes into the page's "unread" list and is left out, never guessed.
  3. build    deck.json -> HTML pages in one plain house layout -> <work>/restored/<talk>.pdf (one headless Chrome
       print), no label on the pages, then the picture pass against it: restored/<talk>/before-after.jpg.
       The PDF is NOT in decks/ and not on the site: nothing picks it up by itself.
  4. propose  `waiting` shows it - "proposed as last resort" once the event ended LAST_RESORT_DAYS ago and the
       speaker was asked ASK_DAYS ago; before that "proposed from <date>". Nothing ships.
  5. serve    on the person's word: the cut gets the restored deck, the hold is cleared, the talk ships. The video's
       description says nothing about it (Marek 2026-12-16).

A real deck always wins. Before `serve` the catch-up ships the talk with it as for any held talk. After `serve`,
`waiting` suggests replacing the video (`restore <event> "<talk>" --replace`): redo with the speaker's own deck; a
never-public old video is deleted, a public one is kept unlisted with a pointer to the new one (ytupload.py).

deck.json (written by Claude; every field but "pages" optional):
  {"theme": {"bg": "#ffffff", "fg": "#222222", "accent": "#c8102e", "muted": "#666666"},
   "pages": [{"from": [3, 4],                      the slide states (restore_brief.md) this page stands for
              "layout": "content" | "title" | "statement" | "picture" (one {"image"} block, full page),
              "bg" / "fg" / "accent": overrides for this page,
              "kicker": "PROMISE 1", "title": "...", "subtitle": "...", "title_side": "top" | "left" | "right",
              "body": [block, ...]  and/or  "columns": [[block, ...], ...] (body first, full width),
              "footer": "...", "unread": ["small print bottom left"]}]}
  blocks: {"bullets": ["text", {"text": "...", "sub": ["..."]}]}   {"text": "..."}   {"heading": "..."}
          {"cards": [{"heading", "text", "bullets", "fill"}]}       {"steps": ["A", "B", "C"]} (boxes with arrows)
          {"bars": {"title": "...", "items": [{"label", "value", "text"}], "max": 100}}
          {"table": {"head": [...], "rows": [[...]]}}   {"code": "..."}   {"quote": "...", "by": "..."}
          {"image": {"state": 7, "crop": [x0, y0, x1, y1], "caption": "..."}}  a piece of the real frame (0..1)
          {"image": {"state": 7, "crop": [...], "file": "img-ai/3.jpg", "caption": "Picture restored with AI"}}
                                              the same piece redrawn by an image model from that crop, kept faithful
  inline: **bold**, ==accent colour==, ~~crossed out~~, a line break (\\n) is kept.
"""
import datetime
import html
import json
import os
import re
import subprocess
import tempfile

import numpy as np

from . import media, picture

# Marek 2026-12-15, after seeing the trial: "drop the pills marking restoration - just ship without". Nothing is
# drawn on the pages (no sticker, no picture captions); and nothing under the video says it either (2026-12-16).
STICKER = ""
DESCRIPTION_LINE = ""   # nothing under the video says the slides were restored (Marek 2026-12-16: "I want this gone everywhere")
PREPARE_DAYS = 21          # the catch-up prepares the frames once the event is this old
LAST_RESORT_DAYS = 30      # proposed no sooner than this after the event ...
ASK_DAYS = 7               # ... and this long after the speaker was asked (the hold's "since")
LOW = (480, 270)           # the size the picture is watched at
MIN_STATE = 3.0            # seconds a slide has to stay to count
PAGE = (1280, 720)


# ---- where things are ------------------------------------------------------------------------------------------------
def _fname(run, key):
    f = getattr(run, "fname", None)
    return f(key) if f else re.sub(r'[\\/:*?"<>|]+', "", key).strip()


def folder(run, key):
    return os.path.join(run.dir, "restored", _fname(run, key))


def pdf_path(run, key):
    return os.path.join(run.dir, "restored", _fname(run, key) + ".pdf")


def _load(path):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return None


def _save(path, data):
    media.safe_target(path)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=1, ensure_ascii=False)
    os.replace(tmp, path)


def _secs(v):
    if isinstance(v, (int, float)):
        return float(v)
    n = 0.0
    for x in str(v).split(":"):
        n = n * 60 + float(x)
    return n


def _stamp(t):
    t = int(round(t))
    return "%d:%02d:%02d" % (t // 3600, t // 60 % 60, t % 60)


def spans(cut):
    """The talk's stretches of recording, at its sharp ends when they are known: [{"rec", "start", "end"}]."""
    out = [{"rec": p["rec"], "start": _secs(p["start"]), "end": _secs(p["end"])} for p in cut.get("parts") or []]
    ends = cut.get("ends") or {}
    if out and ends.get("start") is not None:
        out[0]["start"] = _secs(ends["start"])
    if out and ends.get("end") is not None:
        out[-1]["end"] = _secs(ends["end"])
    return [p for p in out if p["end"] - p["start"] > 1]


def held_for_deck(cut):
    h = cut.get("held")
    return bool(h) and not cut.get("approved") and "deck" in json.dumps(h).lower()


# ---- 1. prepare: the slide area, the slide changes, one frame per slide -------------------------------------------
def watch(src, start, end, every=1.0):
    """The stretch as small grey frames, one every `every` seconds: uint8 (n, h, w)."""
    w, h = LOW
    r = subprocess.run([media.tool("ffmpeg"), "-hide_banner", "-loglevel", "error", "-ss", "%.3f" % start,
                        "-t", "%.3f" % (end - start), "-i", src, "-an",
                        "-vf", "fps=%g,scale=%d:%d,format=gray" % (1.0 / every, w, h), "-f", "rawvideo", "-"],
                       capture_output=True)
    if r.returncode != 0:
        raise RuntimeError("reading %s failed: %s" % (os.path.basename(src), r.stderr.decode("utf-8", "replace")[-200:]))
    n = len(r.stdout) // (w * h)
    return np.frombuffer(r.stdout[:n * w * h], np.uint8).reshape(n, h, w)


def slide_area(frames):
    """(x0, y0, x1, y1) in LOW pixels of the part of the picture where slides change, or the whole picture. The
    slides are where the picture changes as a block from one minute to the next; a speaker moving about changes a
    small, different place every time."""
    import cv2
    w, h = LOW
    if len(frames) < 8:
        return (0, 0, w, h)
    step = max(1, len(frames) // 40)
    pick = frames[::step].astype(np.float32)
    energy = np.mean(np.abs(pick[1:] - pick[:-1]), axis=0)
    top = float(np.percentile(energy, 97))
    if top < 3.0:
        return (0, 0, w, h)
    mask = (energy > 0.35 * top).astype(np.uint8)
    mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, np.ones((9, 9), np.uint8))
    n, _, stats, _ = cv2.connectedComponentsWithStats(mask, 8)
    best = max(range(1, n), key=lambda i: stats[i, cv2.CC_STAT_AREA], default=None)
    if best is None or stats[best, cv2.CC_STAT_AREA] < 0.03 * w * h:
        return (0, 0, w, h)
    x, y, bw, bh = (int(stats[best, k]) for k in (cv2.CC_STAT_LEFT, cv2.CC_STAT_TOP, cv2.CC_STAT_WIDTH, cv2.CC_STAT_HEIGHT))
    mx, my = max(2, bw // 25), max(2, bh // 25)
    return (max(0, x - mx), max(0, y - my), min(w, x + bw + mx), min(h, y + bh + my))


def _jump(a, b, grid=(16, 9)):
    """How much two looks of the slide area differ, heard where it differs most: the mean of the most changed sixth
    of a 16x9 grid of cells. A line of thin grey text replaced by another moves a few cells a lot and the average of
    the whole area hardly at all (Hyderabad Q2: eleven minutes of text slides read as one slide)."""
    d = np.abs(a - b)
    gy, gx = grid[1], grid[0]
    h, w = d.shape
    cells = d[:h // gy * gy, :w // gx * gx].reshape(gy, h // gy, gx, w // gx).mean(axis=(1, 3)).ravel()
    k = max(1, len(cells) // 6)
    return float(np.mean(np.sort(cells)[-k:]))


def slide_states(frames, area, every=1.0):
    """The stretches during which one slide stays up: [(t0, t1)] in seconds from the first frame. A change is a jump
    of the slide area from one frame to the next (_jump); a state shorter than MIN_STATE (a flick through, a
    transition) is dropped, and a state that looks like the one before it (someone walked past) is joined to it."""
    import cv2
    x0, y0, x1, y1 = area
    f = np.stack([cv2.GaussianBlur(x, (0, 0), 1.2) for x in frames[:, y0:y1, x0:x1].astype(np.float32)]) if len(frames) else frames
    if len(f) < 2:
        return [(0.0, len(f) * every)] if len(f) else []
    d = np.array([_jump(f[i + 1], f[i]) for i in range(len(f) - 1)])
    # 2.5x the frame-to-frame noise: a slide replaced by one of the same layout jumps little (Hyderabad Q2: 3.5
    # against a noise of 1.3); what this lets through by mistake is joined again below, where two settled looks are
    # compared and the noise has averaged out
    thr = max(1.6, 2.5 * float(np.median(d)))
    cuts = [0] + [i + 1 for i in range(len(d)) if d[i] > thr] + [len(f)]
    # a piece shorter than MIN_STATE (a flick through, a fade, someone crossing the beam) is no state of its own;
    # the page before it stays up over it (joining such pieces made 98 states of 50, Hyderabad Q2)
    raw = [(a, b) for a, b in zip(cuts, cuts[1:]) if (b - a) * every >= MIN_STATE]
    out, faces = [], []
    for a, b in raw:
        face = np.median(f[a + (b - a) // 3:b], axis=0)       # the settled look: builds are in, fades are over
        if faces and _jump(face, faces[-1]) < 0.6 * thr:
            out[-1] = (out[-1][0], b)
            faces[-1] = face
        else:
            out.append((a, b))
            faces.append(face)
    return [(a * every, b * every) for a, b in out]


def _frame(src, t, dst, crop=None, width=None):
    """One sharp frame of the recording at t, optionally a piece of it (source pixels) and scaled."""
    media.safe_target(dst)
    vf = []
    if crop:
        vf.append("crop=%d:%d:%d:%d" % (crop[2] - crop[0], crop[3] - crop[1], crop[0], crop[1]))
    if width:
        vf.append("scale=%d:-2:flags=lanczos" % width)
    cmd = [media.tool("ffmpeg"), "-hide_banner", "-loglevel", "error", "-y", "-ss", "%.3f" % t, "-i", src, "-frames:v", "1"]
    if vf:
        cmd += ["-vf", ",".join(vf)]
    r = subprocess.run(cmd + ["-q:v", "2", dst], capture_output=True)
    if r.returncode != 0 or not os.path.exists(dst):
        raise RuntimeError("frame at %s failed: %s" % (_stamp(t), r.stderr.decode("utf-8", "replace")[-200:]))
    return dst


def prepare(run, key, force=False, on_progress=None):
    """Step 1 for one talk. Returns the states record ({"states": [...]}); cached while the cut stays the same."""
    cut = next((c for c in run.cuts()["cuts"] if c["key"] == key), None)
    if not cut:
        raise ValueError("no cut for %r" % key)
    parts = spans(cut)
    out = folder(run, key)
    sig = json.dumps([[p["rec"], round(p["start"], 1), round(p["end"], 1)] for p in parts])
    old = _load(os.path.join(out, "states.json"))
    if old and old.get("sig") == sig and not force and all(
            os.path.exists(os.path.join(out, s["frame"])) for s in old.get("states") or []):
        return old
    if os.path.isdir(os.path.join(out, "frames")):       # an earlier look: set aside (never deleted), no stale frames
        os.replace(os.path.join(out, "frames"), media.safe_target(
            os.path.join(out, "frames.before-%s" % datetime.datetime.now().strftime("%Y%m%d-%H%M%S"))))
    os.makedirs(os.path.join(out, "frames", "full"), exist_ok=True)
    states, areas = [], []
    for i, p in enumerate(parts):
        src = run.rec_path(p["rec"])
        if on_progress:
            on_progress("%s: watching part %d of %d" % (key, i + 1, len(parts)))
        frames = watch(src, p["start"], p["end"])
        area = slide_area(frames)
        info = media.probe(src)
        sw, sh = int(info.get("width") or 1920), int(info.get("height") or 1080)
        kx, ky = sw / LOW[0], sh / LOW[1]
        crop = [int(area[0] * kx) // 2 * 2, int(area[1] * ky) // 2 * 2, int(area[2] * kx) // 2 * 2, int(area[3] * ky) // 2 * 2]
        areas.append({"part": i, "rec": p["rec"], "crop": crop, "size": [sw, sh]})
        for a, b in slide_states(frames, area):
            n = len(states) + 1
            t0, t1 = p["start"] + a, p["start"] + b
            # well into the state, so build steps are in, and well before its end: the last seconds may already be
            # the next slide coming in (Hyderabad Q2: a slide flicked past for 2 s was photographed for the one before)
            at = t0 + 0.7 * (t1 - t0) if t1 - t0 <= 12 else t1 - 4.0
            name = "frames/%02d_%s.jpg" % (n, _stamp(at).replace(":", "-"))
            _frame(src, at, os.path.join(out, name), crop=crop, width=1600)
            _frame(src, at, os.path.join(out, "frames", "full", "%02d.jpg" % n))
            states.append({"n": n, "part": i, "rec": p["rec"], "t0": round(t0, 1), "t1": round(t1, 1), "at": round(at, 1),
                           "frame": name, "full": "frames/full/%02d.jpg" % n})
    rec = {"key": key, "sig": sig, "made": datetime.datetime.now().strftime("%Y-%m-%d %H:%M"), "areas": areas,
           "states": states}
    _save(os.path.join(out, "states.json"), rec)
    with open(os.path.join(out, "restore_brief.md"), "w", encoding="utf-8") as f:
        f.write(brief(run, key, rec))
    return rec


def brief(run, key, rec):
    """restore_brief.md: what Claude reads the slides from."""
    lines = ["# Restore the deck of %s" % key, "",
             "%d slide state(s) found in the recording. Read each frame and write `deck.json` next to this file" % len(rec["states"]),
             "(the format is at the top of live_factory/restore.py). Only what can be read: a word you cannot make",
             "out goes into the page's \"unread\" list and stays off the page. The words spoken are below each frame",
             "to settle a doubtful word, never to add content. Two states showing the same slide are one page.", ""]
    segs = {}
    for s in rec["states"]:
        if s["rec"] not in segs:
            segs[s["rec"]] = run.transcript_segments(s["rec"])
        said = " ".join(x["text"].strip() for x in segs[s["rec"]] if x["end"] > s["t0"] and x["start"] < s["t1"])
        lines += ["## State %d - %s to %s (%d s)" % (s["n"], _stamp(s["t0"]), _stamp(s["t1"]), s["t1"] - s["t0"]),
                  "frame: %s  (whole picture: %s)" % (s["frame"], s["full"]), "",
                  "said: " + (said[:1200] + (" ..." if len(said) > 1200 else "") if said else "(nothing)"), ""]
    return "\n".join(lines)


# ---- 3. build: deck.json -> HTML -> PDF ----------------------------------------------------------------------------
def _inline(s):
    t = html.escape(str(s))
    t = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", t)
    t = re.sub(r"~~(.+?)~~", r'<s style="text-decoration-color:#d5483c">\1</s>', t)
    return re.sub(r"==(.+?)==", r'<span class="ac">\1</span>', t).replace("\n", "<br>")


def _bullets(items):
    out = ["<ul>"]
    for it in items:
        if isinstance(it, dict):
            out.append("<li>%s%s</li>" % (_inline(it.get("text", "")), _bullets(it["sub"]) if it.get("sub") else ""))
        else:
            out.append("<li>%s</li>" % _inline(it))
    return "".join(out) + "</ul>"


def _card(c):
    style = ' style="background:%s"' % html.escape(c["fill"]) if c.get("fill") else ""
    return '<div class="card"%s>%s%s%s</div>' % (
        style, '<div class="ch">%s</div>' % _inline(c["heading"]) if c.get("heading") else "",
        '<div class="ct">%s</div>' % _inline(c["text"]) if c.get("text") else "",
        _bullets(c["bullets"]) if c.get("bullets") else "")


def _block(b, images):
    if "bullets" in b:
        return _bullets(b["bullets"])
    if "heading" in b:
        return '<div class="hd">%s</div>' % _inline(b["heading"])
    if "text" in b:
        return '<p>%s</p>' % _inline(b["text"])
    if "cards" in b:
        return '<div class="cards">%s</div>' % "".join(_card(c) for c in b["cards"])
    if "steps" in b:
        return '<div class="steps">%s</div>' % '<div class="arrow">&#8594;</div>'.join(
            '<div class="step">%s</div>' % _inline(s) for s in b["steps"])
    if "bars" in b:
        v = b["bars"]
        top = float(v.get("max") or max([float(i.get("value") or 0) for i in v.get("items", [])] + [1]))
        bars = "".join(
            '<div class="bar"><div class="bv">%s</div><div class="bf" style="height:%d%%"></div><div class="bl">%s</div></div>' % (
                _inline(i.get("text", i.get("value", ""))), max(2, round(100 * float(i.get("value") or 0) / top)),
                _inline(i.get("label", ""))) for i in v.get("items", []))
        return '<div class="chart">%s<div class="bars">%s</div></div>' % (
            '<div class="hd">%s</div>' % _inline(v["title"]) if v.get("title") else "", bars)
    if "table" in b:
        t = b["table"]
        head = "<tr>%s</tr>" % "".join("<th>%s</th>" % _inline(c) for c in t.get("head") or []) if t.get("head") else ""
        return "<table>%s%s</table>" % (head, "".join(
            "<tr>%s</tr>" % "".join("<td>%s</td>" % _inline(c) for c in row) for row in t.get("rows") or []))
    if "code" in b:
        return "<pre>%s</pre>" % html.escape(str(b["code"]))
    if "quote" in b:
        return '<blockquote>%s%s</blockquote>' % (_inline(b["quote"]), '<div class="by">%s</div>' % _inline(b["by"]) if b.get("by") else "")
    if "image" in b:
        im = b["image"]
        src = images.get(json.dumps(im, sort_keys=True))
        if not src:
            return ""
        return '<figure><img src="%s">%s</figure>' % (
            html.escape(src), '<figcaption>%s</figcaption>' % _inline(im["caption"]) if im.get("caption") and STICKER else "")
    return ""


CSS = """
@page { size: %(w)dpx %(h)dpx; margin: 0 }
* { box-sizing: border-box }
html, body { margin: 0; padding: 0 }
body { font-family: -apple-system, "Segoe UI", "Helvetica Neue", Arial, sans-serif; -webkit-print-color-adjust: exact;
       print-color-adjust: exact }
.page { width: %(w)dpx; height: %(h)dpx; position: relative; overflow: hidden; page-break-after: always;
        padding: 56px 72px 64px; display: flex; flex-direction: column }
.page:last-child { page-break-after: auto }
.kicker { font-size: 17px; letter-spacing: .12em; text-transform: uppercase; opacity: .65; margin-bottom: 10px }
h1 { font-size: 52px; line-height: 1.12; margin: 0 0 8px; font-weight: 650 }
.sub { font-size: 24px; opacity: .75; margin-bottom: 8px }
.fit { flex: 1; min-height: 0; font-size: 36px; line-height: 1.3; display: flex; flex-direction: column;
       justify-content: center; margin-top: 18px }
.cols { display: flex; gap: 44px; align-items: stretch }
.cols > div { flex: 1; min-width: 0; display: flex; flex-direction: column; justify-content: center }
.side { flex-direction: row; align-items: center; gap: 56px }
.side .head { flex: 0 0 40%%; } .side .fit { margin-top: 0 }
.side.right .head { order: 2 }
ul { margin: .25em 0; padding-left: 1.15em } li { margin: .32em 0 } li ul { font-size: .86em; opacity: .9 }
p { margin: .4em 0 } .hd { font-weight: 650; font-size: .92em; letter-spacing: .02em; margin: .5em 0 .2em }
.ac { color: var(--ac) } b { font-weight: 650 }
.cards { display: flex; gap: 20px; align-items: stretch } .card { flex: 1; min-width: 0; border-radius: 14px;
  padding: 18px 20px; background: var(--soft); font-size: .8em }
.card .ch { font-weight: 650; margin-bottom: .35em } .card ul { padding-left: 1em }
.steps { display: flex; align-items: center; gap: 12px; font-size: .78em } .step { flex: 1; min-width: 0; text-align: center;
  border-radius: 12px; padding: 16px 10px; background: var(--ac); color: var(--on) ; font-weight: 600 }
.arrow { color: var(--ac); font-size: 1.5em; flex: 0 0 auto }
.chart { font-size: .72em } .bars { display: flex; align-items: flex-end; gap: 26px; height: 250px; padding-top: 30px }
.bar { flex: 1; height: 100%%; display: flex; flex-direction: column; justify-content: flex-end; align-items: center; max-width: 130px }
.bf { width: 62%%; background: var(--ac); border-radius: 6px 6px 0 0 } .bv { font-weight: 650; margin-bottom: 4px }
.bl { margin-top: 6px; text-align: center; opacity: .8; font-size: .9em }
table { border-collapse: collapse; width: 100%%; font-size: .74em } th, td { text-align: left; padding: 9px 14px;
  border-bottom: 1px solid var(--line) } th { font-weight: 650 }
pre { font: 18px/1.4 ui-monospace, Menlo, Consolas, monospace; background: var(--soft); border-radius: 12px; padding: 18px 22px;
  white-space: pre-wrap; margin: .4em 0 }
blockquote { margin: 0; font-size: 1.25em; line-height: 1.3 } .by { font-size: .62em; opacity: .7; margin-top: .7em }
figure { margin: 0; text-align: center } figure img { max-width: 100%%; max-height: 430px; border-radius: 10px }
figcaption { font-size: 15px; opacity: .6; margin-top: 6px }
.title h1, .statement h1 { font-size: 64px } .title, .statement { justify-content: center }
.title .sub { font-size: 30px; margin-top: 10px } .statement h1 { font-weight: 600; line-height: 1.18 }
.statement { text-align: center; align-items: center } .statement h1 { font-size: 72px } .statement .sub { font-size: 30px; margin-top: 14px }
.picture { padding: 0; justify-content: center; align-items: center }
.picture .fit { margin: 0; width: 100%%; height: 100%%; align-items: center } .picture figure img { max-height: 100%%; max-width: 100%%; height: %(h)dpx; object-fit: contain; border-radius: 0 }
.picture figure { height: 100%%; display: flex; flex-direction: column; justify-content: center }
.picture figcaption { position: absolute; left: 22px; bottom: 18px; margin: 0; padding: 5px 12px 6px; border-radius: 999px; background: rgba(0,0,0,.62); color: #fff; opacity: 1; font-size: 14px }
.footer { position: absolute; left: 72px; bottom: 22px; font-size: 15px; opacity: .55 }
.sticker { position: absolute; right: 22px; bottom: 18px; font-size: 14px; padding: 5px 12px 6px; border-radius: 999px;
  background: rgba(0,0,0,.62); color: #fff; letter-spacing: .01em }
"""

FIT_JS = """
document.querySelectorAll('.page').forEach(function (p) {
  var f = p.querySelector('.fit'); if (!f) return;
  var s = 36;
  while (s > 12 && (f.scrollHeight > f.clientHeight + 1 || f.scrollWidth > f.clientWidth + 1)) { s -= 1; f.style.fontSize = s + 'px'; }
});
"""


def _lum(colour):
    m = re.match(r"^#?([0-9a-f]{6})$", str(colour).strip(), re.I)
    if not m:
        return 1.0
    r, g, b = (int(m.group(1)[i:i + 2], 16) / 255 for i in (0, 2, 4))
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def page_html(page, theme, images):
    bg = page.get("bg") or theme.get("bg") or "#ffffff"
    dark = _lum(bg) < 0.45
    fg = page.get("fg") or theme.get("fg") or ("#f4f4f4" if dark else "#1e1e1e")
    ac = page.get("accent") or theme.get("accent") or ("#7cc4ff" if dark else "#1a5fd0")
    style = "background:%s;color:%s;--ac:%s;--on:%s;--soft:%s;--line:%s" % (
        html.escape(bg), html.escape(fg), html.escape(ac), "#ffffff" if _lum(ac) < 0.6 else "#111111",
        "rgba(255,255,255,.09)" if dark else "rgba(0,0,0,.055)", "rgba(255,255,255,.2)" if dark else "rgba(0,0,0,.14)")
    layout = page.get("layout") or "content"
    head = "".join([
        '<div class="kicker">%s</div>' % _inline(page["kicker"]) if page.get("kicker") else "",
        "<h1>%s</h1>" % _inline(page["title"]) if page.get("title") else "",
        '<div class="sub">%s</div>' % _inline(page["subtitle"]) if page.get("subtitle") else ""])
    if page.get("columns"):
        body = "".join(_block(b, images) for b in page.get("body") or []) + '<div class="cols">%s</div>' % "".join(
            "<div>%s</div>" % "".join(_block(b, images) for b in col) for col in page["columns"])
    else:
        body = "".join(_block(b, images) for b in page.get("body") or [])
    side = page.get("title_side") or "top"
    cls = "page " + (layout if layout in ("title", "statement", "picture") else "content")
    if side in ("left", "right") and body and layout == "content":
        cls += " side " + side
        inner = '<div class="head">%s</div><div class="fit">%s</div>' % (head, body)
    else:
        inner = head + ('<div class="fit">%s</div>' % body if body else "")
    foot = '<div class="footer">%s</div>' % _inline(page["footer"]) if page.get("footer") else ""
    return '<section class="%s" style="%s">%s%s%s</section>' % (cls, style, inner, foot, '<div class="sticker">%s</div>' % STICKER if STICKER else "")


def deck_html(deck, images):
    theme = deck.get("theme") or {}
    return "<!DOCTYPE html><html><head><meta charset=\"utf-8\"><title>%s</title><style>%s</style></head><body>%s<script>%s</script></body></html>" % (
        html.escape(deck.get("talk") or "Restored deck"), CSS % {"w": PAGE[0], "h": PAGE[1]},
        "".join(page_html(p, theme, images) for p in deck.get("pages") or []), FIT_JS)


def find_chrome():
    for p in [os.environ.get("CHROME"), "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
              r"C:\Program Files\Google\Chrome\Application\chrome.exe",
              r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
              r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
              "/usr/bin/google-chrome", "/usr/bin/chromium", "/usr/bin/chromium-browser"]:
        if p and os.path.exists(p):
            return p
    return None


def print_pdf(html_path, dst):
    """One headless Chrome print on a profile of its own (never the person's Chrome)."""
    chrome = find_chrome()
    if not chrome:
        raise RuntimeError("Chrome not found - set CHROME to a Chrome or Edge binary")
    media.safe_target(dst)
    with tempfile.TemporaryDirectory(prefix="restore-chrome-") as prof:
        r = subprocess.run([chrome, "--headless=new", "--disable-gpu", "--no-first-run", "--user-data-dir=" + prof,
                            "--no-pdf-header-footer", "--virtual-time-budget=4000", "--print-to-pdf=" + dst,
                            "file://" + ("/" if not html_path.startswith("/") else "") + html_path.replace("\\", "/")],
                           capture_output=True, timeout=180)
    if not os.path.exists(dst) or os.path.getsize(dst) < 1000:
        raise RuntimeError("Chrome did not write the PDF: %s" % r.stderr.decode("utf-8", "replace")[-300:])
    return dst


def _images(run, key, deck):
    """The pieces of real frames a deck uses ({"image": {"state", "crop"}}), cut out and evened: {block json: path}."""
    out, base = {}, folder(run, key)
    states = {s["n"]: s for s in (_load(os.path.join(base, "states.json")) or {}).get("states") or []}

    def walk(blocks):
        for b in blocks or []:
            if isinstance(b, dict) and "image" in b:
                im = b["image"]
                if im.get("file"):                        # a picture restored with an image model from the real crop
                    f = os.path.join(base, im["file"])    # (Marek 2026-12-15); kept beside the deck, under img-ai/
                    if os.path.exists(f):
                        out[json.dumps(im, sort_keys=True)] = "file://" + f.replace("\\", "/")
                        continue
                st = states.get(int(im.get("state") or 0))
                if not st:
                    continue
                src = os.path.join(base, st["frame"])
                x0, y0, x1, y1 = (float(v) for v in (im.get("crop") or [0, 0, 1, 1]))
                k = json.dumps(im, sort_keys=True)
                dst = os.path.join(base, "img", "%02d_%d.png" % (st["n"], len(out) + 1))
                os.makedirs(os.path.dirname(dst), exist_ok=True)
                vf = "crop=iw*%.4f:ih*%.4f:iw*%.4f:ih*%.4f,normalize=smoothing=0:strength=0.6" % (x1 - x0, y1 - y0, x0, y0)
                r = subprocess.run([media.tool("ffmpeg"), "-hide_banner", "-loglevel", "error", "-y", "-i", src, "-vf", vf,
                                    "-frames:v", "1", media.safe_target(dst)], capture_output=True)
                if r.returncode == 0 and os.path.exists(dst):
                    out[k] = "file://" + dst.replace("\\", "/")
    for p in deck.get("pages") or []:
        walk(p.get("body"))
        for col in p.get("columns") or []:
            walk(col)
    return out


def build(run, key):
    """Step 3: <work>/restored/<talk>/deck.json -> <work>/restored/<talk>.pdf. Returns (pdf path, notes)."""
    base = folder(run, key)
    deck = _load(os.path.join(base, "deck.json"))
    if not deck or not deck.get("pages"):
        raise ValueError("%s has no deck.json yet (%s) - read the frames first" % (key, os.path.join(base, "deck.json")))
    deck.setdefault("talk", key)
    page = os.path.join(base, "deck.html")
    with open(media.safe_target(page), "w", encoding="utf-8") as f:
        f.write(deck_html(deck, _images(run, key, deck)))
    dst = print_pdf(page, pdf_path(run, key))
    texts = [t[2] for t in picture.deck_text(dst)]
    notes = ["%d page(s): %s" % (len(texts), dst)]
    if len(texts) != len(deck["pages"]):
        raise RuntimeError("the PDF has %d pages, deck.json %d - a page overflowed" % (len(texts), len(deck["pages"])))
    if STICKER:
        bare = [i + 1 for i, t in enumerate(texts) if STICKER.lower() not in re.sub(r"\s+", " ", t or "").lower()]
        if bare:
            raise RuntimeError("page(s) %s carry no sticker" % bare)
    def personal(t):                                  # an address at company.com / example.com on a slide is a sample
        mails = [m for m in re.findall(r"[\w.+-]+@([\w-]+(?:\.[\w-]+)+)", t or "")
                 if m.lower() not in ("company.com", "example.com", "example.org", "acme.com")]
        return bool(mails) or bool(re.search(r"\+?\d[\d ().-]{8,}\d", t or ""))
    private = [i + 1 for i, t in enumerate(texts) if personal(t)]
    if private:
        notes.append("page(s) %s look like they carry an email or a phone number - take it out of deck.json" % private)
    unread = sum(len(p.get("unread") or []) for p in deck["pages"])
    if unread:
        notes.append("%d thing(s) could not be read and are left out (deck.json \"unread\")" % unread)
    return dst, notes


def preview(run, key, on_progress=None):
    """The picture pass against the restored deck, without touching the cut: the before/after sheet(s) in
    restored/<talk>/ and how much of the talk the pages cover. Returns {"shown", "sheets", "notes"}."""
    cut = next(c for c in run.cuts()["cuts"] if c["key"] == key)
    deck = pdf_path(run, key)
    if not os.path.exists(deck):
        raise ValueError("%s has no restored deck yet" % key)
    why = picture.available()
    if why:
        raise RuntimeError(why)
    base, sheets, shown, notes, total = folder(run, key), [], 0.0, [], 0.0
    for i, p in enumerate(spans(cut)):
        src = run.rec_path(p["rec"])
        pl = picture.plan(src, p["start"], p["end"], deck, run.cfg, on_progress, loose=True)
        dst = os.path.join(base, "before-after%s.jpg" % ("" if i == 0 else "-%d" % (i + 1)))
        picture.contact_sheet(src, pl, p["start"], p["end"], dst, deck)
        sheets.append(dst)
        d = p["end"] - p["start"]
        shown += pl.get("shown", 0.0) * d
        total += d
        notes += pl.get("notes") or []
    res = {"shown": round(shown / max(1.0, total), 3), "sheets": sheets, "notes": notes,
           "at": datetime.datetime.now().strftime("%Y-%m-%d %H:%M")}
    ms = marks(run, key)
    if res["shown"] < 0.5 and ms:                         # the way it will be served: pages timed by the slide changes
        res["by_marks"], res["marks_sheets"] = timed(run, key, ms)
    _save(os.path.join(base, "preview.json"), res)
    return res


def timed(run, key, ms=None):
    """The before/after sheet(s) of the deck placed by the slide changes: (share of the talk on pages, [sheets])."""
    cut = next(c for c in run.cuts()["cuts"] if c["key"] == key)
    deck, base = pdf_path(run, key), folder(run, key)
    ms = ms or marks(run, key)
    sheets, shown, total = [], 0.0, 0.0
    for i, p in enumerate(spans(cut)):
        pl = picture.plan_from_marks(deck, ms, p["start"], p["end"])
        dst = os.path.join(base, "before-after-timed%s.jpg" % ("" if i == 0 else "-%d" % (i + 1)))
        picture.contact_sheet(run.rec_path(p["rec"]), pl, p["start"], p["end"], dst, deck, n=16)
        sheets.append(dst)
        d = p["end"] - p["start"]
        shown += pl.get("shown", 0.0) * d
        total += d
    return round(shown / max(1.0, total), 3), sheets


def marks(run, key):
    """The cut's "slides" marks ({"at", "page"}) from the slide states and deck.json's "from" lists: the fallback when
    the washed-out picture cannot be matched to the rebuilt pages."""
    base = folder(run, key)
    states = (_load(os.path.join(base, "states.json")) or {}).get("states") or []
    deck = _load(os.path.join(base, "deck.json")) or {}
    page_of = {int(n): i + 1 for i, p in enumerate(deck.get("pages") or []) for n in p.get("from") or []}
    out, last, end = [], None, None
    for s in states:
        pg = page_of.get(s["n"], 0)                       # a state no page stands for (a demo): the recording
        # the first page covers the talk's start, unless the opening state says "video": true (set by hand: the
        # camera stays on the speaker for the first minutes, Vinay Gattu 2026-12-16) - then the recording opens
        if pg != last and (pg or out or s.get("video")):
            # a short gap before the state is the slide coming in: the page changes where the gap starts
            at = end if end is not None and 0 < s["t0"] - end <= 6 else s["t0"]
            out.append({"at": at, "page": pg})
            last = pg
        end = s["t1"]
    return out


# ---- 4. propose --------------------------------------------------------------------------------------------------
def event_end(ev):
    try:
        start = datetime.date.fromisoformat(str(ev.get("date") or ev.get("start_time") or "")[:10])
    except ValueError:
        return None
    return start + datetime.timedelta(days=max(1, int(ev.get("days") or 1)) - 1)


def due(run, cut):
    """The day a restored deck may be proposed for this held talk, or None when the event has no date."""
    end = event_end(run.ev)
    if not end:
        return None
    day = end + datetime.timedelta(days=LAST_RESORT_DAYS)
    h = cut.get("held") if isinstance(cut.get("held"), dict) else {}
    try:
        asked = datetime.date.fromisoformat(str(h.get("since") or "")[:10])
        day = max(day, asked + datetime.timedelta(days=ASK_DAYS))
    except ValueError:
        pass
    return day


def stage(run, key):
    """How far the restoring of a talk is: None, "prepared" (frames, to be read), "read" (deck.json, not built),
    "built" (the PDF is there)."""
    base = folder(run, key)
    if os.path.exists(pdf_path(run, key)):
        return "built"
    if os.path.exists(os.path.join(base, "deck.json")):
        return "read"
    if os.path.exists(os.path.join(base, "states.json")):
        return "prepared"
    return None


def proposal(run, cut, today=None):
    """The line `waiting` adds to a talk held for its deck, or None."""
    st = stage(run, cut["key"])
    if not st:
        return None
    if st == "prepared":
        return "frames for a restored deck are ready - to be read (restore_brief.md)"
    if st == "read":
        return "restored deck read, not built yet (restore --build)"
    day = due(run, cut)
    today = today or datetime.date.today()
    if day and today < day:
        return "restored deck prepared - proposed as last resort from %s" % day.isoformat()
    return "restored deck ready - proposed as last resort: say the word and it ships with it (restore --serve)"


def real_deck(run, key, fetch=False):
    """The speaker's own deck for a talk served with a restored one: a path, "origin/main:<path>" or None."""
    from . import waiting
    return waiting.find_deck(run, key, None, fetch=fetch)


# ---- 5. serve, and the way back ------------------------------------------------------------------------------------
def _backup_cuts(run, tag):
    src = os.path.join(run.dir, "cuts.json")
    dst = os.path.join(run.dir, "cuts.before-%s-%s.json" % (tag, datetime.datetime.now().strftime("%Y%m%d-%H%M%S")))
    with open(src, "rb") as a, open(media.safe_target(dst), "wb") as b:
        b.write(a.read())
    return dst


def serve(run, key, by="marek"):
    """Step 5, on the person's word: the cut takes the restored deck and is released. Returns the lines to print."""
    from . import waiting
    if not os.path.exists(pdf_path(run, key)):
        raise ValueError("%s has no restored deck (restore --build first)" % key)
    data = run.cuts()
    cut = next((c for c in data["cuts"] if c["key"] == key), None)
    if not cut:
        raise ValueError("no cut for %r" % key)
    if real_deck(run, key):
        raise ValueError("%s has the speaker's own deck now - it ships with that one, not a restored one" % key)
    _backup_cuts(run, "restored")
    pv = _load(os.path.join(folder(run, key), "preview.json")) or {}
    lines = []
    cut["deck"] = os.path.relpath(pdf_path(run, key), run.dir).replace("\\", "/")
    cut["deck_restored"] = True
    if pv.get("shown", 0) >= 0.5:
        cut["deck_match"] = "loose"
        lines.append("pages placed by what is on screen (%d%% of the talk)" % round(100 * pv["shown"]))
    else:
        ms = marks(run, key)
        if not ms:
            raise ValueError("%s: the pages match too little of the picture and deck.json has no \"from\" lists to time them" % key)
        cut["picture"], cut["slides"] = "deck", ms
        lines.append("pages placed by the slide changes found (%d changes) - the picture matched too little" % len(ms))
    run.save_cuts(data)
    if cut.get("held"):
        ok, held = waiting.release(run, [key], by)
    else:
        ok, held = run.approve([key], by)
    lines.append("served: %s ships with its restored deck on the next ship" % key if key in ok else
                 "not released: %s" % (held or {}).get(key, "?"))
    return lines


def replace(run, key, by="marek"):
    """The speaker's own deck came in after the talk shipped with a restored one: back to the normal way - the cut
    loses the restored deck, the talk is redone with the real one (ship uploads it; ytupload deals with the old video)."""
    from . import waiting
    data = run.cuts()
    cut = next((c for c in data["cuts"] if c["key"] == key), None)
    if not cut or not cut.get("deck_restored"):
        raise ValueError("%s was not served with a restored deck" % key)
    if not real_deck(run, key):
        raise ValueError("no deck from the speaker for %s yet (the deck dump, decks/ in the work folder)" % key)
    _backup_cuts(run, "replace")
    for k in ("deck", "deck_match", "slides"):
        cut.pop(k, None)
    if cut.get("picture") == "deck":
        cut.pop("picture")
    cut.pop("deck_restored")
    cut["deck_restored_was"] = datetime.datetime.now().strftime("%Y-%m-%d")
    run.save_cuts(data)
    waiting.bring_deck(run, key)
    if key in run.state.get("talks", {}):
        run.request_redo(key, "the speaker's own deck came in - cut again with it (it had a restored deck)")
    ok, held = run.approve([key], by)
    return ["replace: %s is redone with the speaker's own deck on the next ship" % key if key in ok else
            "not approved: %s" % (held or {}).get(key, "?")]


def served(run):
    """Keys of the talks that went out with a restored deck."""
    return [c["key"] for c in run.cuts().get("cuts", []) if c.get("deck_restored")]


def to_prepare(run, today=None):
    """Held-for-deck talks with nothing prepared yet, once the event is PREPARE_DAYS old (the catch-up's list)."""
    end = event_end(run.ev)
    today = today or datetime.date.today()
    if not end or (today - end).days < PREPARE_DAYS:
        return []
    return [c["key"] for c in run.cuts().get("cuts", []) if held_for_deck(c) and not stage(run, c["key"])]


# ---- the catch-up's part ---------------------------------------------------------------------------------------------
DECKDUMP_AFTER_DAYS = 14   # the brand repos' scheduled Deck dump job stops looking this long after an event


def ask_deckdump(run, dry=False):
    """Start the brand repo's Deck dump job for this one event (`gh workflow run deckdump.yml -f event=<folder>`), at
    most once a day: after DECKDUMP_AFTER_DAYS the scheduled job no longer ships an old event's decks to the repo
    (Hyderabad Q2, 2026-12-14: a deck sat in the Drive folder until the job was started by hand). Returns a line or
    None. Needs the gh CLI signed in; without it, nothing happens."""
    import shutil
    from . import waiting
    end = event_end(run.ev)
    today = datetime.date.today()
    if not end or (today - end).days <= DECKDUMP_AFTER_DAYS or not shutil.which("gh"):
        return None
    mark = os.path.join(run.dir, "restored", ".deckdump-asked")
    try:
        with open(mark, encoding="utf-8") as f:
            if f.read().strip() == today.isoformat():
                return None
    except OSError:
        pass
    repo = waiting._repo_of(run.ev["path"])
    if not repo or not os.path.exists(os.path.join(repo, ".github", "workflows", "deckdump.yml")):
        return None
    folder_ = os.path.basename(os.path.normpath(run.ev["path"]))
    if dry:
        return "would start the Deck dump job for %s" % folder_
    r = subprocess.run(["gh", "workflow", "run", "deckdump.yml", "-f", "event=" + folder_], cwd=repo,
                       capture_output=True, text=True, timeout=60)
    os.makedirs(os.path.dirname(mark), exist_ok=True)
    with open(media.safe_target(mark), "w", encoding="utf-8") as f:
        f.write(today.isoformat())
    return "Deck dump job started for %s (a late deck lands on main within minutes)" % folder_ if r.returncode == 0 else None


def catchup(run, dry=False):
    """What the scheduled job does for restored decks. Yields log lines."""
    cuts = run.cuts().get("cuts", [])
    waiting_for_deck = [c["key"] for c in cuts if held_for_deck(c)]
    if waiting_for_deck or served(run):
        line = ask_deckdump(run, dry=dry)
        if line:
            yield line
    todo = to_prepare(run)
    for key in todo:
        if dry:
            yield "would prepare the frames for a restored deck - %s" % key
            continue
        try:
            with run.job("restore"):
                rec = prepare(run, key)
            yield "frames for a restored deck ready (%d slides) - %s: to be read (restore_brief.md)" % (len(rec["states"]), key)
        except Exception as ex:                          # noqa: BLE001 - one talk never stops the others
            yield "restored deck: %s not prepared - %s" % (key, str(ex)[:160])
