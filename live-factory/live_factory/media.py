"""ffprobe / ffmpeg helpers. probe, verify, gpu_status, loudness, early_cut, normalize and pick_resolution are the
Conf42 factory's (conf42/factory/factory/media.py); the rest is for live recordings: per-second channel levels,
audio chunks for Whisper, still frames, a browser proxy, and cutting a talk out of a long recording."""
import json
import os
import re
import shutil
import subprocess
import sys
import time

RESOLUTIONS = [(480, "480p"), (720, "720p"), (1080, "1080p"), (1440, "1440p"), (2160, "4K")]
PROTECTED_FILES, PROTECTED_DIRS = set(), set()   # the raw recordings: nothing here may ever be written or deleted


def protect(path):
    """Register a raw recording (a file) or the folder of raw copies (a folder) as untouchable."""
    real = os.path.normcase(os.path.realpath(path))
    if os.path.isdir(real):
        PROTECTED_DIRS.add(real)
    elif os.path.exists(real):
        PROTECTED_FILES.add(real)
    else:                                  # not made yet (an event's in/ before its first recording): guard it both ways
        PROTECTED_FILES.add(real)
        PROTECTED_DIRS.add(real)


def safe_target(path):
    """Raise before anything writes to or deletes a raw recording - the only copy of a talk may sit on that drive."""
    real = os.path.normcase(os.path.realpath(path))
    stem = re.sub(r"(\.\d+)?\.part(\.mp4)?$", "", real)           # foo.mp4.123.part.mp4 -> foo.mp4
    if real in PROTECTED_FILES or stem in PROTECTED_FILES or any(
            real == d or real.startswith(d + os.sep) for d in PROTECTED_DIRS):
        raise PermissionError("refusing to write or delete %s - it is a raw recording" % path)
    return path
LEVEL_RATE = 8000          # Hz of the audio read for the channel levels (speech energy is all below 4 kHz)
FLOOR_DB = -90.0           # the level of digital silence in levels.json


def tool(name):
    from . import machine
    found = machine.find_tool(name)
    if found:
        return found
    raise RuntimeError("%s not found - install it with: %s" % (name, machine.install_hint("ffmpeg")))


def run(args):
    return subprocess.run(args, capture_output=True, text=True, encoding="utf-8", errors="replace")


def probe(path):
    """width, height, duration, the audio channel count, the codecs and the recording's own clock (creation_time,
    from the camera or recorder - a hint for where in the schedule the file starts)."""
    out = run([tool("ffprobe"), "-v", "error", "-show_entries",
               "stream=codec_type,codec_name,width,height,channels:stream_tags=rotate:stream_side_data=rotation:"
               "format=duration,format_name:format_tags=creation_time",
               "-of", "json", path]).stdout
    d = json.loads(out or "{}")
    streams = d.get("streams", [])
    v = next((s for s in streams if s.get("codec_type") == "video"), {})
    a = next((s for s in streams if s.get("codec_type") == "audio"), {})
    fmt = d.get("format") or {}
    rot = 0
    try:
        rot = int(float((v.get("tags") or {}).get("rotate") or
                        next((x.get("rotation") for x in v.get("side_data_list") or [] if "rotation" in x), 0) or 0))
    except (TypeError, ValueError):
        pass
    if abs(rot) % 180 == 90:                            # ffmpeg turns the picture upright: its size is the turned one
        v = dict(v, width=v.get("height"), height=v.get("width"))
    return {"width": v.get("width") or 0, "height": v.get("height") or 0,
            "duration": float(fmt.get("duration") or 0), "channels": a.get("channels") or 0,
            "vcodec": v.get("codec_name") or "", "acodec": a.get("codec_name") or "",
            "format": fmt.get("format_name") or "", "creation_time": (fmt.get("tags") or {}).get("creation_time") or ""}


def browser_playable(info, path):
    """Can Chrome play the recording as it is (the dashboard seeks in it with a <video>)? H.264 + AAC/MP3 in mp4/mov."""
    return (info.get("vcodec") == "h264" and info.get("acodec") in ("aac", "mp3", "")
            and os.path.splitext(path)[1].lower() in (".mp4", ".m4v", ".mov"))


def _encoders(cq, max_short_side, w, h, crop=None):
    """The (label, input args, video filters, video args) to try on this machine, best first; the CPU always last.
    crop = (w, h, x, y): cut that box out (a slide deck boxed in black bars) and scale it back up to the full frame."""
    big = w and h and min(w, h) > max_short_side
    size = ("-2:%d" % max_short_side) if h <= w else ("%d:-2" % max_short_side)
    scale = ["scale=" + size] if big else []
    if crop:
        # zoom to FIT: the slides grow until they touch the frame's edges - nothing of them is cut off; whatever
        # shape they have, any small rest of the frame stays black
        fw, fh = (w, h) if not big else ((round(w * max_short_side / h / 2) * 2, max_short_side) if h <= w
                                          else (max_short_side, round(h * max_short_side / w / 2) * 2))
        scale = ["crop=%d:%d:%d:%d" % tuple(crop),
                 "scale=%d:%d:force_original_aspect_ratio=decrease:flags=lanczos" % (fw, fh),
                 "pad=%d:%d:(ow-iw)/2:(oh-ih)/2:black" % (fw, fh), "setsar=1"]
    nvenc = ["-c:v", "h264_nvenc", "-preset", "p5", "-rc", "vbr", "-cq", str(cq), "-b:v", "0"]
    out = []
    if gpu_status():
        out.append(("GPU encoder", [], scale, ["-pix_fmt", "yuv420p"] + nvenc))
    if sys.platform == "darwin":
        q = max(30, min(80, 100 - 2 * cq))                  # cq 21 -> 58, cq 30 -> 40
        out.append(("Mac media engine", ["-hwaccel", "videotoolbox"], scale,
                    ["-pix_fmt", "yuv420p", "-c:v", "h264_videotoolbox", "-q:v", str(q), "-allow_sw", "1"]))
    out.append(("CPU", [], scale, ["-pix_fmt", "yuv420p", "-c:v", "libx264", "-preset", "veryfast", "-crf", str(cq - 1)]))
    return out


