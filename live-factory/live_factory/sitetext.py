"""The talk's transcript on the brand site, once its video is public (2026-12-12).

Marek: "put them for all published sre/llm/platform/pec talks ... so that people can't read them but the robots can
read and reference them ... let's add it to live talk factory as well". The factory already has the best text there is:
Descript's transcript of the final cut, proofread by Claude in the talk's context (proofread.py), in srt/<talk>.srt -
the same file that goes to YouTube as captions. This step turns it into paragraphs and writes it where the site build
looks for it: <brand repo>/<event folder>/_db/transcripts/<YouTube id>.txt. The site's _build/transcripts.py folds it
under the video on the talk page, closed (people see one small "Transcript" line, crawlers read the text).

No waiting for the release (Marek 2026-12-12: "skip the delay for transcripts so it's easier to manage"): a talk
qualifies as soon as youtube.json has its uploaded video id. The page is the gate instead: the site build adds the
transcript only once the page shows the video as out (a video waiting for its release gets nothing), so visitors and
crawlers see it from the release on. The file itself is in the public repo from the hand-over.
Every event folder whose talks.csv shows that video gets the file (PEC London shows LLMday London's videos).

The catch-up runs this every round for every event on the computer; `python -m live_factory sitetext <event> [--dry]`
runs it by hand. Files are committed by path and pushed to main (site repos take direct pushes); a refused push is
retried next round. Changes nothing when everything is already there.
"""
import csv
import datetime
import html
import json
import os
import re
import shutil
import subprocess
import time
import urllib.request

from live_factory import events

# SREday, LLMday, PLATFORMday, PEC only (Marek 2026-12-12: "in sre/llm/platform/pec - don't change how it works for
# conf42"); Conf42 shows its transcripts openly through its own factory and build.
BACKFILL_BRANDS = ("sreday", "llmday", "platformday", "pec")
PARA_MIN = 40          # seconds: a paragraph closes at the first sentence end after this long
PARA_MAX = 90          # seconds: and always by this long
EMAIL = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")


def _ts(t):
    h, m, rest = t.strip().replace(",", ".").split(":")
    return int(h) * 3600 + int(m) * 60 + float(rest)


def cues(srt_text):
    """[(start seconds, text)] from an SRT."""
    out = []
    for blk in re.split(r"\n\s*\n", srt_text.replace("\r", "").strip()):
        lines = blk.split("\n")
        i = next((n for n, l in enumerate(lines) if "-->" in l), None)
        if i is None:
            continue
        text = " ".join(l.strip() for l in lines[i + 1:] if l.strip())
        if text:
            out.append((_ts(lines[i].split("-->")[0]), text))
    return out


def paragraphs(srt_text):
    """Cues joined into readable paragraphs, each with the second it starts at."""
    return paragraphs_of(cues(srt_text))


def paragraphs_of(cue_list):
    out, start, buf = [], None, []
    for t, text in cue_list:
        if start is None:
            start = t
        buf.append(text)
        age = t - start
        if (age >= PARA_MIN and re.search(r"[.?!][\"')\]]?$", text)) or age >= PARA_MAX:
            out.append((start, " ".join(buf)))
            start, buf = None, []
    if buf:
        out.append((start, " ".join(buf)))
    return [(s, scrub(re.sub(r"\s+", " ", p)).strip()) for s, p in out]


PHONE = re.compile(r"(?<![\w.])\+?\(?\d[\d ()-]{8,}\d(?![\w.])")


def scrub(text):
    """No contact details on the site, even read out on stage (same rule as the site's _build/transcripts.py)."""
    def phone(m):
        groups = re.findall(r"\d+", m.group(0))
        if sum(len(g) for g in groups) < 10 or all(re.fullmatch(r"(?:19|20)\d\d", g) for g in groups):
            return m.group(0)
        return "[number]"
    return PHONE.sub(phone, EMAIL.sub("[address]", text))


