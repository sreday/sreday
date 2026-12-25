"""YouTube upload for the LIVE factory (Marek 2026-11-27: "automate the rest of the process, up to the video upload,
changing all info, putting thumbnail, adding to the playlist, and scheduling (private to public) exactly 5 weeks
after the conference"). Ported from the Conf42 cloud factory (conf42 src/factory/factory/ytupload.py), which has
done it since 2026-11-13.

Per finished talk, once (the video id lands in <work folder>/youtube.json first; a later pass never uploads it again):
  1. videos.insert, resumable: the final -14 LUFS MP4, title + description from youtube.block() (the event line, the
     ticket and CFP links, the chapters), tags (brand, event, city), Science & Technology, not for kids. PRIVATE with
     publishAt = the event day + 35 days at 09:00 in the event city's time zone (release_at); an event whose release
     is already past goes up public.
  2. thumbnails.set: the talk's 1280x720 thumbnail the website draws (/<event>/teasers/<speaker>.png), as JPEG when
     the PNG is over YouTube's 2 MB.
  3. captions.insert: the talk's SRT from Descript (trimmed to the final video).
  4. playlistItems.insert into the event's playlist ("SREday Dallas 2026 Q4"; made public when it doesn't exist - the
     videos are private until the release, so nothing shows early), kept in the event page's order.
What could not be finished (the day's quota, YouTube refusing a thumbnail) is tried again on the next pass.

Quota (2026-11): uploads have their own bucket (100 a day); thumbnail 50, captions 400, playlist 50, a status read
1, of 10,000 units a day. Since 2026-11-02 unaudited projects' uploads are no longer forced private.

Auth: ~/.live-factory/youtube/<brand>.json = {"client_id", "client_secret", "refresh_token", "channel_id"} (this computer only,
outside every repo), made once per channel with `python -m live_factory youtube-login <brand> <client_secret.json>` by the
person, in the browser - picking the brand's channel on Google's account screen. Every pass checks that the token's
channel is the brand's (settings youtube.channels, and the @handle of the event's youtube_url) and refuses otherwise.
"""
import datetime
import io
import json
import os
import re
import time
import urllib.parse

import requests

from . import events, language, youtube

TOKEN_URL = "https://oauth2.googleapis.com/token"
API = "https://www.googleapis.com/youtube/v3"
UPLOAD = "https://www.googleapis.com/upload/youtube/v3"
SCOPES = "https://www.googleapis.com/auth/youtube.upload https://www.googleapis.com/auth/youtube.force-ssl"
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


class QuotaExceeded(RuntimeError):
    pass


def token_path(brand):
    """In the user's own folder, not in a checkout: it outlives worktrees and re-clones (~/.live-factory/youtube/)."""
    return os.path.join(os.path.expanduser("~"), ".live-factory", "youtube", "%s.json" % brand)


def has_token(brand):
    return os.path.exists(token_path(brand))


# Conf42's own Google Cloud project (conf42-youtube-uploads). YouTube's daily allowance is per project; until
# 2026-11-30 this factory signed in with the Conf42 factory's client and the two used each other's allowance up
# (Marek: "disconnect conf42 for a new setup so they don't step on each other's toes ever again"). The in-person
# brands keep their own project; a sign-in or pass with a Conf42 client is refused.
CONF42_PROJECT = "703911616522"


def project_of(c):
    """A Google OAuth client id starts with its Google Cloud project number."""
    return str((c or {}).get("client_id") or "").split("-")[0]


def refuse_conf42(c):
    if project_of(c) == CONF42_PROJECT:
        raise RuntimeError("YouTube: this OAuth client is Conf42's (project %s) - SREday/LLMday/PLATFORMday never "
                           "use Conf42's YouTube allowance; sign in with the in-person brands' own client" % CONF42_PROJECT)