def encode(src, dst, start=None, end=None, af=None, max_short_side=1080, cq=21, audio_kbps=192, extra_v=None,
           on_progress=None, what="rendering", crop=None):
    """Re-encode [start, end] of src to a lean H.264/AAC mp4 (48 kHz stereo), frame-accurate, with an optional audio
    filter (the one-sided stereo fix). Tries the GPU, then the Mac media engine, then the CPU."""
    safe_target(dst)
    info = probe(src)
    length = (end or info["duration"]) - (start or 0)
    cut = (["-ss", "%.3f" % start] if start else []) + (["-to", "%.3f" % end] if end else [])
    audio = ["-map", "0:v:0", "-map", "0:a:0?", "-c:a", "aac", "-b:a", "%dk" % audio_kbps, "-ar", "48000", "-ac", "2",
             "-movflags", "+faststart"] + (["-af", af] if af else [])
    head = ["-hide_banner", "-loglevel", "error", "-y"]
    part = "%s.%d.part.mp4" % (dst, os.getpid())
    err = ""
    for how, hw, vf, venc in _encoders(cq, max_short_side, info["width"], info["height"], crop):
        args = head + hw + cut + ["-i", src] + (["-vf", ",".join(vf)] if vf else []) + venc + (extra_v or []) + audio
        rc, err = _ffmpeg_progress([tool("ffmpeg")] + args + ["-progress", "pipe:1", "-nostats", part], length,
                                   lambda pct: on_progress and on_progress("%s on the %s - %d%%" % (what, how, pct), pct))
        if rc == 0 and verify(part, length) is None:
            break
        if rc == 0:
            err = "file failed the check: " + str(verify(part, length))
        if os.path.exists(part):
            os.remove(part)
    else:
        raise RuntimeError("%s failed: %s" % (what, err[-300:]))
    os.replace(part, dst)
    return dst


def out_size(w, h, max_short_side=1080, crop=None):
    """The frame size encode() writes for a w x h source (the deck pages are rendered at exactly this size)."""
    big = w and h and min(w, h) > max_short_side
    if crop or big:
        if not big:
            return w, h
        return ((round(w * max_short_side / h / 2) * 2, max_short_side) if h <= w
                else (max_short_side, round(h * max_short_side / w / 2) * 2))
    return w - w % 2, h - h % 2


def _fps(src):
    r = run([tool("ffprobe"), "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=avg_frame_rate",
             "-of", "csv=p=0", src]).stdout.strip()
    try:
        a, b = r.split("/")
        f = float(a) / float(b)
        return f if 5 <= f <= 120 else 30.0
    except (ValueError, ZeroDivisionError):
        return 30.0


def _split_by_zoom(hide, zoom, w, h, crop):
    """compose()'s hide boxes, each cut into the stretches inside and outside the zoomed sections, with the crop that
    is on screen there: inside a section its box (in the recording's pixels), outside the talk-wide crop."""
    out = []
    for b in hide or []:
        rest = [(b["t0"], b["t1"])]
        for z in zoom or []:
            zx, zy, zw, zh = [float(v) for v in z["box"]]
            zc = (zw * w, zh * h, zx * w, zy * h)
            nxt = []
            for a, e in rest:
                lo, hi = max(a, z["t0"]), min(e, z["t1"])
                if hi > lo:
                    out.append(dict(b, t0=lo, t1=hi, crop=zc))
                    nxt += [x for x in ((a, lo), (hi, e)) if x[1] - x[0] > 0.01]
                else:
                    nxt.append((a, e))
            rest = nxt
        out += [dict(b, t0=a, t1=e, crop=crop) for a, e in rest]
    return out


