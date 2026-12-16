"""YouTube-ready blocks for <event>/YouTube items.txt, after the Conf42 factory's youtube.py:

    <short title> | <Speaker(s)> | SREday London 2026 Q1          (<= title_max characters)

    SREday London 2026 Q1 - March 12, 2026
    Grab your ticket for the next SREday: https://www.sreday.com
    Upcoming SREday CFPs: https://cfp.ninja/?q=sreday&status=open

    Chapters
    00:00 ...

plus, per talk, the URL of its ready-made thumbnail (the website draws them: /<event>/teasers/<speaker>.png).
The short title is written by Descript's AI editor in the chapters job (or by hand in state.json,
talks.<key>.yt_title); shorten_title() is only the fallback. The description lines live in settings.yml (youtube:).
"""
import re
import urllib.parse


def clean_title(t):
    return re.sub(r"\s+", " ", str(t)).strip()


def suffix(ev, speakers):
    return " | %s | %s" % (speakers, ev["title"])


def prefix_for(talk):
    """As the channels title keynotes (SREday Bangalore 2026 Q2, published 2026-11-18): "Keynote: <title> | ..."."""
    return "Keynote: " if (talk or {}).get("kind") == "keynote" else ""


def budget(ev, cfg, speakers, talk=None):
    limit = int((cfg.get("youtube") or {}).get("title_max") or 100)
    return limit - len(suffix(ev, speakers)) - len(prefix_for(talk))


def speakers_of(talk):
    """The names for the title: the sheet's name cell without a ' - ClickHouse Meetup' style tail."""
    return re.split(r"\s+-\s+", talk["name"])[0].strip().lstrip("_")


def shorten_title(title, room):
    """Fallback when nobody wrote a short title: drop trailing 'for/in/with ...' phrases, then the subtitle after a
    colon, then cut at a word boundary."""
    t = clean_title(title)
    while len(t) > room:
        m = re.match(r"^(.*\S)\s+(for|in|with|at|on|using|across|through|via)\s+[^:]+$", t, re.I)
        if m and len(m.group(1)) >= 20:
            t = m.group(1).rstrip(",;:-")
            continue
        break
    if len(t) > room and ":" in t and len(t.split(":")[0]) >= 12:
        t = t.split(":")[0].strip()
    if len(t) > room:
        t = t[:room].rsplit(" ", 1)[0].rstrip(",;:-&")
    return t


def title_for(ev, cfg, talk, written=None):
    who = speakers_of(talk)
    room = budget(ev, cfg, who, talk)
    if room < 20:                                   # many speakers: name the first one
        who = re.split(r",|&", who)[0].strip() + " et al."
        room = budget(ev, cfg, who, talk)
    room = max(room, 12)                            # never a negative slice; clean_text keeps the 100 anyway
    t = clean_title(written or "") if written else ""
    if not t or len(t) > room:
        t = talk["title"] if len(talk["title"]) <= room else shorten_title(talk["title"], room)
    return prefix_for(talk) + t + suffix(ev, who)


def thumbnail_url(ev, talk):
    return "https://%s/%s/teasers/%s" % (ev["domain"], ev["folder"], urllib.parse.quote(talk["thumb"])) if ev["domain"] else ""


# A finished event's thumbnails may live on the brand's per-year file site instead of the main site (2026-12-12:
# the main site was over GitHub Pages' size limit; _build/file_sites.py in the website repo moves them once the file
# site serves the same bytes). The main site is asked first, then this.
FILE_SITES = {"sreday.com": "https://sreday.github.io/files-{year}"}


def thumbnail_urls(ev, talk):
    """Every address the talk's thumbnail can be at, the main site first."""
    first = thumbnail_url(ev, talk)
    base = FILE_SITES.get((ev.get("domain") or "").lower())
    if not first or not base or not re.match(r"20\d\d-", ev.get("folder") or ""):
        return [first] if first else []
    return [first, "%s/%s/teasers/%s" % (base.replace("{year}", ev["folder"][:4]), ev["folder"], urllib.parse.quote(talk["thumb"]))]


def block(ev, cfg, talk, chapters, written=None, extra=None):
    """(title, description lines) in the channels' house style (89 published SREday / LLMday talks, 2026-10-16):

        SREday Austin 2026 Q2 - May 11, 2026
        Grab your ticket for the next SREday: https://www.sreday.com
        Upcoming SREday CFPs: https://cfp.ninja/?q=sreday&status=open

        Chapters
        00:00 Welcome and Intro
        ..."""
    yt = cfg.get("youtube") or {}
    values = {"event": ev["title"], "date": ev.get("date_string", ""), "brand": ev["brand_name"],
              "brand_key": ev["brand"], "www_url": ev.get("www_url", ""),
              "talk_url": ("%s%s.html" % (ev["event_url"], talk["page"])) if ev["event_url"] else "",
              "event_url": ev["event_url"], "site_url": ev["site_url"], "cfp_url": ev["cfp_url"],
              "channel_url": ev["channel_url"]}
    lines = []
    for tpl in yt.get("description") or []:
        needed = re.findall(r"\{(\w+)\}", tpl)
        if all(values.get(n) for n in needed):
            lines.append(tpl.format(**values))
    if extra:                                            # e.g. "Slides restored with AI from the recording." (restore.py)
        lines += [""] + list(extra)
    if chapters:
        lines += ["", "Chapters"] + ["%s %s" % (c["at"], c["title"]) for c in chapters]
    return title_for(ev, cfg, talk, written), lines