class YouTube:
    def __init__(self, creds):
        refuse_conf42(creds)
        self.c = creds
        self.token, self.at = None, 0

    @classmethod
    def for_brand(cls, brand):
        p = token_path(brand)
        if not os.path.exists(p):
            raise LookupError("no YouTube sign-in for %s on this computer - the person runs once: python -m live_factory "
                              "youtube-login %s <client_secret.json>" % (brand, brand))
        with open(p, encoding="utf-8") as f:
            return cls(json.load(f))

    def auth(self):
        if self.token and time.time() - self.at < 45 * 60:
            return self.token
        r = requests.post(TOKEN_URL, data={"client_id": self.c["client_id"], "client_secret": self.c["client_secret"],
                                           "refresh_token": self.c["refresh_token"], "grant_type": "refresh_token"},
                          timeout=60)
        if r.status_code != 200:
            raise RuntimeError("YouTube sign-in failed (%s) - the refresh token may be revoked: run youtube-login again"
                               % r.text[:200])
        self.token, self.at = r.json()["access_token"], time.time()
        return self.token

    def call(self, method, url, **kw):
        r = None
        headers, timeout = kw.pop("headers", None) or {}, kw.pop("timeout", 120)   # once: a retry keeps them
        for attempt in range(5):
            h = dict(headers, Authorization="Bearer " + self.auth())
            try:
                r = requests.request(method, url, headers=h, timeout=timeout, **kw)
            except requests.RequestException:
                if attempt == 4:
                    raise
                time.sleep(3 * 2 ** attempt)
                continue
            if r.status_code in (500, 502, 503, 504):
                time.sleep(3 * 2 ** attempt)
                continue
            if r.status_code == 401 and attempt == 0:
                self.token = None
                continue
            return r
        return r

    def channel(self):
        r = self.call("GET", API + "/channels", params={"part": "id,snippet", "mine": "true"})
        if r.status_code != 200:
            raise RuntimeError("YouTube: cannot read the channel (%s)" % r.text[:200])
        items = r.json().get("items") or []
        if not items:
            raise RuntimeError("YouTube: the sign-in has no channel")
        return items[0]

    def check_channel(self, want_id=None, want_handle=None):
        """The signed-in channel must be exactly the brand's: its id (settings / the login) and, when the event names
        one, its @handle. Never upload elsewhere."""
        ch = self.channel()
        want_id = want_id or self.c.get("channel_id")
        handle = (ch["snippet"].get("customUrl") or "").lower().lstrip("@")
        if not want_id:
            raise RuntimeError("YouTube: no channel id for this brand - refusing to upload anywhere")
        if ch["id"] != want_id or (want_handle and handle and handle != want_handle.lower().lstrip("@")):
            raise RuntimeError("YouTube: signed in to %s (%s, @%s), not the brand's channel %s%s - nothing uploaded" % (
                ch["snippet"].get("title"), ch["id"], handle, want_id, " (@%s)" % want_handle if want_handle else ""))
        return ch

    def upload(self, path, body, note=None):
        """Resumable videos.insert; resumes from YouTube's offset after a dropped chunk. Returns the video id."""
        size = os.path.getsize(path)
        r = self.call("POST", UPLOAD + "/videos", params={"uploadType": "resumable", "part": "snippet,status"},
                      json=body, headers={"X-Upload-Content-Type": "video/mp4", "X-Upload-Content-Length": str(size)})
        if r.status_code in (403, 429) and ("quota" in r.text.lower() or "uploadlimit" in r.text.lower()):
            raise QuotaExceeded(r.text[:200])
        if r.status_code != 200 or "Location" not in r.headers:
            raise RuntimeError("YouTube upload refused: HTTP %d %s" % (r.status_code, r.text[:300]))
        url, sent, chunk, fails = r.headers["Location"], 0, 32 << 20, 0
        with open(path, "rb") as f:
            while True:
                f.seek(sent)
                data = f.read(chunk)
                end = sent + len(data) - 1
                try:
                    r = requests.put(url, data=data, timeout=600, headers={"Authorization": "Bearer " + self.auth(),
                                     "Content-Range": "bytes %d-%d/%d" % (sent, end, size)})
                except requests.RequestException:
                    r = None
                if r is not None and r.status_code in (200, 201):
                    return r.json()["id"]
                if r is not None and r.status_code == 308:
                    rg = r.headers.get("Range")
                    got = int(rg.split("-")[1]) + 1 if rg else 0
                    fails = 0 if got > sent else fails + 1     # no progress: counted as a failure, not looped on
                    sent = got
                    if fails > 8:
                        raise RuntimeError("YouTube upload makes no progress")
                    if note:
                        note("youtube: %s %.0f%%" % (os.path.basename(path), 100.0 * sent / size))
                    continue
                fails += 1
                if fails > 8:
                    raise RuntimeError("YouTube upload kept failing (%s)" % (r.text[:200] if r is not None else "network"))
                time.sleep(min(120, 5 * 2 ** fails))
                try:
                    q = requests.put(url, timeout=60, headers={"Authorization": "Bearer " + self.auth(),
                                                               "Content-Range": "bytes */%d" % size})
                except requests.RequestException:
                    continue
                if q.status_code in (200, 201):
                    return q.json()["id"]
                rg = q.headers.get("Range") if q.status_code == 308 else None
                sent = int(rg.split("-")[1]) + 1 if rg else 0

    def thumbnail(self, video_id, data, mime):
        r = self.call("POST", UPLOAD + "/thumbnails/set", params={"videoId": video_id, "uploadType": "media"},
                      data=data, headers={"Content-Type": mime})
        return r.status_code == 200, r.text[:200]

    def captions(self, video_id, srt_text, lang="en"):
        meta = {"snippet": {"videoId": video_id, "language": language.YOUTUBE.get(lang, lang),
                            "name": {"en": "English", "pt": "Português"}.get(lang, lang), "isDraft": False}}
        boundary = "livefactory"
        body = ("--%s\r\nContent-Type: application/json; charset=UTF-8\r\n\r\n%s\r\n--%s\r\nContent-Type: "
                "application/octet-stream\r\n\r\n" % (boundary, json.dumps(meta), boundary)).encode() + \
            srt_text.encode("utf-8") + ("\r\n--%s--" % boundary).encode()
        r = self.call("POST", UPLOAD + "/captions", params={"part": "snippet", "uploadType": "multipart"}, data=body,
                      headers={"Content-Type": "multipart/related; boundary=" + boundary})
        return r.status_code == 200, r.text[:200]

    def playlists(self):
        out, page = [], None
        while True:
            params = {"part": "id,snippet,status,contentDetails", "mine": "true", "maxResults": 50}
            if page:
                params["pageToken"] = page
            r = self.call("GET", API + "/playlists", params=params)
            if r.status_code != 200:
                raise RuntimeError("playlists: %s" % r.text[:200])
            d = r.json()
            out += d.get("items", [])
            page = d.get("nextPageToken")
            if not page:
                return out

    def playlist(self, title, ev=None):
        """The event's playlist (pick_playlist: the exact title, else the one with the event's brand, city, year and
        quarter in its title - the team names some by hand, "SREday London Q1 2026"), else made public.
        Returns (id, made)."""
        hit = pick_playlist(self.playlists(), title, ev)
        if hit:
            return hit, False
        r = self.call("POST", API + "/playlists", params={"part": "snippet,status"},
                      json={"snippet": {"title": title}, "status": {"privacyStatus": "public"}})
        if r.status_code != 200:
            raise RuntimeError("playlist: %s" % r.text[:200])
        return r.json()["id"], True

    def add_to_playlist(self, playlist_id, video_id):
        r = self.call("POST", API + "/playlistItems", params={"part": "snippet"},
                      json={"snippet": {"playlistId": playlist_id,
                                        "resourceId": {"kind": "youtube#video", "videoId": video_id}}})
        return r.status_code == 200, r.text[:200]

    def playlist_items(self, playlist_id):
        """[(item id, video id, added at)] in the playlist's position order."""
        out, page = [], None
        while True:
            params = {"part": "snippet", "playlistId": playlist_id, "maxResults": 50}
            if page:
                params["pageToken"] = page
            r = self.call("GET", API + "/playlistItems", params=params)
            if r.status_code != 200:
                raise RuntimeError("playlist items: %s" % r.text[:200])
            d = r.json()
            out += [(i["id"], i["snippet"]["resourceId"].get("videoId"), i["snippet"].get("publishedAt") or "")
                    for i in d.get("items", [])]
            page = d.get("nextPageToken")
            if not page:
                return out

    def remove_item(self, item_id):
        r = self.call("DELETE", API + "/playlistItems", params={"id": item_id})
        return r.status_code in (200, 204), r.text[:200]

    def status(self, video_id):
        r = self.call("GET", API + "/videos", params={"part": "status,snippet,processingDetails", "id": video_id})
        items = (r.json().get("items") or []) if r.status_code == 200 else []
        return items[0] if items else None

    def delete(self, video_id):
        r = self.call("DELETE", API + "/videos", params={"id": video_id})
        return r.status_code in (200, 204), r.text[:200]

    def publish(self, video_id, status):
        """A private video goes public now. status: what YouTube says of it today - an update replaces the whole part, so
        what the video has is sent back with it; its date (publishAt) is not, which takes it off. (ok, why)"""
        keep = {k: status[k] for k in ("license", "embeddable", "publicStatsViewable", "selfDeclaredMadeForKids",
                                       "containsSyntheticMedia") if k in status}
        r = self.call("PUT", API + "/videos", params={"part": "status"},
                      json={"id": video_id, "status": dict(keep, privacyStatus="public")})
        ok = r.status_code == 200 and (r.json().get("status") or {}).get("privacyStatus") == "public"
        return ok, "" if ok else r.text[:200]

    def retire(self, video_id, pointer):
        """A public video replaced by a better one stays reachable (links people shared keep working) but steps
        aside: unlisted, and its description starts with the pointer line. (ok, why)"""
        st = self.status(video_id)
        if not st:
            return False, "its status could not be read"
        sn = st.get("snippet") or {}
        desc = sn.get("description") or ""
        if not desc.startswith(pointer):
            desc = clean_text(pointer + "\n\n" + desc, 4900)
        body = {"id": video_id,
                "snippet": {k: v for k, v in {"title": sn.get("title"), "description": desc,
                                              "categoryId": sn.get("categoryId") or "28", "tags": sn.get("tags"),
                                              "defaultLanguage": sn.get("defaultLanguage")}.items() if v},
                "status": {"privacyStatus": "unlisted", "selfDeclaredMadeForKids": False, "embeddable": True}}
        r = self.call("PUT", API + "/videos", params={"part": "snippet,status"}, json=body)
        return r.status_code == 200, r.text[:200]


