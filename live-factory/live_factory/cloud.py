"""The YouTube upload handed to GitHub when the laptop's part is done (Marek 2026-11-29, LLMday London 2026 Q4: YouTube's
day was full and "offset this from this machine I'm travelling soon"; then "set this up in a way to go automatic").

When `ship` meets YouTube's daily limit and every approved talk is finished and checked, the factory:
  1. copies the event's state (state.json, cuts.json, srt/, youtube.json ...) into events/<event id>/ of the private
     repo (settings cloud.repo, default sreday/live-factory-cloud; a clone next to the brand repos), with the cloud's
     own code from live-factory/cloud/ (the workflow, cloud_upload.py), and pushes it;
  2. puts the final videos in that repo's release named after the event (private; each asset's label keeps the
     factory's file name);
  3. marks the laptop's cuts.json "youtube_elsewhere" - from then on this computer uploads nothing for the event.
The repo's workflow (08:10 and 20:10 UTC) does the YouTube pass with the brand's sign-in from the secret
YOUTUBE_<BRAND> and commits youtube.json back; the catch-up brings it home (bring_home) so the links, the report and
the sheet step work on the laptop as if it had uploaded them.

Not handed off (the laptop keeps waiting for the next YouTube day, as before): the cloud is switched off (cloud.handoff
false), the repo has no sign-in for the brand (`gh secret set YOUTUBE_<BRAND> -R <repo> < ~/.live-factory/youtube/
<brand>.json` once per brand - the person runs it), a talk is still not finished or checked, gh/git not working.
"""
import glob
import json
import os
import shutil
import subprocess

from . import events

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))      # live-factory/
CODE = os.path.join(HERE, "cloud")                                     # what the cloud repo runs
MARK = "the cloud job"


def settings_of(cfg):
    c = cfg.get("cloud") or {}
    return {"handoff": c.get("handoff", True), "repo": str(c.get("repo") or "sreday/live-factory-cloud")}


def clone_dir(cfg):
    return os.path.join(events.github_root(cfg), settings_of(cfg)["repo"].split("/")[-1])


def secret_name(brand):
    return "YOUTUBE_" + brand.upper()


def _run(cmd, cwd=None, timeout=3600):
    if cmd and cmd[0] == "git":   # by its full path where it is not on the PATH (PowerShell, scheduled tasks on Windows)
        cmd = [shutil.which("git") or (r"C:\Program Files\Git\cmd\git.exe" if os.name == "nt" else "git")] + list(cmd[1:])
    try:
        p = subprocess.run(cmd, cwd=cwd, capture_output=True, timeout=timeout)
    except FileNotFoundError:  # gh (or git) not installed: a failed call, not a crash - the run stays on the laptop
        return 127, "", "%s is not installed" % cmd[0]
    return p.returncode, (p.stdout or b"").decode("utf-8", "replace"), (p.stderr or b"").decode("utf-8", "replace")


def is_handed_off(run):
    return str(run.cuts().get("youtube_elsewhere") or "").startswith(MARK)


def secrets(repo):
    """The secret names the cloud repo has, or None when gh can't tell (not signed in, offline)."""
    code, out, _ = _run(["gh", "secret", "list", "-R", repo], timeout=60)
    return None if code else {line.split("\t")[0].strip() for line in out.splitlines() if line.strip()}


def not_ready(run):
    """Why the laptop's part is not done yet ([] = ready): an approved talk not finished, not checked, or its final
    video missing."""
    approved = {c["key"] for c in run.cuts()["cuts"] if c.get("approved")}
    why = []
    for key in sorted(approved):
        t = run.state["talks"].get(key) or {}
        if not t.get("finished"):
            why.append("%s not finished" % key)
        elif not t.get("selfcheck_ok"):
            why.append("%s not passed the selfcheck" % key)
        elif not os.path.exists(run.final_path(key)):
            why.append("%s has no final video" % key)
    return why