def as_file(srt_text, video_id, title, lang="en"):
    return _file(paragraphs(srt_text), video_id, title, lang,
                 "the LIVE factory's proofread captions (live_factory/sitetext.py)")


def _file(paras, video_id, title, lang, source):
    lines = ["# %s" % title, "# video: https://youtu.be/%s" % video_id, "# lang: %s" % lang, "# source: %s" % source]
    lines += ["%d\t%s" % (int(s), p) for s, p in paras]
    return "\n".join(lines) + "\n"


def is_ready(rec):
    """Uploaded, with its video id: the transcript can go to the site (the page shows it from the release on)."""
    return bool(rec.get("id")) and rec.get("upload_status", "uploaded") == "uploaded"


def _folders_showing(cfg, video_id):
    """Every event folder (any brand) whose talks.csv shows this video."""
    hits = []
    for event_id, path in events.all_events(cfg):
        if event_id.split("-")[0] not in BACKFILL_BRANDS:   # the four brand sites with the fold; Conf42 is its own
            continue
        try:
            with open(os.path.join(path, "_db", "talks.csv"), encoding="utf-8") as f:
                if video_id in f.read():
                    hits.append(path)
        except OSError:
            pass
    return hits


def _git(repo, *args, timeout=300):
    # git by its full path where it is not on the PATH (Git for Windows "Git Bash only": PowerShell and scheduled
    # tasks do not see it - Amsterdam Q4 2026: "site transcripts not done - [WinError 2]" on every catch-up round);
    # the same line as sitepush.py and publish.py, kept inside this file so a run that is going never needs a
    # second file to be new
    exe = shutil.which("git") or (r"C:\Program Files\Git\cmd\git.exe" if os.name == "nt" else "git")
    p = subprocess.run((exe,) + args, cwd=repo, capture_output=True, timeout=timeout)
    return p.returncode, (p.stdout + p.stderr).decode("utf-8", "replace").strip()


def _repo_of(path):
    code, out = _git(path, "rev-parse", "--show-toplevel")
    return out if code == 0 else None


def hand_over(run, dry=False):
    """Write the transcripts of this event's uploaded videos into the site repos and push. Returns one line or None."""
    try:
        with open(os.path.join(run.dir, "youtube.json"), encoding="utf-8") as f:
            yt = json.load(f)
    except (OSError, ValueError):
        return None
    langs = {}
    try:
        with open(os.path.join(run.dir, "languages.json"), encoding="utf-8") as f:
            langs = {k: (v or {}).get("language") or "en" for k, v in json.load(f).items()}
    except (OSError, ValueError):
        pass
    written = {}                                       # repo -> [paths]
    for key, rec in sorted(yt.items()):
        if not isinstance(rec, dict) or not is_ready(rec):
            continue
        srt = run.srt_path(key)
        if not os.path.exists(srt):
            continue
        vid = rec.get("site") or rec["id"]
        with open(srt, encoding="utf-8") as f:
            text = as_file(f.read(), vid, rec.get("title") or key, langs.get(key, "en"))
        for folder in _folders_showing(run.cfg, vid):
            dst = os.path.join(folder, "_db", "transcripts", vid + ".txt")
            try:
                with open(dst, encoding="utf-8") as f:
                    if f.read() == text:
                        continue
            except OSError:
                pass
            repo = _repo_of(folder)
            if not repo:
                continue
            written.setdefault(repo, []).append(dst)
            if not dry:
                os.makedirs(os.path.dirname(dst), exist_ok=True)
                with open(dst, "w", encoding="utf-8") as f:
                    f.write(text)
    if not written:
        return None
    n = sum(len(v) for v in written.values())
    if dry:
        return "would add %d transcript(s): %s" % (n, ", ".join(os.path.basename(r) for r in written))
    pushed, failed = [], []
    for repo, paths in written.items():
        rel = [os.path.relpath(p, repo) for p in paths]
        code, branch = _git(repo, "rev-parse", "--abbrev-ref", "HEAD")
        if code or branch != "main":                  # never push a side branch's commits to main
            failed.append("%s is on %s, not main - files written, not committed" % (os.path.basename(repo), branch))
            continue
        _git(repo, "add", "--", *rel)
        code, out = _git(repo, "commit", "-qm", "%s: talk transcripts for the site (%d)" % (run.ev["title"], len(rel)),
                         "--", *rel)
        if code:
            failed.append("%s commit: %s" % (os.path.basename(repo), out[:160]))
            continue
        code, out = _git(repo, "pull", "--rebase", "--autostash", "-q")
        if code:                                       # a conflict: back to where it was, the commit stays local
            _git(repo, "rebase", "--abort")
        if code == 0:
            code, out = _git(repo, "push", "-q", "origin", "HEAD:main")
        (pushed if code == 0 else failed).append(os.path.basename(repo) + ("" if code == 0 else ": " + out[:160]))
    line = "%d transcript(s) to the site" % n
    if pushed:
        line += ", pushed: " + ", ".join(pushed)
    if failed:
        line += "; not pushed (next round): " + "; ".join(failed)
    return line


