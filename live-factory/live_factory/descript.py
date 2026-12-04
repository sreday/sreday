"""Thin client for the Descript API (https://docs.descriptapi.com, open beta since May 2026). A copy of the Conf42
factory's conf42/factory/factory/descript.py - keep fixes in step by hand.

The token comes from machine.read_token() and is never written anywhere by the factory. Every call returns parsed
JSON; jobs are polled until they stop.
"""
import os
import subprocess
import datetime
import time

import requests

BASE = "https://descriptapi.com/v1"
LIVE_UPLOADS = set()     # import jobs this process is uploading to right now; any other waiting import is an orphan


def token():
    from .machine import read_token
    t = read_token()
    if not t:
        raise RuntimeError("no Descript API token on this machine - run: python -m live_factory setup")
    return t


class _Progress:
    """File wrapper for the upload PUT: reports 'uploading 45% of 1.2 GB' every few seconds."""
    def __init__(self, f, size, on_progress):
        self.f, self.size, self.cb, self.sent, self.last = f, size, on_progress, 0, 0

    def __len__(self):
        return self.size

    def read(self, n=-1):
        chunk = self.f.read(n if n and n > 0 else 1024 * 1024)
        self.sent += len(chunk)
        if self.cb and (time.time() - self.last > 5 or self.sent >= self.size):
            self.last = time.time()
            pct = 100 * self.sent // max(self.size, 1)
            self.cb("uploading %d%% of %.0f MB" % (pct, self.size / 1e6), pct)
        return chunk


