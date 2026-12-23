"""Videos per track, and which talks have no recording for good (Marek 2026-12-23).

Recordings arrive track by track: "this is track 2" means only track 2 was delivered. The other tracks are not missing,
venues ship them late or ask around for them; the report states a count ("Track 1: 0 videos so far") and asks for
nothing. Only when Marek ships the whole event ("ship LLMday London" = this is ALL the material there is) does a talk
without a video count as missing: `python -m live_factory whole <event> on` (state.json "whole"). From then on the
talks confirmed to have no recording get a grey "No recording" button on the website in place of the Watch button
(sitepush.mark -> <event>/_db/no_recording.txt). A talk found later simply ships: a video link always beats the mark.
"""
import re

from . import events, ytupload

# the talk is not on any recording (as opposed to: it is there and something else is needed - a deck, a sound track)
ABSENT = re.compile(r"not found in|not recorded|no recording|not in any recording|wasn'?t recorded|recording stops|"
                    r"camera (was )?off|\bdid not present\b|\bno[\s-]?show\b|did(n'?t| not) (show|come|turn up)", re.I)
# still open, whatever was delivered: the talk ships once the deck comes in. And rows that are no talk at all.
OPEN = re.compile(r"\bno deck\b|waiting for|not a talk", re.I)


def whole(run):
    """True once Marek said this is all the material of the event."""
    return bool(run.state.get("whole"))


def set_whole(run, on):
    with run.lock:
        run.state["whole"] = bool(on)
        run.save()


def absent(why):
    return bool(ABSENT.search(why or "")) and not OPEN.search(why or "")


def _track_of(run):
    """{talk key: track}; a keynote belongs to the track the website shows it on."""
    out = {t["key"]: t["track"] for t in events.talks(run.ev)}
    for tr, v in events.schedule(run.ev).items():
        for x in v["items"]:
            if x["key"]:
                out[x["key"]] = tr
    return out


def _has_video(run, talk, yt):
    return bool(talk["youtube"] or (yt.get(talk["key"]) or {}).get("id"))


def rows(run):
    """[{track, talks, videos, delivered, left: [keys on a delivered track without a cut or a video]}], track order.
    A video made on another computer counts too: its link is in the site's talks.csv."""
    yt, of = ytupload.load(run), _track_of(run)
    cut = {c["key"] for c in run.cuts().get("cuts") or []}
    delivered = {str(r.get("track")) for r in run.state.get("recordings", {}).values() if r.get("kind") != "sound"}
    out = {}
    for t in events.talks(run.ev):
        if t["key"].startswith("_"):                     # "_Registration & Networking": a row, not a talk
            continue
        tr = str(of.get(t["key"]) or "1")
        r = out.setdefault(tr, {"track": tr, "talks": 0, "videos": 0, "delivered": tr in delivered, "left": []})
        r["talks"] += 1
        if _has_video(run, t, yt):
            r["videos"] += 1
        elif r["delivered"] and t["key"] not in cut:
            r["left"].append(t["key"])
    return [out[k] for k in sorted(out, key=lambda x: (not x.isdigit(), int(x) if x.isdigit() else 0, x))]


def found(run):
    """(talks found on the recordings, talks that could be on them): the delivered tracks, or the whole lineup once
    the whole event was delivered. A talk made on another computer is not on these recordings, so it is in neither."""
    of, yt = _track_of(run), ytupload.load(run)
    cut = {c["key"] for c in run.cuts().get("cuts") or []}
    delivered = {str(r.get("track")) for r in run.state.get("recordings", {}).values() if r.get("kind") != "sound"}
    could = [t["key"] for t in events.talks(run.ev) if not t["key"].startswith("_") and (
        t["key"] in cut or ((whole(run) or str(of.get(t["key"]) or "1") in delivered) and not _has_video(run, t, yt)))]
    return sum(1 for k in could if k in cut), len(could)


def lines(run):
    """Plain statements, one per track: "Track 1: 0 videos so far", "Track 2: 3 of 9 talks on video"."""
    all_, out = rows(run), []
    for r in all_:
        head = "Track %s: " % r["track"] if len(all_) > 1 else ""
        if r["videos"] or r["delivered"]:
            out.append("%s%d of %d talks on video" % (head, r["videos"], r["talks"]))
        else:
            out.append("%s0 videos%s" % (head, "" if whole(run) else " so far"))
    return out


def confirmed(run):
    """The talks with no recording for good, in lineup order; [] unless the whole event was delivered. A talk on a
    delivered track counts only once Claude wrote it into "skipped"; one that waits for a deck never does."""
    if not whole(run):
        return []
    yt, of, data = ytupload.load(run), _track_of(run), run.cuts()
    cut = {c["key"] for c in data.get("cuts") or []}
    skipped = {s.get("key"): s.get("why") or s.get("reason") or "" for s in data.get("skipped") or []}
    delivered = {str(r.get("track")) for r in run.state.get("recordings", {}).values() if r.get("kind") != "sound"}
    out = []
    for t in events.talks(run.ev):
        k = t["key"]
        if k.startswith("_") or k in cut or _has_video(run, t, yt):
            continue
        if k in skipped:
            if not OPEN.search(skipped[k]):
                out.append(k)
        elif str(of.get(k) or "1") not in delivered:
            out.append(k)
    return out