# ---- older talks: the captions YouTube already shows (2026-12-12) ---------------------------------------------------
# Talks from before the factory, or made on another computer, have no srt/ here. Every public video has captions on
# YouTube - the ones we uploaded, or YouTube's automatic ones - and the player hands them out like to any viewer: no
# Data API, so none of the upload allowance ("videos first"). Marek said go on 2026-12-12. A private or removed video
# is not playable and is skipped, so nothing unreleased is ever written.
_CLIENTS = [
    ({"clientName": "ANDROID", "clientVersion": "20.10.38", "androidSdkVersion": 30, "hl": "en"},
     "com.google.android.youtube/20.10.38 (Linux; U; Android 11) gzip"),
    ({"clientName": "WEB", "clientVersion": "2.20250101.00.00", "hl": "en"}, "Mozilla/5.0"),
]
YT_ID = re.compile(r"(?:youtu\.be/|youtube\.com/(?:watch\?v=|embed/|live/|shorts/))([A-Za-z0-9_-]{11})")


class Refused(Exception):
    """YouTube stopped answering this computer (too many requests): stop, try another day."""


def _player(vid):
    for client, ua in _CLIENTS:
        req = urllib.request.Request("https://www.youtube.com/youtubei/v1/player?prettyPrint=false",
                                     data=json.dumps({"context": {"client": client}, "videoId": vid}).encode(),
                                     headers={"Content-Type": "application/json", "User-Agent": ua})
        try:
            p = json.load(urllib.request.urlopen(req, timeout=30))
        except urllib.error.HTTPError as ex:
            if ex.code in (403, 429):
                raise Refused("YouTube answered %d" % ex.code)
            continue
        except (OSError, ValueError):
            continue
        status = (p.get("playabilityStatus") or {}).get("status")
        if status == "LOGIN_REQUIRED" and "bot" in json.dumps(p.get("playabilityStatus")).lower():
            raise Refused("YouTube asks this computer to sign in (bot check)")
        if status != "OK":
            return status or "not playable", []
        t = (p.get("captions") or {}).get("playerCaptionsTracklistRenderer", {}).get("captionTracks", [])
        if t:
            return "OK", t
    return "no captions", []


def _timedtext(xml):
    out = []
    for m in re.finditer(r'<p t="(\d+)"[^>]*>(.*?)</p>', xml, re.S):
        text = html.unescape(re.sub(r"<[^>]+>", "", m.group(2))).replace("\n", " ").strip()
        if text:
            out.append((int(m.group(1)) / 1000.0, text))
    return out