class Descript:
    def __init__(self):
        self.s = requests.Session()
        self.s.headers["Authorization"] = "Bearer " + token()
        self.on_wait = None                          # set per request: shows "Descript busy" waits in the app

    def call(self, method, path, **kw):
        waited, blips = 0, 0
        for attempt in range(1000):
            try:
                r = self.s.request(method, BASE + path, timeout=120, **kw)
            except requests.RequestException as ex:
                # a network blip: a read (GET) is asked again; a POST is not - it may have started a paid job
                if method != "GET" or blips >= 8:
                    raise RuntimeError("Descript %s %s: no answer (%s)" % (method, path, ex))
                blips += 1
                time.sleep(min(120, 10 * blips))
                continue
            if r.status_code == 429 and waited < 3600:                   # too many jobs at once: queue politely
                try:
                    pause = max(int(float(r.headers.get("Retry-After", 0) or 0)), 30)
                except ValueError:                                       # an HTTP date instead of seconds
                    pause = 60
                if waited == 0:
                    print("Descript 429 on %s %s: %s" % (method, path, r.text[:200]), flush=True)
                if self.on_wait:
                    self.on_wait("Descript is busy (too many jobs at once), waiting in line - %d min so far" % (waited // 60))
                pid = (kw.get("json") or {}).get("project_id")
                if pid and waited and waited % 120 < pause:     # every ~2 min in line: is the line blocked by an orphan?
                    try:
                        gone = self.cancel_orphan_uploads(pid)
                        if gone:
                            print("cancelled %d orphan Descript upload(s) blocking the project" % len(gone), flush=True)
                    except Exception as ex:
                        print("orphan check failed: %s" % ex, flush=True)
                time.sleep(pause)
                waited += pause
                continue
            if r.status_code >= 500 and attempt < 6 and not (method == "POST" and path == "/jobs/agent"):
                # hiccup on Descript's side - asked again, except the paid AI edit: a 5xx may have started it
                time.sleep(10 * (attempt + 1))
                continue
            if r.status_code == 402:
                raise RuntimeError("Descript says the plan is out of media minutes or AI credits (402)")
            if r.status_code >= 400:
                raise RuntimeError("Descript %s %s -> %s %s" % (method, path, r.status_code, r.text[:400]))
            return r
        raise RuntimeError("Descript %s %s kept failing (%s)" % (method, path, r.status_code))

    def json(self, method, path, **kw):
        return self.call(method, path, **kw).json()

    def wait(self, job_id, every=15, on_progress=None, hours=8):
        """Until the job ends; a job still running after `hours` is given up on (it never hangs a run forever)."""
        until = time.time() + hours * 3600
        while True:
            if time.time() > until:
                raise RuntimeError("Descript job %s still running after %d h - given up on" % (job_id, hours))
            j = self.json("GET", "/jobs/" + job_id)
            if j.get("job_state") != "running":
                res = j.get("result") or {}
                if res.get("status") != "success":
                    raise RuntimeError("Descript job %s failed: %s" % (job_id, str(res)[:400]))
                return j
            if on_progress and j.get("progress"):
                on_progress(j["progress"].get("label", ""), j["progress"].get("percent"))
            time.sleep(every)

    # ---- the calls the factory uses -------------------------------------------------------
    def find_project(self, name):
        for p in self.json("GET", "/projects", params={"name": name, "limit": 100}).get("data", []):
            if p.get("name") == name:
                return p["id"]
        return None

    def cancel_orphan_uploads(self, project_id):
        """Descript runs ONE job per project at a time. An import whose file never arrives (its run was stopped, or
        Descript created the job but answered with an error so the file was never sent) waits forever and blocks
        every later job (429 "A job is already running for this project") - cancel those. Imports this process is
        uploading to (LIVE_UPLOADS) and ones younger than 2 minutes are left alone."""
        gone, now = [], datetime.datetime.now(datetime.timezone.utc)
        for j in self.json("GET", "/jobs", params={"project_id": project_id, "limit": 50}).get("data", []):
            created = j.get("created_at") or ""
            age = (now - datetime.datetime.fromisoformat(created.replace("Z", "+00:00"))).total_seconds() if created else 1e9
            if (j.get("job_state") == "running" and (j.get("progress") or {}).get("waiting_for_uploads")
                    and j["job_id"] not in LIVE_UPLOADS and age > 120):
                self.call("DELETE", "/jobs/" + j["job_id"])
                gone.append(j["job_id"])
        return gone

    def project(self, project_id):
        return self.json("GET", "/projects/" + project_id)

    def import_file(self, path, key, project_id=None, project_name=None, on_progress=None, media_name=None,
                    language=None):
        """Upload one local video as its own composition named `key`; returns (project_id, composition_id, job).
        media_name defaults to key; a re-upload uses a fresh one so it never collides with a broken earlier file."""
        size = os.path.getsize(path)
        ctype = "video/quicktime" if path.lower().endswith(".mov") else "video/mp4"
        ext = os.path.splitext(path)[1].lower() or ".mp4"
        # the media name always ends in the file's real extension: Descript reads the type from the name, and a dot in
        # a speaker's name ("Funmilade A. Lesi") made it guess ". Lesi" - "invalid or unsupported media" (LLMday SF)
        media = media_name or key
        if not media.lower().endswith(ext):
            media += ext
        body = {"add_media": {media: {"content_type": ctype, "file_size": size}},
                "add_compositions": [{"name": key, "clips": [{"media": media}]}]}
        if language:                                     # ISO 639-1 ("pt"); without it Descript detects the language
            body["add_media"][media]["language"] = language
        if project_id:
            body["project_id"] = project_id
        else:
            body["project_name"] = project_name
        self.on_wait = on_progress
        try:
            j = self.json("POST", "/jobs/import/project_media", json=body)
        except RuntimeError as ex:
            if " 409 " not in str(ex) or "already exists" not in str(ex):
                raise
            old = media
            media = "%s (%s)%s" % (key, time.strftime("%H%M%S"), ext)   # the earlier, failed upload keeps the old name
            body["add_media"] = {media: body["add_media"].pop(old)}
            body["add_compositions"][0]["clips"][0]["media"] = media
            j = self.json("POST", "/jobs/import/project_media", json=body)
        url = j["upload_urls"][media]["upload_url"]
        LIVE_UPLOADS.add(j["job_id"])
        try:
            with open(path, "rb") as f:
                r = requests.put(url, data=_Progress(f, size, on_progress),
                                 headers={"Content-Type": "application/octet-stream"}, timeout=6 * 3600)
            if r.status_code >= 300:
                raise RuntimeError("upload of %s failed: %s %s" % (key, r.status_code, r.text[:200]))
            # ours until the import ends: Descript says "waiting for uploads" for a while after the last byte, and
            # another talk's orphan check cancelled it then (SREday Campinas 2026 Q4)
            done = self.wait(j["job_id"], 10, on_progress)
        finally:
            LIVE_UPLOADS.discard(j["job_id"])
        comps = done["result"].get("created_compositions") or []
        if not comps:
            raise RuntimeError("Descript imported %s but made no composition" % key)
        return done["project_id"], comps[0]["id"], done

    def start_edit(self, project_id, composition_id, prompt, on_progress=None):
        """The AI edit started (it is paid from here on); returns its job id - wait() on it, now or after a restart."""
        self.on_wait = on_progress
        j = self.json("POST", "/jobs/agent", json={"project_id": project_id, "composition_id": composition_id, "prompt": prompt})
        return j["job_id"]

    def edit(self, project_id, composition_id, prompt, on_progress=None):
        return self.wait(self.start_edit(project_id, composition_id, prompt, on_progress), 20, on_progress)

    def publish(self, project_id, composition_id, resolution, access, on_progress=None):
        self.on_wait = on_progress
        j = self.json("POST", "/jobs/publish", json={"project_id": project_id, "composition_id": composition_id,
                                                      "media_type": "Video", "resolution": resolution, "access_level": access})
        return self.wait(j["job_id"], 20, on_progress)

    def chapters(self, project_id, composition_id, name, on_progress=None, title=None, title_room=None, language=None):
        """YouTube chapters from Descript's AI editor, without touching the composition. Returns (text, job result)."""
        prompt = ('Generate YouTube chapters for the composition "%s" only. Do NOT change the composition, its script, '
                  'media or any setting, and do not touch any other composition. Reply with ONLY the chapter list, one '
                  'chapter per line, formatted as M:SS Title (H:MM:SS past one hour), timed to this composition as it '
                  'plays now. The first chapter starts at 0:00, chapters are at least 10 seconds apart, about one every 1 to 2 '
                  'minutes (8 to 20 chapters), short descriptive titles of 2 to 5 words - the first one like "Welcome '
                  'and Intro", the last one like "Wrap Up" or "Key Takeaways" - no numbering, no extra text.' % name)
        if language:
            prompt += " The talk is in %s: write the chapter titles in %s too." % (language, language)
        if title and title_room:
            prompt += (' After the chapters add ONE more line: TITLE: followed by this talk title shortened to at most %d '
                       'characters (count them), keeping its hook and key terms, no quotes, no speaker name: "%s"'
                       % (title_room, title))
        self.on_wait = on_progress
        j = self.json("POST", "/jobs/agent", json={"project_id": project_id, "composition_id": composition_id,
                                                     "prompt": prompt})
        res = self.wait(j["job_id"], 10, on_progress)["result"]
        return str(res.get("agent_response") or ""), res

    def srt(self, project_id, composition_id):
        return self.call("POST", "/export/transcript", json={"project_id": project_id, "composition_id": composition_id,
                                                             "format": "srt", "include_speaker_labels": "off"}).content