def _clone(cfg):
    repo, d = settings_of(cfg)["repo"], clone_dir(cfg)
    if not os.path.isdir(os.path.join(d, ".git")):
        code, _, err = _run(["gh", "repo", "clone", repo, d], timeout=600)
        if code:
            raise RuntimeError("cannot clone %s: %s" % (repo, err.strip()[:200]))
    code, _, err = _run(["git", "pull", "-q", "--rebase", "--autostash"], cwd=d, timeout=600)
    if code:
        raise RuntimeError("git pull in %s failed: %s" % (d, err.strip()[:200]))
    return d


def _where(run):
    """Where the cloud finds the event's site folder: the brand repo (owner/name, its folder name) and the event's
    folder inside it."""
    repo_dir = events.brand_repo(run.cfg, run.ev["brand"])
    code, url, _ = _run(["git", "remote", "get-url", "origin"], cwd=repo_dir, timeout=30)
    slug = url.strip().rstrip("/").removesuffix(".git").split("github.com")[-1].lstrip(":/") if not code else ""
    return {"repo": slug, "dir": "website" if repo_dir == events.REPO else os.path.basename(repo_dir),
            "folder": os.path.relpath(run.ev["path"], repo_dir).replace(os.sep, "/")}


def handoff(run):
    """(True, line) when the upload is the cloud's now; (False, line) when the laptop keeps it (the line says why)."""
    cfg, ev = run.cfg, run.ev
    s = settings_of(cfg)
    if not s["handoff"]:
        return False, "cloud: switched off (settings cloud.handoff) - waiting here for YouTube's next day"
    if is_handed_off(run):
        return True, "cloud: already handed to %s" % s["repo"]
    why = not_ready(run)
    if why:
        return False, "cloud: not handed off, the work here is not done - %s" % "; ".join(why[:5])
    have = secrets(s["repo"])
    if have is None:
        return False, "cloud: not handed off - gh can't read %s (signed in? online?)" % s["repo"]
    if secret_name(ev["brand"]) not in have:
        return False, ("cloud: not handed off - %s has no %s sign-in yet; once: gh secret set %s -R %s < "
                       "~/.live-factory/youtube/%s.json" % (s["repo"], ev["brand"], secret_name(ev["brand"]), s["repo"],
                                                            ev["brand"]))
    try:
        d = _clone(cfg)
        # the cloud's code, always the factory's current copy
        shutil.copytree(CODE, d, dirs_exist_ok=True)
        dst = os.path.join(d, "events", ev["id"])
        os.makedirs(dst, exist_ok=True)
        for name in ("state.json", "youtube.json", "YouTube items.txt", "ship report.md"):
            p = os.path.join(run.dir, name)
            if os.path.exists(p):
                shutil.copy2(p, os.path.join(dst, name))
        if os.path.isdir(run.srt_dir):
            shutil.copytree(run.srt_dir, os.path.join(dst, os.path.basename(run.srt_dir)), dirs_exist_ok=True)
        cuts = run.cuts()
        cuts.pop("youtube_elsewhere", None)
        with open(os.path.join(dst, "cuts.json"), "w", encoding="utf-8") as f:
            json.dump(cuts, f, indent=1, ensure_ascii=False)
        with open(os.path.join(dst, "where.json"), "w", encoding="utf-8") as f:
            json.dump(_where(run), f, indent=1)
        _run(["git", "add", "-A"], cwd=d)
        if _run(["git", "diff", "--cached", "--quiet"], cwd=d)[0]:
            code, _, err = _run(["git", "commit", "-qm", "%s: handed over for the YouTube upload" % ev["title"]], cwd=d)
            if code:
                raise RuntimeError("git commit: " + err.strip()[:200])
        code, _, err = _run(["git", "push", "-q", "origin", "HEAD:main"], cwd=d, timeout=600)
        if code:
            raise RuntimeError("git push: " + err.strip()[:200])
        # the finals, in the release named after the event
        tag = ev["id"]
        if _run(["gh", "release", "view", tag, "-R", s["repo"]], timeout=60)[0]:
            code, _, err = _run(["gh", "release", "create", tag, "-R", s["repo"], "--title", "%s finals" % ev["title"],
                                 "--notes", "Final videos for the cloud YouTube upload."], timeout=120)
            if code:
                raise RuntimeError("gh release create: " + err.strip()[:200])
        finals = sorted(glob.glob(os.path.join(run.final_dir, "*.mp4")))
        for attempt in range(3):
            code, out, err = _run(["gh", "api", "repos/%s/releases/tags/%s" % (s["repo"], tag), "--jq",
                                   "[.assets[] | {label, size}]"], timeout=60)
            up = {a["label"]: a["size"] for a in json.loads(out or "[]")} if not code else {}
            todo = [f for f in finals if up.get(os.path.basename(f)) != os.path.getsize(f)]
            if not todo:
                break
            for f in todo:
                _run(["gh", "release", "upload", tag, "-R", s["repo"], "--clobber", "%s#%s" % (f, os.path.basename(f))])
        else:
            raise RuntimeError("%d final video(s) did not reach the release" % len(todo))
        # from now on this computer uploads nothing for the event (ytupload.event_pass)
        backup = run.cuts_path + ".bak-before-cloud"
        if not os.path.exists(backup):
            shutil.copy2(run.cuts_path, backup)
        with open(run.cuts_path, encoding="utf-8") as f:
            data = json.load(f)
        data["youtube_elsewhere"] = "%s (github.com/%s)" % (MARK, s["repo"])
        tmp = run.cuts_path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=1, ensure_ascii=False)
        os.replace(tmp, run.cuts_path)
    except Exception as ex:                              # noqa: BLE001 - the laptop keeps the upload
        return False, "cloud: not handed off - %s" % str(ex)[:300]
    return True, ("cloud: handed to github.com/%s - %d final video(s) there; it uploads at 08:10 and 20:10 UTC, this "
                  "computer can close" % (s["repo"], len(finals)))