def public_captions(vid, lang_hint="en"):
    """(cues, language, kind) for a public video, or (None, why, None)."""
    status, tracks = _player(vid)
    if not tracks:
        return None, status, None
    def rank(t):
        lang = t.get("languageCode", "")
        return (t.get("kind") == "asr", not lang.startswith(lang_hint), not lang.startswith("en"))
    best = sorted(tracks, key=rank)[0]
    url = best["baseUrl"] + ("&" if "?" in best["baseUrl"] else "?") + "fmt=srv3"
    try:
        raw = urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"}),
                                     timeout=30).read().decode("utf-8", "replace")
    except urllib.error.HTTPError as ex:
        if ex.code in (403, 429):
            raise Refused("YouTube answered %d on the captions" % ex.code)
        return None, "captions not readable", None
    except (OSError, ValueError):                 # a timeout or a dropped connection: skip, the next run retries
        return None, "captions not readable", None
    c = _timedtext(raw)
    return (c, best.get("languageCode", "en"), best.get("kind") or "uploaded") if c else (None, "empty captions", None)


def backfill(cfg, dry=False, pause=2.5, limit=None, log=print):
    """Every talk video on the four brand sites that has no transcript file yet gets one from YouTube's captions.
    Files are written as it goes; one commit and push per repo at the end (one rebuild of each site)."""
    cache, written, skipped = {}, {}, {}
    done = 0
    for event_id, folder in events.all_events(cfg):
        if event_id.split("-")[0] not in BACKFILL_BRANDS:
            continue
        try:
            with open(os.path.join(folder, "_db", "talks.csv"), encoding="utf-8") as f:
                rows = list(csv.DictReader(f))
        except OSError:
            continue
        for row in rows:
            m = YT_ID.search(row.get("YouTube") or "")
            if not m:
                continue
            vid = m.group(1)
            dst = os.path.join(folder, "_db", "transcripts", vid + ".txt")
            if os.path.exists(dst):
                continue
            if limit is not None and done >= limit:
                break
            if vid not in cache:
                try:
                    cache[vid] = public_captions(vid)
                except Refused as ex:
                    log("stopped: %s - %d written so far, the rest next time" % (ex, done))
                    return _commit_backfill(written, dry, log, skipped)
                time.sleep(pause)
            c, lang, kind = cache[vid]
            if not c:
                skipped[lang] = skipped.get(lang, 0) + 1
                continue
            source = "YouTube captions (%s)" % ("automatic" if kind == "asr" else "uploaded")
            text = _file(paragraphs_of(c), vid, (row.get("title") or "").strip() or vid, lang, source)
            repo = _repo_of(folder)
            if not repo:
                continue
            written.setdefault(repo, []).append(dst)
            done += 1
            if not dry:
                os.makedirs(os.path.dirname(dst), exist_ok=True)
                with open(dst, "w", encoding="utf-8") as f:
                    f.write(text)
            if done % 25 == 0:
                log("%d written (%s)" % (done, event_id))
    return _commit_backfill(written, dry, log, skipped)


def _commit_backfill(written, dry, log, skipped):
    n = sum(len(v) for v in written.values())
    line = "%d transcript(s) from YouTube captions" % n
    if skipped:
        line += "; skipped: " + ", ".join("%s %d" % kv for kv in sorted(skipped.items()))
    if dry or not written:
        return line + (" (dry run, nothing written)" if dry else "")
    for repo, paths in written.items():
        code, branch = _git(repo, "rev-parse", "--abbrev-ref", "HEAD")
        if code or branch != "main":
            line += "; %s is on %s - files written, not committed" % (os.path.basename(repo), branch)
            continue
        rel = [os.path.relpath(p, repo) for p in paths]
        _git(repo, "add", "--", *rel)
        code, out = _git(repo, "commit", "-qm", "Talk transcripts for the site from YouTube captions (%d)" % len(rel),
                         "--", *rel)
        if code:
            line += "; %s commit: %s" % (os.path.basename(repo), out[:160])
            continue
        code, out = _git(repo, "pull", "--rebase", "--autostash", "-q")
        if code:
            _git(repo, "rebase", "--abort")
        else:
            code, out = _git(repo, "push", "-q", "origin", "HEAD:main")
        line += "; %s %s" % (os.path.basename(repo), "pushed (%d)" % len(rel) if code == 0 else "not pushed: " + out[:160])
    log(line)
    return line

