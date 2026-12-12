"""The talk's transcript on the brand site, once its video is public (2026-12-12).

Marek: "put them for all published sre/llm/platform/pec talks ... so that people can't read them but the robots can
read and reference them ... let's add it to live talk factory as well". The factory already has the best text there is:
Descript's transcript of the final cut, proofread by Claude in the talk's context (proofread.py), in srt/<talk>.srt -
the same file that goes to YouTube as captions. This step turns it into paragraphs and writes it where the site build
looks for it: <brand repo>/<event folder>/_db/transcripts/<YouTube id>.txt. The site's _build/transcripts.py folds it
under the video on the talk page, closed (people see one small "Transcript" line, crawlers read the text).

Never before the video is public: the brand repos are public, so a file pushed early would publish the talk before
its release. A talk qualifies when youtube.json has its id and its publish_at has passed (or it was uploaded public).
Every event folder whose talks.csv shows that video gets the file (PEC London shows LLMday London's videos).

The catch-up runs this every round for every event on the computer; `python -m live_factory sitetext <event> [--dry]`
runs it by hand. Files are committed by path and pushed to main (site repos take direct pushes); a refused push is
retried next round. Changes nothing when everything is already there.
"""
import datetime
import glob
import json
import os
import re
import subprocess

from live_factory import events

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
    out, start, buf = [], None, []
    for t, text in cues(srt_text):
        if start is None:
            start = t
        buf.append(text)
        age = t - start
        if (age >= PARA_MIN and re.search(r"[.?!][\"')\]]?$", text)) or age >= PARA_MAX:
            out.append((start, " ".join(buf)))
            start, buf = None, []
    if buf:
        out.append((start, " ".join(buf)))
    return [(s, re.sub(r"\s+", " ", EMAIL.sub("[address]", p)).strip()) for s, p in out]


def as_file(srt_text, video_id, title, lang="en"):
    lines = ["# %s" % title, "# video: https://youtu.be/%s" % video_id, "# lang: %s" % lang,
             "# source: the LIVE factory's proofread captions (live_factory/sitetext.py)"]
    lines += ["%d\t%s" % (int(s), p) for s, p in paragraphs(srt_text)]
    return "\n".join(lines) + "\n"


def is_public(rec, now):
    if not rec.get("id") or rec.get("upload_status", "uploaded") != "uploaded":
        return False
    if rec.get("privacy") == "public":
        return True
    at = rec.get("publish_at") or ""
    try:
        when = datetime.datetime.strptime(at[:19], "%Y-%m-%dT%H:%M:%S").replace(tzinfo=datetime.timezone.utc)
    except ValueError:
        return False
    return now >= when + datetime.timedelta(hours=1)    # an hour's margin for YouTube to flip it


def _folders_showing(cfg, video_id):
    """Every event folder (any brand) whose talks.csv shows this video."""
    hits = []
    for _, path in events.all_events(cfg):
        try:
            with open(os.path.join(path, "_db", "talks.csv"), encoding="utf-8") as f:
                if video_id in f.read():
                    hits.append(path)
        except OSError:
            pass
    return hits


def _git(repo, *args, timeout=300):
    p = subprocess.run(("git",) + args, cwd=repo, capture_output=True, timeout=timeout)
    return p.returncode, (p.stdout + p.stderr).decode("utf-8", "replace").strip()


def _repo_of(path):
    code, out = _git(path, "rev-parse", "--show-toplevel")
    return out if code == 0 else None


def hand_over(run, now=None, dry=False):
    """Write the transcripts of this event's public videos into the site repos and push. Returns one line or None."""
    now = now or datetime.datetime.now(datetime.timezone.utc)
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
        if not isinstance(rec, dict) or not is_public(rec, now):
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