# ---- the parts that need no network (tested offline) -------------------------------------------------------------

def _norm(t):
    import unicodedata
    t = unicodedata.normalize("NFKD", str(t)).encode("ascii", "ignore").decode().lower()
    return " ".join(re.sub(r"[^a-z0-9]+", " ", t).split())


def clean_text(s, limit):
    """YouTube refuses < and > in titles and descriptions; titles <= 100 chars, descriptions <= 5000 bytes."""
    s = s.replace("<", "‹").replace(">", "›")
    if limit == 100:
        return s[:100]
    b = s.encode("utf-8")
    if len(b) <= limit:
        return s
    return b[:limit].decode("utf-8", "ignore").rsplit("\n", 1)[0]


def handle_of(url):
    """'https://www.youtube.com/@sreday' -> 'sreday' (None when the link names no handle)."""
    m = re.search(r"youtube\.com/@([\w.-]+)", str(url or ""))
    return m.group(1) if m else None


def _zone(name):
    try:
        from zoneinfo import ZoneInfo
        return ZoneInfo(name)
    except Exception:                                    # noqa: BLE001 - no tzdata: the offset fallback
        return None


def release_at(ev, cfg):
    """(UTC datetime, note) when the talk videos go public: the event's first day + release_days (35: "exactly 5
    weeks after the conference") at release_time (09:00) in the city's own time zone - youtube.timezones (an IANA
    name per city, so a change to/from summer time between the event and the release is right), else the UTC offset
    of the event's start_time (note says so). A metadata.yml `video_release` (ISO time) can bring it forward, never to
    a later day - Marek 2026-12-25: "it's always 5 weeks after the conference date, not after upload date. So an event
    that waits months to be uploaded, jumps straight in"."""
    yt = cfg.get("youtube") or {}
    own = None
    if ev.get("video_release"):
        own = datetime.datetime.fromisoformat(str(ev["video_release"]).replace("Z", "+00:00"))
        own = (own if own.tzinfo else own.replace(tzinfo=datetime.timezone.utc)).astimezone(datetime.timezone.utc)
    if not ev.get("start_time"):
        if own:
            return own, "video_release in metadata.yml"
        raise ValueError("%s has no start_time in metadata.yml" % ev.get("title"))
    start = datetime.datetime.fromisoformat(ev["start_time"])
    day = start.date() + datetime.timedelta(days=int(yt.get("release_days") or 35))
    hh, mm = [int(x) for x in str(yt.get("release_time") or "09:00").split(":")]
    zones = {str(k).lower(): v for k, v in (yt.get("timezones") or {}).items()}
    zname = zones.get(str(ev.get("city") or "").lower())
    tz = _zone(zname) if zname else None
    note = ""
    if tz is None:
        tz = start.tzinfo or datetime.timezone.utc
        note = ("no time zone for %s in settings youtube.timezones - %02d:%02d at the event's UTC offset (%s); summer "
                "time may move it an hour" % (ev.get("city"), hh, mm, start.strftime("%z") or "UTC"))
    if own and own.astimezone(tz).date() <= day:
        return own, "video_release in metadata.yml"
    if own:
        note = "video_release in metadata.yml is later than five weeks after the event - not taken"
    local = datetime.datetime.combine(day, datetime.time(hh, mm), tzinfo=tz)
    return local.astimezone(datetime.timezone.utc), note


def release_plan(ev, cfg, now=None):
    """(privacy, publish_at or None, note): private + YouTube publishes it at the release; public when that's past."""
    now = now or datetime.datetime.now(datetime.timezone.utc)
    when, note = release_at(ev, cfg)
    if when > now + datetime.timedelta(minutes=15):
        return "private", when, note
    return "public", None, note