def bring_home(run):
    """The cloud's youtube.json (and report) back into the work folder; a line, or None when nothing changed."""
    d = clone_dir(run.cfg)
    try:
        _clone(run.cfg)
    except Exception as ex:                              # noqa: BLE001
        return "cloud: links not fetched - %s" % str(ex)[:200]
    src = os.path.join(d, "events", run.ev["id"])
    got = os.path.join(src, "youtube.json")
    if not os.path.exists(got):
        return None
    mine = os.path.join(run.dir, "youtube.json")
    new = open(got, encoding="utf-8").read()
    if os.path.exists(mine) and open(mine, encoding="utf-8").read() == new:
        return None
    if os.path.exists(mine):
        shutil.copy2(mine, mine + ".bak-before-cloud-links")
    tmp = mine + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        f.write(new)
    os.replace(tmp, mine)
    if os.path.exists(os.path.join(src, "ship report.md")):
        shutil.copy2(os.path.join(src, "ship report.md"), os.path.join(run.dir, "ship report.md"))
    done = json.loads(new)
    up = sum(1 for k, r in done.items() if not k.startswith("_") and isinstance(r, dict) and r.get("id"))
    return "cloud: %d video(s) on YouTube, links brought home" % up


def doctor_line(cfg):
    """(ok, text) for doctor: which brands the cloud can upload for."""
    s = settings_of(cfg)
    if not s["handoff"]:
        return True, "off (settings cloud.handoff)"
    have = secrets(s["repo"])
    if have is None:
        return False, "gh can't read %s" % s["repo"]
    brands = [b for b in events.brands(cfg) if secret_name(b) in have]
    missing = [b for b in ("sreday", "llmday", "platformday") if secret_name(b) not in have]
    text = "%s: %s" % (s["repo"], ", ".join(brands) or "no brand")
    if missing:
        text += "; to add once: " + "; ".join("gh secret set %s -R %s < ~/.live-factory/youtube/%s.json" % (
            secret_name(b), s["repo"], b) for b in missing)
    return not missing, text