def zoom_filters(zoom, W, H, base="[base]"):
    """compose()'s zoom: per section the box (fractions of the frame) cut out of the W x H picture, grown to FIT the
    frame (nothing of it cut off, any rest black) and shown only during the section - a slide inside an app window
    or the OS around it, or in black bars, while the demo before and after stays as it is (Marek 2026-12-05).
    Returns (filter graph lines, the output label)."""
    if not zoom:
        return [], base
    n = len(zoom)
    lines = ["%ssplit=%d[zb0]%s" % (base, n + 1, "".join("[zs%d]" % k for k in range(n)))]
    cur = "[zb0]"
    for k, z in enumerate(zoom):
        x, y, bw, bh = [float(v) for v in z["box"]]
        cw, ch = max(16, int(bw * W) // 2 * 2), max(16, int(bh * H) // 2 * 2)
        cx, cy = min(W - cw, max(0, int(x * W))), min(H - ch, max(0, int(y * H)))
        lines.append("[zs%d]crop=%d:%d:%d:%d,scale=%d:%d:force_original_aspect_ratio=decrease:flags=lanczos,"
                     "pad=%d:%d:(ow-iw)/2:(oh-ih)/2:black,setsar=1[zz%d]" % (k, cw, ch, cx, cy, W, H, W, H, k))
        lines.append("%s[zz%d]overlay=0:0:enable='between(t,%.3f,%.3f)'[zb%d]" % (cur, k, z["t0"], z["t1"], k + 1))
        cur = "[zb%d]" % (k + 1)
    return lines, cur


def hide_filters(hide, W, H, w, h, crop=None, zoom=None):
    """delogo filters (the box filled in from the picture around it) for compose()'s hide: boxes are fractions of the
    recording's frame (w x h), moved to where the W x H cut shows them when black bars are zoomed away (or a zoom
    section is on screen)."""
    out = []
    for b in _split_by_zoom(hide, zoom, w, h, crop):
        crop = b.get("crop")
        x, y, bw, bh = [float(v) for v in b["box"]]
        x0, y0, x1, y1 = x * w, y * h, (x + bw) * w, (y + bh) * h
        cw, ch, cx, cy = crop or (w, h, 0, 0)
        k = min(W / cw, H / ch)
        ox, oy = (W - cw * k) / 2 - cx * k, (H - ch * k) / 2 - cy * k
        x0, x1 = max(1, int(x0 * k + ox)), min(W - 1, int(round(x1 * k + ox)))      # delogo wants a pixel of margin
        y0, y1 = max(1, int(y0 * k + oy)), min(H - 1, int(round(y1 * k + oy)))
        if x1 - x0 > 2 and y1 - y0 > 2:
            out.append("delogo=x=%d:y=%d:w=%d:h=%d:enable='between(t,%.3f,%.3f)'" % (
                x0, y0, x1 - x0, y1 - y0, b["t0"], b["t1"]))
    return out


def compose(src, dst, start, end, af=None, max_short_side=1080, cq=18, crop=None, slides=None, colour=None,
            sound=None, hide=None, zoom=None, on_progress=None, what="cutting"):
    """encode() with the picture and sound passes: [start, end] of src, plus
      slides = (ffconcat list, enable expression) - the deck pages laid over the video at their times (clip seconds);
      colour  = an ffmpeg filter for the video that stays (night mode put right);
      sound   = [{"src", "start", "end" (its own seconds), "scale", "at" (clip seconds), "af", "gain_db"}] - pieces of
                a separate sound recording, drift-corrected and placed at their moment; the camera's own sound is
                muted under them and fills the rest ("own_gain_db" in the first piece levels it to them);
      hide    = [{"box": [x, y, w, h] in fractions of the frame, "t0", "t1" (clip seconds)}] - private details on a
                slide (an email, a phone number), filled in from around them, deck pages included;
      zoom    = [{"box": [x, y, w, h] in fractions of the frame, "t0", "t1" (clip seconds)}] - the slide inside window
                furniture or black bars, grown to fill the frame during those seconds only (deck pages go on top).
    Falls back to the plain encode() when there is nothing to add."""
    if not (slides or colour or sound or hide or zoom):
        return encode(src, dst, start, end, af, max_short_side, cq=cq, on_progress=on_progress, what=what, crop=crop)
    safe_target(dst)
    info = probe(src)
    length = end - start
    W, H = out_size(info["width"], info["height"], max_short_side, crop)
    head = ["-hide_banner", "-loglevel", "error", "-y"]
    part = "%s.%d.part.mp4" % (dst, os.getpid())
    err = ""
    for how, hw, vf, venc in _encoders(cq, max_short_side, info["width"], info["height"], crop):
        inputs = hw + ["-ss", "%.3f" % start, "-to", "%.3f" % end, "-i", src]
        n = 1
        chain = list(vf) + ([colour] if colour else []) + ["scale=%d:%d" % (W, H), "setsar=1"]
        graph = ["[0:v]%s[base]" % ",".join(chain)]
        zl, vout = zoom_filters(zoom, W, H)
        graph += zl
        if slides:
            inputs += ["-f", "concat", "-safe", "0", "-i", slides[0]]
            # no fps filter on the deck: it can't hand a page on before it has read the NEXT page, so the overlay
            # held every video frame of a long slide in memory (Hamburg Q2 2026: 38 GB, then a silent death).
            # The overlay repeats the last page by itself.
            graph.append("[%d:v]scale=%d:%d,setsar=1,format=yuv420p[deck]" % (n, W, H))
            graph.append("%s[deck]overlay=0:0:eof_action=pass:enable='%s'[vid]" % (vout, slides[1]))
            vout, n = "[vid]", n + 1
        graph.append("%s%s[v]" % (vout, ",".join(["format=yuv420p"] + hide_filters(
            hide, W, H, info["width"], info["height"], crop, zoom))))
        if sound:
            own = ["aresample=48000"] + ([af] if af else [])
            g0 = sound[0].get("own_gain_db") or 0
            if g0:
                own.append("volume=%.2fdB" % g0)
            own.append("volume=0:enable='%s'" % "+".join("between(t,%.3f,%.3f)" % (p["at"], p["at"] + (p["end"] - p["start"]) * p["scale"])
                                                         for p in sound))
            graph.append("[0:a]%s[own]" % ",".join(own))
            mix = ["[own]"]
            for k, p in enumerate(sound):
                inputs += ["-ss", "%.3f" % p["start"], "-to", "%.3f" % p["end"], "-i", p["src"]]
                f = ["aresample=384000", "asetrate=%d" % round(384000 / p["scale"]), "aresample=48000"]   # 2.6 ppm
                f += ([p["af"]] if p.get("af") else []) + ["aformat=channel_layouts=stereo"]
                if p.get("gain_db"):
                    f.append("volume=%.2fdB" % p["gain_db"])
                ms = int(round(p["at"] * 1000))
                f.append("adelay=%d:all=1" % ms)
                graph.append("[%d:a]%s[s%d]" % (n, ",".join(f), k))
                mix.append("[s%d]" % k)
                n += 1
            graph.append("%samix=inputs=%d:normalize=0:duration=first,aformat=channel_layouts=stereo[a]" % ("".join(mix), len(mix)))
            amap = ["-map", "[a]"]
        else:
            if af:
                graph.append("[0:a]%s[a]" % af)
                amap = ["-map", "[a]"]
            else:
                amap = ["-map", "0:a:0?"]
        args = (head + inputs + ["-filter_complex", ";".join(graph), "-map", "[v]"] + amap + venc +
                ["-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-ac", "2", "-movflags", "+faststart", "-t", "%.3f" % length])
        rc, err = _ffmpeg_progress([tool("ffmpeg")] + args + ["-progress", "pipe:1", "-nostats", part], length,
                                   lambda pct: on_progress and on_progress("%s on the %s - %d%%" % (what, how, pct), pct))
        if rc == 0 and verify(part, length) is None:
            break
        if rc == 0:
            err = "file failed the check: " + str(verify(part, length))
        if os.path.exists(part):
            os.remove(part)
    else:
        raise RuntimeError("%s failed: %s" % (what, err[-400:]))
    os.replace(part, dst)
    return dst


def cut(parts, dst, af=None, max_short_side=1080, on_progress=None, cq=18, crop=None):
    """One talk out of the recordings: parts = [(src, start, end)] or [(src, start, end, extra)] in order (a talk
    split across two files has two); extra = compose()'s slides / colour / sound for that part. Each part is encoded
    with the same settings, then joined without another encode. The cut goes to Descript, which encodes it again,
    so it is kept close to the source (cq 18); the light file is the final one (normalize)."""
    safe_target(dst)
    norm = [(p[0], p[1], p[2], (p[3] if len(p) > 3 else None) or {}) for p in parts]
    if len(norm) == 1:
        src, a, b, extra = norm[0]
        return compose(src, dst, a, b, af, max_short_side, cq=cq, on_progress=on_progress, what="cutting", crop=crop,
                       **extra)
    pieces = []
    try:
        for i, (src, a, b, extra) in enumerate(norm):
            p = "%s.piece%d.mp4" % (dst, i)
            compose(src, p, a, b, af, max_short_side, cq=cq, what="cutting part %d of %d" % (i + 1, len(norm)),
                    on_progress=on_progress, crop=crop, **extra)
            pieces.append(p)
        part = "%s.%d.part.mp4" % (dst, os.getpid())
        infos = [probe(p) for p in pieces]
        total = sum(i["duration"] for i in infos)
        same = all((i["width"], i["height"], bool(i["channels"])) == (infos[0]["width"], infos[0]["height"], True)
                   for i in infos)
        if same:
            listing = dst + ".concat.txt"
            with open(listing, "w", encoding="utf-8") as f:
                f.write("".join("file '%s'\n" % os.path.abspath(p).replace("'", r"'\''") for p in pieces))
            r = run([tool("ffmpeg"), "-hide_banner", "-loglevel", "error", "-y", "-f", "concat", "-safe", "0", "-i",
                     listing, "-c", "copy", "-movflags", "+faststart", part])
            os.remove(listing)
        else:                                           # other sizes (a backup camera) or no sound: one size, re-encoded
            W, H = infos[0]["width"], infos[0]["height"]
            args, graph = [], []
            for k, (p, i) in enumerate(zip(pieces, infos)):
                args += ["-i", p]
                graph.append("[%d:v]scale=%d:%d:force_original_aspect_ratio=decrease,pad=%d:%d:(ow-iw)/2:(oh-ih)/2,"
                             "setsar=1,fps=%.3f,format=yuv420p[v%d]" % (k, W, H, W, H, _fps(pieces[0]), k))
                if i["channels"]:
                    graph.append("[%d:a]aresample=48000,aformat=channel_layouts=stereo[a%d]" % (k, k))
                else:
                    graph.append("anullsrc=r=48000:cl=stereo,atrim=0:%.3f[a%d]" % (i["duration"], k))
            graph.append("%sconcat=n=%d:v=1:a=1[v][a]" % ("".join("[v%d][a%d]" % (k, k) for k in range(len(pieces))),
                                                          len(pieces)))
            r = run([tool("ffmpeg"), "-hide_banner", "-loglevel", "error", "-y"] + args +
                    ["-filter_complex", ";".join(graph), "-map", "[v]", "-map", "[a]", "-c:v", "libx264", "-crf",
                     str(cq), "-preset", "medium", "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", part])
        if r.returncode != 0:
            raise RuntimeError("joining the parts failed: " + r.stderr[-300:])
        bad = verify(part, total)
        if bad:
            os.remove(part)
            raise RuntimeError("the joined talk failed the check: " + bad)
        os.replace(part, dst)
        return dst
    finally:
        for p in pieces:
            if os.path.exists(p):
                os.remove(p)


def black_bars(src, start, end, samples=24, min_zoom_percent=5.0):
    """Slides shown smaller than the frame, inside black bars: the slides' box (w, h, x, y), or (None, why not).
    The box is zoomed to FIT the frame - it grows until it touches the frame's edges, so nothing of the slides is cut
    off, whatever their shape. Only the obvious case counts:
      - frames sampled across [start, end] agree on the same box (80%+ of them) - a talk that switches between the
        camera and the slides, or dark slides that fool the detection, are left alone;
      - zooming to fit gains at least min_zoom_percent (thin bars are not worth a re-scale).
    PLATFORMday Austin 2026: Thomas Cameron's slides sat in a steady 1600x810 box in the 1920x1080 frame -> 1.2x."""
    info = probe(src)
    W, H = info["width"], info["height"]
    if not (W and H):
        return None, "no picture"
    boxes = []
    for i in range(samples):
        t = start + (end - start) * (i + 0.5) / samples
        r = run([tool("ffmpeg"), "-hide_banner", "-ss", "%.2f" % t, "-i", src, "-frames:v", "3", "-an",
                 "-vf", "cropdetect=limit=0.08:round=2:reset=0", "-f", "null", "-"])
        found = re.findall(r"crop=(\d+):(\d+):(\d+):(\d+)", r.stderr or "")
        if found:
            boxes.append(tuple(int(v) for v in found[-1]))
    if len(boxes) < samples * 0.5:
        return None, "too few frames read"
    def same(a, b):                                      # the same box within a few pixels
        return all(abs(x - y) <= 8 for x, y in zip(a, b))
    best = max(boxes, key=lambda b: sum(same(b, o) for o in boxes))
    agree = sum(same(best, o) for o in boxes) / len(boxes)
    w, h, x, y = best
    zoom = min(W / w, H / h)
    if zoom < 1 + min_zoom_percent / 100:
        return None, "no black bars worth a zoom" if zoom < 1.01 else "bars too thin to bother (%.0f%% zoom)" % ((zoom - 1) * 100)
    if agree < 0.8:
        return None, "the picture changes during the talk (%d%% of frames agree) - left as it is" % (agree * 100)
    return best, "zoomed in %.2fx: the slides filled only %dx%d of the %dx%d frame" % (zoom, w, h, W, H)


def make_proxy(src, dst, on_progress=None):
    """A 480p copy the browser can seek in (keyframe every 2 s), for recordings it cannot play as they are."""
    return encode(src, dst, max_short_side=480, cq=30, audio_kbps=96, extra_v=["-g", "60"], on_progress=on_progress,
                  what="making the review copy")


def levels(src, duration=0, on_progress=None):
    """Per second of the recording: the RMS level (dBFS) of the left and the right channel - what shows a one-sided
    stereo track, the speech in the dashboard's waveform, and the quiet between talks. Mono files give two equal
    channels. Returns {"left": [...], "right": [...]} (one decimal, FLOOR_DB for digital silence)."""
    import numpy as np
    p = subprocess.Popen([tool("ffmpeg"), "-hide_banner", "-loglevel", "error", "-i", src, "-vn", "-ac", "2",
                          "-ar", str(LEVEL_RATE), "-f", "s16le", "-"], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
    left, right, block, last = [], [], LEVEL_RATE * 4, 0
    while True:
        buf = p.stdout.read(block)
        if not buf:
            break
        if len(buf) < block:
            buf = buf[:len(buf) // 4 * 4]
            if not buf:
                break
        x = np.frombuffer(buf, dtype="<i2").astype(np.float64).reshape(-1, 2) / 32768.0
        for ch, out in ((0, left), (1, right)):
            rms = float(np.sqrt(np.mean(x[:, ch] ** 2)))
            out.append(round(max(FLOOR_DB, 20 * np.log10(rms)) if rms > 0 else FLOOR_DB, 1))
        if on_progress and duration and time.time() - last > 3:
            last = time.time()
            on_progress("reading the audio levels - %d%%" % min(99, len(left) * 100 // max(1, int(duration))),
                        min(99, len(left) * 100 // max(1, int(duration))))
    p.wait()
    return {"left": left, "right": right}


def audio_chunk(src, dst, start, seconds):
    """[start, start + seconds] of the recording as 16 kHz mono WAV for Whisper. Mixed from both channels, so a
    one-sided recording still has its voice (6 dB quieter, which Whisper does not mind)."""
    safe_target(dst)
    r = run([tool("ffmpeg"), "-hide_banner", "-loglevel", "error", "-y", "-ss", "%.3f" % start, "-t", "%.3f" % seconds,
             "-i", src, "-vn", "-ac", "1", "-ar", "16000", "-c:a", "pcm_s16le", dst])
    if r.returncode != 0:
        raise RuntimeError("audio extract failed: " + r.stderr[-300:])
    return dst


def stills(src, folder, every):
    """A small JPEG every `every` seconds, from keyframes only (no full decode, so an 8 h file takes minutes):
    folder/<seconds>.jpg. Returns the seconds written."""
    safe_target(folder)
    os.makedirs(folder, exist_ok=True)
    tmp = os.path.join(folder, "_tmp")
    shutil.rmtree(tmp, ignore_errors=True)
    os.makedirs(tmp)
    r = run([tool("ffmpeg"), "-hide_banner", "-loglevel", "error", "-skip_frame", "nokey", "-i", src, "-an",
             "-vf", "fps=1/%d,scale=480:-2" % every, "-q:v", "5", os.path.join(tmp, "%06d.jpg")])
    if r.returncode != 0:
        shutil.rmtree(tmp, ignore_errors=True)
        raise RuntimeError("frames failed: " + r.stderr[-300:])
    done = []
    for name in sorted(os.listdir(tmp)):
        sec = (int(name[:6]) - 1) * every
        os.replace(os.path.join(tmp, name), os.path.join(folder, "%d.jpg" % sec))
        done.append(sec)
    shutil.rmtree(tmp, ignore_errors=True)
    return done


def still_at(src, seconds, dst, width=640):
    """One frame at `seconds` (fast seek) - for a closer look at a boundary."""
    safe_target(dst)
    r = run([tool("ffmpeg"), "-hide_banner", "-loglevel", "error", "-y", "-ss", "%.3f" % seconds, "-i", src,
             "-frames:v", "1", "-vf", "scale=%d:-2" % width, "-q:v", "4", dst])
    if r.returncode != 0 or not os.path.exists(dst):
        raise RuntimeError("frame at %.0f s failed: %s" % (seconds, r.stderr[-200:]))
    return dst


def verify(path, expected_seconds=None):
    """None when the video is sound, else what is wrong: the container must demux with no errors and last as long
    as expected (within 2 s)."""
    if not os.path.exists(path) or os.path.getsize(path) < 1024:
        return "missing or empty"
    r = run([tool("ffmpeg"), "-v", "error", "-i", path, "-map", "0", "-c", "copy", "-f", "null", "-"])
    errors = [l for l in r.stderr.splitlines() if l.strip()]
    if r.returncode != 0 or errors:
        return "%d stream errors, e.g. %s" % (len(errors), (errors or [r.stderr])[0][:120])
    if expected_seconds:
        got = probe(path)["duration"]
        if abs(got - expected_seconds) > 2:
            return "lasts %.0f s instead of %.0f s" % (got, expected_seconds)
    return None


def gpu_status():
    """NVIDIA GPU load; None without nvidia-smi."""
    exe = shutil.which("nvidia-smi") or (r"C:\Windows\System32\nvidia-smi.exe" if os.name == "nt" else None)
    if not exe:
        return None
    try:
        r = subprocess.run([exe, "--query-gpu=name,utilization.gpu,utilization.encoder,temperature.gpu",
                            "--format=csv,noheader,nounits"], capture_output=True, text=True, timeout=10)
        v = [x.strip() for x in r.stdout.strip().splitlines()[0].split(",")]
    except Exception:
        return None
    num = lambda x: float(x) if x.replace(".", "", 1).isdigit() else None
    return {"name": v[0], "gpu": num(v[1]), "encoder": num(v[2]), "temp": num(v[3])}


def _ffmpeg_progress(args, duration, cb, stall=1200):
    """Run ffmpeg with -progress pipe:1 and report the percentage done every couple of seconds. Its error output goes
    to a temporary file, never a pipe: a damaged recording writes megabytes of errors, and a full pipe hung the cut
    forever (review 2026-11-27). A run whose position doesn't move for `stall` seconds is stopped."""
    import tempfile
    import threading
    errf = tempfile.TemporaryFile(mode="w+", encoding="utf-8", errors="replace")
    p = subprocess.Popen(args, stdout=subprocess.PIPE, stderr=errf, text=True, encoding="utf-8", errors="replace")
    last, moved = 0, [time.time(), None]

    def watch():
        while p.poll() is None:
            if time.time() - moved[0] > stall:
                p.kill()
                return
            time.sleep(5)
    threading.Thread(target=watch, daemon=True).start()
    for line in p.stdout:
        if line.startswith("out_time_us="):
            v = line.split("=")[1].strip()
            if v != moved[1]:
                moved[0], moved[1] = time.time(), v
            if not duration:
                continue
            try:
                pct = min(99, int(int(v) / 1e6 / duration * 100))
            except ValueError:
                continue
            if time.time() - last > 2:
                last = time.time()
                cb(pct)
    rc = p.wait()
    errf.seek(0, os.SEEK_END)
    errf.seek(max(0, errf.tell() - 20000))
    err = errf.read()
    errf.close()
    if time.time() - moved[0] > stall:
        err += "\nstopped: no progress for %d min" % (stall // 60)
    return rc, err


def pick_resolution(width, height, cap):
    """Largest Descript export size not above the source (short side) and not above the cap."""
    short = min(width, height) if width and height else 1080
    cap_px = dict((label, px) for px, label in RESOLUTIONS).get(cap, 1080)
    best = "480p"
    for px, label in RESOLUTIONS:
        if px <= short and px <= cap_px:
            best = label
    return best


def loudness(path):
    """Integrated loudness (LUFS) and true peak (dBTP) of a file."""
    err = run([tool("ffmpeg"), "-hide_banner", "-nostats", "-i", path, "-af", "ebur128=peak=true", "-f", "null", "-"]).stderr
    summary = err[err.rfind("Summary:"):]
    i = re.search(r"I:\s+(-?[\d.]+) LUFS", summary)
    tp = re.search(r"Peak:\s+(-?[\d.]+) dBFS", summary)
    return (float(i.group(1)) if i else None, float(tp.group(1)) if tp else None)


def early_cut(path, window=12, threshold=0.25):
    """Seconds into the video of the first hard picture change in its first `window` seconds, or None."""
    r = run([tool("ffmpeg"), "-hide_banner", "-nostats", "-t", str(window), "-i", path, "-an",
             "-vf", "scale=320:-1,select='gt(scene\\,%s)',showinfo" % threshold, "-f", "null", "-"])
    m = re.search(r"pts_time:([0-9.]+)", r.stderr or "")
    return float(m.group(1)) if m else None


def normalize(src, dst, lufs, tp, start=None, end=None, crf=None, preset="medium", audio_kbps=160):
    """The finished video: two-pass loudnorm to the target, start / end (seconds) keep only that part (the trim to the
    first and last words). With crf, the picture is re-encoded with x264 at that constant quality - a talk is mostly
    a still stage and slides, so this is a fraction of Descript's export at the same look; should the result come
    out bigger than the export after all, the export's picture is kept as it is."""
    safe_target(dst)
    if not probe(src)["channels"]:
        raise RuntimeError("the exported video has no sound")
    cut_args = (["-ss", "%.3f" % start] if start else []) + (["-to", "%.3f" % end] if end else [])
    first = run([tool("ffmpeg"), "-hide_banner", "-nostats"] + cut_args + ["-i", src, "-af",
                 "loudnorm=I=%s:TP=%s:LRA=11:print_format=json" % (lufs, tp), "-f", "null", "-"]).stderr
    try:
        m = json.loads(first[first.rfind("{"):first.rfind("}") + 1])
    except ValueError:
        raise RuntimeError("the loudness of the export can't be measured: " + first[-300:])
    if str(m.get("input_i")) in ("-inf", "inf", "nan"):
        raise RuntimeError("the exported video is silent")
    af = ("loudnorm=I={I}:TP={TP}:LRA=11:measured_I={mi}:measured_TP={mtp}:measured_LRA={mlra}:"
          "measured_thresh={mth}:offset={off}:linear=true").format(
        I=lufs, TP=tp, mi=m["input_i"], mtp=m["input_tp"], mlra=m["input_lra"], mth=m["input_thresh"], off=m["target_offset"])
    audio = ["-af", af, "-c:a", "aac", "-b:a", "%dk" % audio_kbps, "-ar", "48000", "-movflags", "+faststart"]
    tmp = "%s.%d.part.mp4" % (dst, os.getpid())
    head = [tool("ffmpeg"), "-hide_banner", "-loglevel", "error", "-y"] + cut_args + ["-i", src]
    if crf:
        r = run(head + ["-c:v", "libx264", "-crf", str(crf), "-preset", preset, "-profile:v", "high", "-pix_fmt", "yuv420p"]
                + audio + [tmp])
        whole = probe(src)["duration"] or 1
        share = ((end or whole) - (start or 0)) / whole
        if r.returncode == 0 and os.path.exists(tmp) and os.path.getsize(tmp) > os.path.getsize(src) * share:
            os.remove(tmp)                              # bigger than the export: keep its picture instead
            crf = None
    if not crf and start:                               # a trim: copying would start at the keyframe before it
        r = run(head + ["-c:v", "libx264", "-crf", "20", "-preset", preset, "-pix_fmt", "yuv420p"] + audio + [tmp])
    elif not crf:
        r = run(head + ["-c:v", "copy"] + audio + [tmp])
    if r.returncode != 0 or not os.path.exists(tmp):
        raise RuntimeError("ffmpeg loudness step failed: " + r.stderr[-400:])
    os.replace(tmp, dst)
    return "x264 crf %s" % crf if crf else "picture as exported"


def sampled_hash(path, size=8 << 20):
    """A fingerprint of a (huge) file from its size and 8 MB at the start, the middle and the end - enough to catch
    a broken copy without reading 30 GB twice."""
    import hashlib
    h, total = hashlib.sha1(), os.path.getsize(path)
    h.update(str(total).encode())
    with open(path, "rb") as f:
        for at in (0, max(0, total // 2 - size // 2), max(0, total - size)):
            f.seek(at)
            h.update(f.read(size))
    return h.hexdigest()


# Windows: how a background program is started, with a console of its own that is never shown (CREATE_NO_WINDOW) and
# in its own process group. Not DETACHED_PROCESS: with no console at all, the env's python.exe opens a visible one for
# the real Python it starts, and so does every ffmpeg after it (Marek 2026-12-29: black windows on the PC).
HIDDEN = 0x08000000 | 0x00000200


def notify(title, message):
    """A desktop notification (Mac: Notification Centre, Windows: a tray balloon) - for things a background job
    must tell Marek now, like running out of disk space. Never fails."""
    try:
        if sys.platform == "darwin":
            subprocess.run(["osascript", "-e", "display notification %s with title %s sound name \"Basso\""
                            % (json.dumps(message), json.dumps(title))], timeout=10)
        elif os.name == "nt":
            ps = ("Add-Type -AssemblyName System.Windows.Forms; $n = New-Object System.Windows.Forms.NotifyIcon; "
                  "$n.Icon = [System.Drawing.SystemIcons]::Warning; $n.Visible = $true; "
                  "$n.ShowBalloonTip(30000, '%s', '%s', 'Warning'); Start-Sleep 30; $n.Dispose()"
                  % (title.replace("'", "''"), message.replace("'", "''")))
            subprocess.Popen(["powershell", "-NoProfile", "-WindowStyle", "Hidden", "-Command", ps], creationflags=HIDDEN)
    except Exception:
        pass


def peak_db(path):
    """The loudest moment of a file's sound in dB (0 = full scale), or None (no sound / unreadable)."""
    r = run([tool("ffmpeg"), "-hide_banner", "-nostats", "-i", path, "-vn", "-af", "volumedetect", "-f", "null", "-"])
    m = re.search(r"max_volume:\s*(-?[\d.]+|-inf) dB", (r.stderr or "") + (r.stdout or ""))
    if not m or m.group(1) == "-inf":
        return None
    return float(m.group(1))


def boosted_copy(src, base, gain_db, sound_only):
    """A copy of src with its sound gain_db louder (the picture copied untouched), at base + src's extension; written
    as .part first. Returns the path."""
    ext = os.path.splitext(src)[1].lower() or (".wav" if sound_only else ".mp4")
    dst, part = base + ext, base + ".part" + ext
    if sound_only:
        codec = ["-c:a", "pcm_s24le"] if ext == ".wav" else ["-c:a", "aac", "-b:a", "320k"]
        args = ["-map", "0:a"] + codec
    else:
        args = ["-map", "0:v?", "-map", "0:a?", "-c:v", "copy", "-c:a", "aac", "-b:a", "320k"]
    r = run([tool("ffmpeg"), "-v", "error", "-y", "-i", src] + args + ["-af", "volume=%.1fdB" % gain_db, part])
    if r.returncode != 0 or not os.path.exists(part):
        raise RuntimeError("could not boost %s: %s" % (os.path.basename(src), (r.stderr or "")[-300:]))
    os.replace(part, dst)
    return dst



def black_stretches(path, min_len=1.0):
    """[(t0, t1)] seconds where the picture is all black (a screen gone dark while the speaker talks on), at least
    min_len long. ffmpeg's blackdetect on a small copy of the picture: 98% of the pixels near black."""
    r = run([tool("ffmpeg"), "-hide_banner", "-nostats", "-i", path, "-an", "-vf",
             "scale=320:-2,blackdetect=d=%.2f:pix_th=0.08:pic_th=0.98" % min_len, "-f", "null", "-"])
    out = []
    for m in re.finditer(r"black_start:\s*([\d.]+)\s+black_end:\s*([\d.]+)", r.stderr or ""):
        a, b = float(m.group(1)), float(m.group(2))
        if not _has_text(path, a, b):
            out.append((a, b))
    return out


def _has_text(path, t0, t1, luma=120, share=0.0004):
    """Is a "black" stretch really a dark slide? One line of code on a black slide is under 2% of the pixels, so
    blackdetect calls it black, and fill_black laid the slide before over it (SREday Amsterdam Q4 2026, Thijs Feryn:
    80 s of "Cache-Control: ..." slides). Looks at three moments in full size: bright pixels on a dead screen are
    none. Any moment with some = there is something to read, left as it is."""
    for f in (0.2, 0.5, 0.8):
        r = subprocess.run([tool("ffmpeg"), "-v", "error", "-ss", "%.3f" % (t0 + (t1 - t0) * f), "-i", path, "-frames:v", "1",
                            "-vf", "scale=1280:-2", "-f", "rawvideo", "-pix_fmt", "gray", "-"], capture_output=True)
        px = r.stdout or b""
        if px and sum(1 for v in px if v > luma) > share * len(px):
            return True
    return False


def fill_black(path, min_len=1.0, max_share=0.5, on_progress=None):
    """Black stretches of a cut (picture gone, only the sound left) filled with the closest neighbour: the last frame
    before it held over the gap (the slide or the shared screen stays up), or the first one after when the clip starts
    black. Marek 2026-12-06: "when there's black screen at any point in the presentation, having only sound, then fill
    the gap with the closest neighbour (extend a slide, extend the shared screen, etc.)". The sound is copied as it
    is. Nothing done when there is no black, or when the black is most of the clip (nothing to extend). Returns
    [(t0, t1, frame time)] filled."""
    info = probe(path)
    length = info["duration"]
    gaps = black_stretches(path, min_len)
    if not gaps or sum(b - a for a, b in gaps) > max_share * length:
        return []
    plan = []
    for a, b in gaps:
        at = a - 0.25 if a > 0.5 else min(length - 0.05, b + 0.25)
        plan.append((a, b, at))
    tmp = path + ".fill"
    os.makedirs(tmp, exist_ok=True)
    graph, prev = [], "[0:v]"
    for k, (a, b, at) in enumerate(plan):
        run([tool("ffmpeg"), "-v", "error", "-y", "-ss", "%.3f" % at, "-i", path, "-frames:v", "1",
             os.path.join(tmp, "%d.png" % k)])
    # input indexes: 0 = the cut, 1.. = the stills in plan order (only the ones that were made)
    made = [(a, b, at, os.path.join(tmp, "%d.png" % k)) for k, (a, b, at) in enumerate(plan)
            if os.path.exists(os.path.join(tmp, "%d.png" % k))]
    if not made:
        shutil.rmtree(tmp, ignore_errors=True)
        return []
    inputs = ["-i", path]
    for k, (a, b, at, still) in enumerate(made):
        inputs += ["-loop", "1", "-t", "%.3f" % length, "-i", still]
        graph.append("[%d:v]scale=%d:%d,setsar=1,format=yuv420p[s%d]" % (k + 1, info["width"], info["height"], k))
        graph.append("%s[s%d]overlay=0:0:eof_action=pass:enable='between(t,%.3f,%.3f)'[v%d]" % (prev, k, a, b, k))
        prev = "[v%d]" % k
    graph.append("%sformat=yuv420p[v]" % prev)
    part, err = "%s.%d.fill.mp4" % (path, os.getpid()), ""
    head = ["-hide_banner", "-loglevel", "error", "-y"]
    for how, hw, _vf, venc in _encoders(18, 10 ** 6, info["width"], info["height"]):
        args = head + inputs + ["-filter_complex", ";".join(graph), "-map", "[v]", "-map", "0:a?"] + venc + \
            ["-c:a", "copy", "-movflags", "+faststart", "-t", "%.3f" % length]
        rc, err = _ffmpeg_progress([tool("ffmpeg")] + args + ["-progress", "pipe:1", "-nostats", part], length,
                                   lambda pct: on_progress and on_progress("filling black screen on the %s - %d%%" % (how, pct), pct))
        if rc == 0 and verify(part, length) is None:
            break
        if os.path.exists(part):
            os.remove(part)
    shutil.rmtree(tmp, ignore_errors=True)
    if not os.path.exists(part):
        raise RuntimeError("could not fill the black screen: %s" % str(err)[-300:])
    os.replace(part, path)
    return [(a, b, at) for a, b, at, _ in made]