def release(ev, cfg, yt=None, now=None, dry=False):
    """The event's videos that are still private go public now, once its five weeks are over. No run needs it: YouTube
    opens a video by itself at its date, and an event uploaded late goes up public. It is for videos that went up
    private with a later date than the rule gives (SREday Hyderabad 2026 Q2, 2026-12-25). The videos are the ones the
    event's website links (talks.csv); a public or unlisted one, or one on another channel, stays as it is. 51 units a
    video. Returns (log lines, how many should be public and are not)."""
    from . import sitepush
    when, _ = release_at(ev, cfg)
    if when > (now or datetime.datetime.now(datetime.timezone.utc)):
        return ["youtube: %s opens on %s UTC, five weeks after the event - nothing changed" % (
            ev["title"], when.strftime("%Y-%m-%d %H:%M"))], 0
    yt = yt or YouTube.for_brand(ev["brand"])
    mine = yt.check_channel(channel_for(cfg, ev["brand"]) or yt.c.get("channel_id"), handle_of(ev.get("channel_url")))["id"]
    lines, seen, left = [], set(), 0
    for t in events.talks(ev):
        vid = sitepush.video_id(t.get("youtube"))
        if not vid or vid in seen:
            continue
        seen.add(vid)
        v = yt.status(vid) or {}
        st = v.get("status") or {}
        is_now = st.get("privacyStatus")
        if not v:
            say, left = "could not be read on YouTube", left + 1
        elif (v.get("snippet") or {}).get("channelId") != mine:
            say = "on another channel, left as it is (%s)" % is_now
        elif is_now != "private":
            say = "public already" if is_now == "public" else "%s, left as it is" % is_now
        elif dry:
            say, left = "private (%s) - would go public" % st.get("uploadStatus"), left + 1
        else:
            ok, why = yt.publish(vid, st)
            say, left = ("public now", left) if ok else ("STILL PRIVATE (%s)" % why, left + 1)
        lines.append("youtube: %s https://youtu.be/%s - %s" % (t["key"], vid, say))
    lines.append("youtube: %s - %d videos on the website, %d still to open" % (ev["title"], len(seen), left))
    return lines, left


def tags_for(ev, talk, cfg=None):
    """The channel's own tag set (settings youtube.tags, as the team tags every video), then the event and city."""
    house = (((cfg or {}).get("youtube") or {}).get("tags") or {}).get(ev["brand"]) or []
    tags = list(house) + [ev["title"], "%s %s" % (ev["brand_name"], ev["city"])]
    out = []
    for t in tags:
        if t and t not in out:
            out.append(t)
    while len(",".join(out)) > 450:
        out.pop()
    return out


def video_body(ev, cfg, talk, chapters, written=None, now=None, lang="en", extra=None):
    """The videos.insert body and its notes: everything that used to be pasted from YouTube items.txt."""
    title, lines = youtube.block(ev, cfg, talk, chapters, written, extra)
    desc = "\n".join(lines).rstrip()
    yt = cfg.get("youtube") or {}
    privacy, when, note = release_plan(ev, cfg, now)
    body = {"snippet": {"title": clean_text(title, 100), "description": clean_text(desc, 4900),
                        "tags": tags_for(ev, talk, cfg), "categoryId": str(yt.get("category_id") or 28),
                        "defaultLanguage": language.YOUTUBE.get(language.of_text(title, lang), "en"),
                        "defaultAudioLanguage": language.YOUTUBE.get(lang, lang)},
            "status": {"privacyStatus": privacy, "selfDeclaredMadeForKids": False, "embeddable": True,
                       "license": "youtube"}}
    if when:
        body["status"]["publishAt"] = when.strftime("%Y-%m-%dT%H:%M:%SZ")
    return body, note


BIN = os.path.join(os.path.dirname(os.path.abspath(__file__)), "golden-bin.jpg")


def plain_still(run, key):
    """(jpeg bytes, "") of the golden bin for an old video that is to be deleted, or (None, why). Marek 2026-12-07:
    "put this thumbnail to all videos that are no longer needed and need removing" - one picture, easy to spot in
    Studio. Same picture in the Conf42 factory (conf42/factory/factory/golden-bin.jpg)."""
    try:
        with open(BIN, "rb") as f:
            return f.read(), ""
    except OSError as e:
        return None, "no golden bin picture (%s)" % e


def thumbnail_for(ev, talk, get=None):
    """((bytes, mime), "") of the talk's thumbnail from the website's teasers folder, or (None, why)."""
    urls = youtube.thumbnail_urls(ev, talk)
    if not urls:
        return None, "the brand has no domain - no thumbnail"
    r, why = None, ""
    for url in urls:                                    # the main site, then the year's file site
        try:
            r = (get or requests.get)(url, timeout=60)
        except requests.RequestException as e:
            r, why = None, why or "thumbnail unreachable (%s)" % e
            continue
        if r.status_code == 200 and r.content:
            break
        why = why or "no thumbnail at %s yet (%d)" % (url, r.status_code)
        r = None
    if r is None:
        return None, why
    data = r.content
    if len(data) <= 2 * 1024 * 1024:
        return (data, "image/png"), ""
    from PIL import Image
    im = Image.open(io.BytesIO(data)).convert("RGB")
    out = io.BytesIO()
    im.save(out, "JPEG", quality=90, optimize=True)
    return (out.getvalue(), "image/jpeg"), ""


CITY_ALIASES = {"nyc": ["new york", "new york city", "nyc"], "new york": ["new york", "new york city", "nyc"],
                "san francisco": ["san francisco", "sf"]}


def pick_playlist(items, title, ev=None):
    """The id of the event's playlist among the channel's: the exact title (case, punctuation and spaces ignored),
    else the ones whose title has the brand, the city, the year and the quarter in any order; of several, the public
    one with the most videos (SREday Munich 2026 Q2 has an unlisted 2-video twin). None when nothing fits."""
    want = _norm(title)
    exact = [p for p in items if _norm(p["snippet"]["title"]) == want]
    pool = exact
    if not pool and ev and ev.get("quarter"):
        cities = CITY_ALIASES.get(str(ev.get("city") or "").lower(), [str(ev.get("city") or "").lower()])
        need = [_norm(ev["brand_name"]), str(ev["year"]), str(ev.get("quarter") or "").lower()]

        def fits(t):
            words = " %s " % _norm(t)
            return all((" %s " % w) in words for w in need if w) and any((" %s " % _norm(c)) in words for c in cities)
        pool = [p for p in items if fits(p["snippet"]["title"])]
    if not pool:
        return None
    pool.sort(key=lambda p: ((p.get("status") or {}).get("privacyStatus") == "public",
                             (p.get("contentDetails") or {}).get("itemCount") or 0), reverse=True)
    return pool[0]["id"]


def playlist_id_from(url):
    """The list= id of a YouTube playlist link (home/metadata.yml youtube_playlist), or None."""
    q = urllib.parse.parse_qs(urllib.parse.urlparse(str(url or "")).query)
    pid = (q.get("list") or [""])[0]
    return pid if re.fullmatch(r"[\w-]{10,64}", pid) else None


def site_playlist(ev):
    """The playlist the event's website links: youtube_playlist in the event's metadata.yml, else its entry in the
    brand's home/metadata.yml (what the event page's Playlist button uses). '' when none."""
    import yaml
    try:
        with open(os.path.join(ev["path"], "metadata.yml"), encoding="utf-8") as f:
            v = (yaml.safe_load(f) or {}).get("youtube_playlist")
        if v:
            return str(v)
        repo = os.path.dirname(ev["path"]) if os.path.basename(os.path.dirname(ev["path"])) != "past" else \
            os.path.dirname(os.path.dirname(ev["path"]))
        with open(os.path.join(repo, "home", "metadata.yml"), encoding="utf-8") as f:
            home = yaml.safe_load(f) or {}
        for e in (home.get("events") or []) + (home.get("events_past") or []):
            if str(e.get("url") or "").strip("./").rstrip("/") == ev["folder"] and e.get("youtube_playlist"):
                return str(e["youtube_playlist"])
    except (OSError, KeyError, ValueError):
        pass
    return ""


def site_order(ev, talks=None):
    """Talk keys in the order the event's website lists them: the schedule, track by track (each day's keynotes at
    the top of its first track), then any talk the schedule doesn't place."""
    out = []
    try:
        for tr in events.schedule(ev).values():
            for it in tr["items"]:
                if it.get("key") and it["key"] not in out:
                    out.append(it["key"])
    except Exception:                                    # noqa: BLE001 - no schedule: the sheet's order
        pass
    for t in talks if talks is not None else events.talks(ev):
        if t["key"] not in out:
            out.append(t["key"])
    return out


def readd_plan(current, wanted):
    """current: video ids in playlist order; wanted: our talks' video ids in page order. A talk is moved by taking
    it out and adding it at the end, so the talks that stay are the longest start of the page's order that the
    playlist already has in that order (other talks may sit between them); every talk after those is moved, in page
    order. A sort cut short by the day's allowance goes on where it stopped: the talks it moved are in order at the
    end and count as staying. Returns (keep, readd)."""
    k = 0
    for v in current:
        if k < len(wanted) and v == wanted[k]:
            k += 1
    return wanted[:k], wanted[k:]


# ---- one event -------------------------------------------------------------------------------------------------

PLAYLIST = "_playlist"                                   # youtube.json's one entry that is not a talk


def state_path(run):
    return os.path.join(run.dir, "youtube.json")


def load(run):
    p = state_path(run)
    if os.path.exists(p):
        with open(p, encoding="utf-8") as f:
            return json.load(f)
    return {}


def save(run, d):
    p = state_path(run)
    tmp = p + ".tmp"
    with open(tmp, "w", encoding="utf-8", newline="\n") as f:
        json.dump(d, f, indent=1, ensure_ascii=False, sort_keys=True)
        f.write("\n")
    from . import machine
    machine.swap_in(tmp, p)                              # retried: OneDrive / a reader holding it never loses an id


def _alive(lock):
    """The process that took the lock is still running (its pid is in the file)."""
    try:
        with open(lock, encoding="utf-8") as f:
            pid = int(f.read().split()[0])
    except (OSError, ValueError, IndexError):
        return True                                      # unreadable: assume busy, the 12 h rule frees it
    try:
        os.kill(pid, 0)
        return True
    except OSError:
        return False
    except Exception:                                    # noqa: BLE001
        return True


class Busy(RuntimeError):
    pass


class upload_lock:
    """One upload pass per event at a time, across processes (a `run` and an `upload` both loading youtube.json
    would upload the same talks twice). A lock older than 12 h is a crashed pass's and is taken over."""
    def __init__(self, run):
        self.path = os.path.join(run.dir, "youtube.lock")

    def __enter__(self):
        for _ in range(2):
            try:
                fd = os.open(self.path, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
                os.write(fd, str(os.getpid()).encode())
                os.close(fd)
                return self
            except FileExistsError:
                if time.time() - os.path.getmtime(self.path) > 12 * 3600 or not _alive(self.path):
                    os.remove(self.path)
                    continue
                raise Busy("another upload pass is running for this event (youtube.lock) - nothing done")
        raise Busy("youtube.lock could not be taken")

    def __exit__(self, *a):
        try:
            os.remove(self.path)
        except OSError:
            pass
        return False


def redone_since(t, rec):
    """The talk was redone after its upload: the new version goes up as a new video."""
    return bool(rec.get("id")) and len(t.get("redone") or []) > int(rec.get("redone") or 0)


def channel_for(cfg, brand):
    return str(((cfg.get("youtube") or {}).get("channels") or {}).get(brand) or "")


def shelved(cfg, brand):
    """Why this brand's videos are not uploaded by the factory (settings youtube.no_upload), or None."""
    return ((cfg.get("youtube") or {}).get("no_upload") or {}).get(brand)


def event(run, keys=None, yt=None, now=None):
    """event_pass under the event's upload lock (one pass at a time across processes)."""
    why = shelved(run.cfg, run.ev["brand"])
    if why:
        yield "youtube: no upload for %s - %s" % (run.ev["brand_name"], why)
        return
    try:
        with upload_lock(run):
            yield from event_pass(run, keys, yt, now)
    except Busy as e:
        yield "youtube: %s" % e


def event_pass(run, keys=None, yt=None, now=None):
    """Upload the event's finished, checked talks that are not on YouTube yet (or were redone since), then finish
    what an earlier pass could not (thumbnail, captions, playlist) and keep the playlist in the page's order.
    Yields log lines. No sign-in for the brand: one line, nothing else."""
    ev, cfg = run.ev, run.cfg
    # the upload handed to another computer (cuts.json "youtube_elsewhere": "<where>", e.g. the cloud job in
    # sreday/live-factory-cloud - Marek 2026-11-29: "offset this from this machine I'm travelling soon"): this one
    # uploads nothing, so no video goes up twice
    elsewhere = run.cuts().get("youtube_elsewhere") if hasattr(run, "cuts") else None
    if elsewhere:
        yield "youtube: uploaded from %s, not from this computer" % elsewhere
        return
    try:
        yt = yt or YouTube.for_brand(ev["brand"])
    except LookupError as e:
        yield "youtube: %s" % e
        return
    if not ev.get("start_time") and not ev.get("video_release"):
        yield "youtube: %s has no start_time in metadata.yml - no release date, nothing uploaded" % ev["title"]
        return
    done = load(run)
    talks = {t["key"]: t for t in events.talks(ev)}
    redo = run.redo_requests() if hasattr(run, "redo_requests") else {}
    approved = {c["key"] for c in run.cuts()["cuts"] if c.get("approved")} if hasattr(run, "cuts") else None
    order = {k: i for i, k in enumerate(site_order(ev, list(talks.values())))}
    todo = [k for k, t in sorted(run.state["talks"].items(), key=lambda kv: (order.get(kv[0], 10 ** 6), kv[0]))
            if k != PLAYLIST and (approved is None or k in approved)   # a withdrawn cut: never uploaded
            and not (redo.get(k) and t.get("redo_handled") != redo[k].get("at"))   # 7. a redo waiting: not this one
            if t.get("finished") and t.get("selfcheck_ok") and (not keys or k in keys)
            and (not (done.get(k) or {}).get("id") or redone_since(t, done[k]))]
    playlist_title = str((cfg.get("youtube") or {}).get("playlist_title") or "{event}").format(event=ev["title"])
    linked = playlist_id_from(site_playlist(ev))
    want_id = channel_for(cfg, ev["brand"]) or yt.c.get("channel_id")
    yt.check_channel(want_id, handle_of(ev.get("channel_url")))
    playlist_id = linked
    from . import restore
    restored_keys = {c["key"] for c in run.cuts()["cuts"] if c.get("deck_restored")} if hasattr(run, "cuts") else set()
    for key in todo:
        t, talk = run.state["talks"][key], talks.get(key)
        final = run.final_path(key)
        if not talk:
            yield "youtube: %s is not in the lineup any more - not uploaded" % key
            continue
        if not os.path.exists(final):
            yield "youtube: %s - the final video is missing (%s) - not uploaded" % (key, final)
            continue
        ch = ((t.get("steps") or {}).get("chapters") or {}).get("chapters") or []
        lang = t.get("language") or "en"
        # a talk served with a deck rebuilt from the video says so under the video (restore.py, Marek 2026-12-15)
        restored = key in restored_keys
        body, note = video_body(ev, cfg, talk, ch, t.get("yt_title"), now, lang,
                                [restore.DESCRIPTION_LINE] if restored and restore.DESCRIPTION_LINE else None)
        rec = {"title": body["snippet"]["title"], "privacy": body["status"]["privacyStatus"],
               "redone": len(t.get("redone") or []), "file": os.path.basename(final)}
        if restored:
            rec["restored"] = True
        if body["status"].get("publishAt"):
            rec["publish_at"] = body["status"]["publishAt"]
        old = done.get(key) or {}
        try:
            vid = yt.upload(final, body, run.note)
        except QuotaExceeded:
            yield "youtube: the day's upload limit is reached - the rest goes up on the next pass (tomorrow)"
            break
        except Exception as e:                           # noqa: BLE001 - one talk's trouble never stops the others
            if old.get("id"):
                old["error"] = str(e)[:300]
            else:
                done[key] = {"error": str(e)[:300], "at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}
            save(run, done)
            yield "youtube: %s not uploaded (%s) - tried again on the next pass" % (key, str(e)[:200])
            continue
        if old.get("id"):                                 # a redone talk: the new video is up, the old one goes now
            gone = False                                  # only when it was never public; unknown = noted, kept
            st = yt.status(old["id"])
            never_public = st and (st.get("status") or {}).get("privacyStatus") == "private" and old.get("publish_at") \
                and old["publish_at"] > (now or datetime.datetime.now(datetime.timezone.utc)).strftime("%Y-%m-%dT%H:%M:%SZ")
            if never_public:
                gone = yt.delete(old["id"])[0]
            rec["replaces"] = (old.get("replaces") or []) + [old["id"]]
            rec["old_deleted"] = bool(gone)
            retired = False
            if not gone and st and old.get("restored") and not restored:
                # the speaker's own deck replaced a restored one after the video went public (Marek 2026-12-15:
                # "suggest replacing the truncated video properly"): the old video is not deleted - unlisted, out of
                # the playlist, and it points to this one
                retired, why = yt.retire(old["id"], "A better version of this talk, with the speaker's own slides: "
                                                    "https://youtu.be/%s" % vid)
                if retired:
                    try:
                        for item_id, v, _ in (yt.playlist_items(playlist_id or linked) if (playlist_id or linked) else []):
                            if v == old["id"]:
                                yt.remove_item(item_id)
                    except Exception:                     # noqa: BLE001 - the playlist pass tidies up later
                        pass
                    rec["old_retired"] = (old.get("old_retired") or []) + [old["id"]]
                    rec["old_note"] = "it has been public - kept unlisted with a pointer to this one (%s)" % old["id"]
                else:
                    rec["old_note"] = "it has been public and could not be set unlisted (%s) - %s" % (why[:80], old["id"])
            if not gone and not retired:
                rec["old_note"] = ("its status could not be read" if not st else "it has been public") + \
                    " - delete %s in YouTube Studio" % old["id"]
                # Marek 2026-12-06: "the videos to be deleted should remain without the custom thumbnail, so they are
                # easy to spot and delete" - the API can't take a thumbnail off, so it gets the golden bin (2026-12-07)
                rec["old_plain"] = (old.get("old_plain") or []) + [{"id": old["id"], "done": False}]
            if retired:
                rec.pop("old_plain", None)                # it stays on purpose: no golden bin on it
            if old.get("sheet"):
                rec["sheet"] = old["sheet"]
        rec.update(id=vid, url="https://youtu.be/%s" % vid, uploaded_at=time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
                   studio="https://studio.youtube.com/video/%s/edit" % vid)
        if note:
            rec["note"] = note
        done[key] = rec
        save(run, done)                                   # the id first: a crash later never uploads it twice
        # Marek 2026-12-03: "videos go first, only then thumbnails and subtitles - these can wait for the reset": the
        # extras all come after the last video, in repair()
        rec.update(thumbnail=False, captions=False if os.path.exists(run.srt_path(key)) else None, playlist=False)
        if lang != "en":
            rec["captions_en"] = False
        st = yt.status(vid) or {}
        s = st.get("status") or {}
        rec["upload_status"] = s.get("uploadStatus")
        if s.get("rejectionReason") or s.get("failureReason"):
            rec["problem"] = s.get("rejectionReason") or s.get("failureReason")
        done[key] = rec
        save(run, done)
        yield from site_sync(run, done, playlist_id)      # the link on the website at once (it waits for the release)
        yield "youtube: %s -> %s (%s%s)%s%s" % (
            key, rec["url"], rec["privacy"], ", public at %s UTC" % rec["publish_at"][:16].replace("T", " ")
            if rec.get("publish_at") else "", "", (" - replaces %s (%s)" % (rec["replaces"][-1], "deleted, it was never "
            "public" if rec.get("old_deleted") else "kept unlisted, pointing to this one" if rec.get("old_retired") else
            "still on YouTube: delete it in Studio")) if rec.get("replaces") else "")
    full = False
    if not getattr(run, "hold_extras", False):            # ship: talks may still be coming - their videos first
        for line in repair(yt, run, done, talks, playlist_title, linked):
            full = full or "allowance is used up" in line
            yield line
    if full:
        # sorting takes talks out of the playlist and adds them again: never started on an allowance that just ended
        yield "youtube: playlist order left for the next pass, after the reset"
    else:
        yield from playlist_order(yt, run, done, playlist_title, linked)
    yield from site_sync(run, done, playlist_id or linked or playlist_id_from((done.get(PLAYLIST) or {}).get("url")))
    if linked and (done.get(PLAYLIST) or {}).get("hooked") is not True:
        done[PLAYLIST] = {"url": "https://www.youtube.com/playlist?list=%s" % linked, "hooked": True}
        save(run, done)
    if not linked and any(r.get("playlist") for k, r in done.items() if k != PLAYLIST):
        pid = playlist_id or yt.playlist(playlist_title, ev)[0]
        url = "https://www.youtube.com/playlist?list=%s" % pid
        if (done.get(PLAYLIST) or {}).get("site"):           # sitepush linked it on the website
            return
        if (done.get(PLAYLIST) or {}).get("url") != url:
            done[PLAYLIST] = {"url": url, "hooked": False}
            save(run, done)
        yield from site_sync(run, done, pid)
        if (done.get(PLAYLIST) or {}).get("site"):
            return
        yield ("youtube: HOOK THE PLAYLIST TO THE EVENT - %s is not on the website yet: youtube_playlist: %s in %s's "
               "entry of home/metadata.yml (a lane, then land)" % (ev["title"], url, ev["folder"]))


def site_sync(run, done, playlist_id):
    """What the website doesn't have yet - talk links, the playlist, the release moment - pushed to the event's site repo
    straight away (sitepush; Marek 2026-11-28: "every time a playlist or a video is added, push straight"). A push
    that fails is tried again at the end of the pass, and on every pass after."""
    from . import sitepush
    links = {k: (r["url"], r.get("replaces") or []) for k, r in done.items()
             if k != PLAYLIST and r.get("id") and r.get("url") and r.get("site") != r["id"]}
    pl = done.get(PLAYLIST) or {}
    pl_url = "https://www.youtube.com/playlist?list=%s" % playlist_id if playlist_id and not pl.get("site") else ""
    release = next((r["publish_at"] for k, r in sorted(done.items()) if k != PLAYLIST and r.get("publish_at")
                    and r.get("site") != r.get("id")), "")
    if not links and not pl_url:
        return
    line = sitepush.push(run.ev, links, pl_url, release)
    if line.startswith(("site: pushed", "site: up to date")):
        for k in links:
            done[k]["site"] = done[k]["id"]
        if pl_url:
            done[PLAYLIST] = dict(pl, url=pl_url, site=True, hooked=True)
        save(run, done)
    yield "youtube: " + line


def english_srt(srt):
    """Where a talk's English translation sits: srt/en/<file>."""
    return os.path.join(os.path.dirname(srt), "en", os.path.basename(srt))


def missing(rec):
    """What an uploaded video still lacks."""
    return [x for x in ("thumbnail", "captions", "playlist") if rec.get(x) is not True] + \
        (["English captions"] if rec.get("captions_en") is False else [])


def repair(yt, run, done, talks, playlist_title, linked=None):
    """Everything but the videos: all thumbnails first, then the playlist, the captions (400 units each of the day's
    10,000) and last the English translations. Marek 2026-12-03: "videos go first, only then thumbnails and subtitles -
    these can wait for the reset". Stops at the first refusal for the day's quota; the next pass goes on from there."""
    playlist_id, full = linked, False
    limit = lambda text: "quota" in str(text).lower()
    todo = [(k, r) for k, r in sorted(done.items()) if k != PLAYLIST and r.get("id") and talks.get(k)]

    for key, rec in todo:                                 # the old videos to delete: the golden bin, before anything
        for o in rec.get("old_plain") or []:
            if o.get("done") or full:
                continue
            still, msg = plain_still(run, key)
            ok, msg = yt.thumbnail(o["id"], still, "image/jpeg") if still else (None, msg)
            if ok:
                o["done"] = True
                o.pop("note", None)
                save(run, done)
                yield "youtube: %s - the old video %s has the golden bin thumbnail now (to delete in Studio)" % (key, o["id"])
            else:
                o["note"] = str(msg)[:200]
                full = limit(msg)
    if full:
        save(run, done)
        yield "youtube: the day's allowance is used up - the remaining thumbnails and captions go up after the reset"
        return

    def srt_up(rec, path, lang):
        with open(path, encoding="utf-8-sig") as f:
            return yt.captions(rec["id"], f.read(), lang)
    for what in ("thumbnail", "playlist", "captions", "captions_en"):
        got = []
        for key, rec in todo:
            srt, ok, msg = run.srt_path(key), None, ""
            if what == "captions_en":
                if rec.get(what) is False and os.path.exists(english_srt(srt)):
                    ok, msg = srt_up(rec, english_srt(srt), "en")
            elif rec.get(what) is True:
                continue
            elif what == "thumbnail":
                thumb, msg = thumbnail_for(run.ev, talks[key])
                if thumb:
                    ok, msg = yt.thumbnail(rec["id"], *thumb)
                elif msg:
                    rec["thumbnail_note"] = msg
            elif what == "captions" and os.path.exists(srt):
                ok, msg = srt_up(rec, srt, run.state["talks"].get(key, {}).get("language") or "en")
            elif what == "playlist":
                try:
                    if playlist_id is None:
                        playlist_id, made = yt.playlist(playlist_title, run.ev)
                        if made:
                            yield "youtube: made the playlist %s (public; the videos show as they go public)" % playlist_title
                    ok, msg = yt.add_to_playlist(playlist_id, rec["id"])
                except Exception as e:                   # noqa: BLE001
                    ok, msg = False, str(e)
            if ok:
                rec[what] = True
                rec.pop(what + "_note", None)
                got.append(key)
            elif ok is False:
                rec[what + "_note"] = str(msg)[:200]
                full = limit(msg)
                if full:
                    break
        if got:
            save(run, done)
            yield "youtube: %s added: %s" % (what.replace("_en", " in English"), ", ".join(got))
        if full:
            yield "youtube: the day's allowance is used up - the remaining thumbnails and captions go up after the reset"
            break
    save(run, done)


PAUSE = time.sleep                                       # tests swap it out


def playlist_order(yt, run, done, playlist_title, linked=None):
    """The event's playlist in the order of the event's website (site_order: the schedule), by adding the talks in
    that order. Taking out and adding are 50 units each; a playlist already in order costs one list call. Never
    fails the pass."""
    if (run.cfg.get("youtube") or {}).get("playlist_sort") is False:
        return
    try:
        order = site_order(run.ev)
        vid_of = {k: r["id"] for k, r in done.items() if k != PLAYLIST and r.get("id") and r.get("playlist")}
        wanted = [vid_of[k] for k in order if k in vid_of]
        if not wanted:
            return
        pid = linked or yt.playlist(playlist_title, run.ev)[0]
        items = [(i, v) for i, v, _ in sorted(yt.playlist_items(pid), key=lambda x: x[2])]
        keep, readd = readd_plan([v for _, v in items], wanted)
        if not readd:
            return
        key_of = {v: k for k, v in vid_of.items()}
        items_of = {}
        for i, v in items:
            items_of.setdefault(v, []).append(i)
        # one talk at a time: out, and straight back in at the end. When the day's allowance ends in the middle, at
        # most that one talk is out of the playlist, and its record says so: the next pass (the catch-up comes back
        # for it) adds it and goes on. (SREday Amsterdam 2026 Q4: every talk was taken out first and added back
        # after; the allowance ended while taking out, and three public talks stayed out of the playlist until the
        # reset.) The day's limit in plain words - a sort cut short is not an upload stopped, so nothing here for
        # ship() to hand the upload off for.
        why = lambda msg: "the day's allowance is used up" if "quota" in msg.lower() else msg[:120]
        for n, v in enumerate(readd):
            for item in items_of.get(v, []):
                ok, msg = yt.remove_item(item)
                if not ok:
                    yield "youtube: playlist - %d of %d talks moved into order, then %s could not be taken out: %s " \
                          "(the next pass goes on)" % (n, len(readd), key_of[v], why(msg))
                    return
            if n:
                PAUSE(1.2)                               # YouTube keeps the time added to the second
            ok, msg = yt.add_to_playlist(pid, v)
            if not ok:
                done[key_of[v]]["playlist"] = False       # out of the playlist now: "still to add" until a pass adds it
                save(run, done)
                yield "youtube: playlist - %d of %d talks moved into order, then %s could not be added back: %s " \
                      "(the next pass adds it)" % (n, len(readd), key_of[v], why(msg))
                return
        yield "youtube: playlist in the event page's order (%d kept, %d added in order)" % (len(keep), len(readd))
    except Exception as e:                               # noqa: BLE001 - sorting never fails the pass
        yield "youtube: playlist not sorted (%s)" % str(e)[:200]


def login(brand, client_file, cfg):
    """One-time per channel, on this computer: the person signs in in the browser and picks the brand's channel;
    the token goes to ~/.live-factory/youtube/<brand>.json (never printed). Refuses a channel that isn't the brand's."""
    import http.server
    import secrets
    import threading
    import webbrowser
    with open(client_file, encoding="utf-8") as f:
        c = json.load(f)
    c = c.get("installed") or c.get("web") or c
    try:
        refuse_conf42(c)
    except RuntimeError as e:
        raise SystemExit(str(e))
    state, got = secrets.token_urlsafe(16), {}

    class H(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            q = urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query)
            got.update({k: v[0] for k, v in q.items()})
            self.send_response(200)
            self.end_headers()
            self.wfile.write(b"Done - you can close this tab and go back to the terminal.")

        def log_message(self, *a):
            pass
    srv = http.server.HTTPServer(("127.0.0.1", 0), H)
    redirect = "http://127.0.0.1:%d/" % srv.server_port
    url = "https://accounts.google.com/o/oauth2/v2/auth?" + urllib.parse.urlencode({
        "client_id": c["client_id"], "redirect_uri": redirect, "response_type": "code", "scope": SCOPES,
        "access_type": "offline", "prompt": "consent", "state": state})
    print("Opening the browser. Sign in, and on Google's 'Choose an account or brand account' screen pick the %s "
          "channel itself:\n%s" % (brand, url))
    webbrowser.open(url)
    th = threading.Thread(target=srv.handle_request, daemon=True)
    th.start()
    th.join(600)
    if got.get("state") != state or "code" not in got:
        raise SystemExit("no sign-in came back: %s" % got.get("error", "timeout"))
    r = requests.post(TOKEN_URL, data={"code": got["code"], "client_id": c["client_id"],
                                       "client_secret": c["client_secret"], "redirect_uri": redirect,
                                       "grant_type": "authorization_code"}, timeout=60).json()
    if "refresh_token" not in r:
        raise SystemExit("Google gave no refresh token (%s)" % r.get("error", "?"))
    creds = {"client_id": c["client_id"], "client_secret": c["client_secret"], "refresh_token": r["refresh_token"]}
    ch = YouTube(creds).channel()
    want = channel_for(cfg, brand)
    handle = (ch["snippet"].get("customUrl") or "").lstrip("@")
    expected = (((cfg.get("youtube") or {}).get("handles") or {}).get(brand) or brand)
    if (want and ch["id"] != want) or (not want and handle.lower() != str(expected).lower()):
        raise SystemExit("signed in to %s (%s, @%s) - not the %s channel. Run it again and pick the %s channel on "
                         "Google's account screen." % (ch["snippet"].get("title"), ch["id"], handle, brand, brand))
    creds["channel_id"] = ch["id"]
    p = token_path(brand)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, "w", encoding="utf-8") as f:
        json.dump(creds, f)
    print("\nSigned in to the channel %s (%s, @%s). Saved for this computer only (%s, outside every repo)."
          % (ch["snippet"].get("title"), ch["id"], handle, p))
    if not want:
        print("Add it to settings.yml under youtube.channels:  %s: %s" % (brand, ch["id"]))
