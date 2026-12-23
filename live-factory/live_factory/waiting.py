"""The "Waiting on" list: every loose end of an event in one place, so nobody has to remember them.

Marek, 2026-11-28: "nudge speakers whose talks are unshippable to deliver slides. But then, we have to keep track
somewhere of all these factory-related things, I'm 100% gonna forget".

Read from what the factory already knows, never kept by hand (except the notes):
  - held talks: a cut with "approved": false and "held": {"why", "since"} - e.g. waiting for the speaker's deck. When
    the deck turns up (the work folder's decks/, the site's slides/ or the brand repo's origin/main, where the deck
    dump ships it) the item says so, and `catchup` puts it in: deck copied in, redo, approve, ship;
  - talks not cut (cuts.json "skipped": no-show, start lost ...) - what material would bring them back;
  - talks the factory stopped (a failed step) and why;
  - finished talks the self-check called problematic;
  - free notes: <work folder>/waiting.json ([{"text", "since", "done"}]) - `wait <event> add "..."`, `wait <event> done N`.
  - the last resort for a held deck (restore.py): "restored deck ... proposed as last resort (from <date>)" on the
    held talk, and, for a talk that shipped with a restored deck, a "replace" item once the speaker's own deck is in.
Descript leftovers need a Descript call: `leftovers <event>` (the ship report lists them too).
"""
import datetime
import json
import os
import shutil
import subprocess

NUDGE_DAYS = 7          # a held talk asked for more than a week ago: time for another nudge


def _git():
    """git by its full path where it is not on the PATH (PowerShell and scheduled tasks on Windows); the same
    line as sitepush.py and publish.py."""
    return shutil.which("git") or (r"C:\Program Files\Git\cmd\git.exe" if os.name == "nt" else "git")


def _days_since(day):
    try:
        d = datetime.date.fromisoformat(str(day)[:10])
    except ValueError:
        return None
    return (datetime.date.today() - d).days


def _repo_of(path):
    try:
        top = subprocess.run([_git(), "-C", path, "rev-parse", "--show-toplevel"], capture_output=True, text=True,
                             timeout=30).stdout.strip()
    except (OSError, subprocess.SubprocessError):
        return None
    return top or None


def deck_on_main(run, key, fetch=False):
    """(repo, path in the repo) of the talk's deck on the brand repo's origin/main, or None. The deck dump ships
    decks to main while this computer's checkout may be behind or on another branch."""
    from . import events
    talk = next((t for t in events.talks(run.ev) if t["key"] == key), None)
    if not talk or not talk.get("page"):
        return None
    repo = _repo_of(run.ev["path"])
    if not repo:
        return None
    rel = os.path.relpath(os.path.join(run.ev["path"], "slides", talk["page"] + ".pdf"), repo).replace("\\", "/")
    try:
        if fetch:
            subprocess.run([_git(), "-C", repo, "fetch", "-q", "origin", "main"], capture_output=True, timeout=120)
        ok = subprocess.run([_git(), "-C", repo, "cat-file", "-e", "origin/main:" + rel], capture_output=True,
                            timeout=30).returncode == 0
    except (OSError, subprocess.SubprocessError):
        return None
    return (repo, rel) if ok else None


def find_deck(run, key, cut=None, fetch=False):
    """Where the talk's deck is now: a local path, "origin/main:<path>", or None."""
    from . import picture
    p = picture.find_deck(run, key, cut)
    if p:
        return p
    hit = deck_on_main(run, key, fetch=fetch)
    return "origin/main:" + hit[1] if hit else None


def bring_deck(run, key):
    """Copy a deck that is only on origin/main into <work folder>/decks/<talk>.pdf. Returns the path or None."""
    hit = deck_on_main(run, key)
    if not hit:
        return None
    repo, rel = hit
    folder = os.path.join(run.dir, "decks")
    os.makedirs(folder, exist_ok=True)
    dst = os.path.join(folder, key + ".pdf")
    data = subprocess.run([_git(), "-C", repo, "show", "origin/main:" + rel], capture_output=True, timeout=120).stdout
    if not data.startswith(b"%PDF"):
        return None
    tmp = dst + ".tmp"
    with open(tmp, "wb") as f:
        f.write(data)
    os.replace(tmp, dst)
    return dst


def notes_path(run):
    return os.path.join(run.dir, "waiting.json")


def load_notes(run):
    try:
        with open(notes_path(run), encoding="utf-8") as f:
            data = json.load(f)
        return data if isinstance(data, list) else []
    except (OSError, ValueError):
        return []


def save_notes(run, notes):
    tmp = notes_path(run) + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(notes, f, indent=1, ensure_ascii=False)
    os.replace(tmp, notes_path(run))


def items(run, fetch=False):
    """The event's open items, most actionable first: [{"kind", "talk", "what", "next", "since"}]."""
    out = []
    cuts = run.cuts()
    talks = run.state.get("talks", {})
    held_keys = set()
    for c in cuts.get("cuts", []):
        h = c.get("held")
        if c.get("approved") or not h:
            continue
        held_keys.add(c["key"])
        h = h if isinstance(h, dict) else {"why": str(h)}
        deck = find_deck(run, c["key"], c, fetch=fetch) if "deck" in (h.get("why") or "").lower() else None
        age = _days_since(h.get("since", ""))
        if deck:
            nxt = "the deck is here (%s) - the next catch-up puts it in and ships the talk" % (
                "deck dump" if deck.startswith("origin/main:") else os.path.basename(deck))
        elif age is not None and age >= NUDGE_DAYS:
            nxt = "no answer for %d days - nudge again" % age
        else:
            nxt = "waiting for them"
        if not deck and "deck" in (h.get("why") or "").lower():
            # the last resort (restore.py, Marek 2026-12-15): a deck rebuilt from the video, proposed a month on
            from . import restore
            prop = restore.proposal(run, c)
            if prop:
                nxt = "%s; %s" % (nxt, prop)
        out.append({"kind": "held", "talk": c["key"], "what": h.get("why") or "held", "next": nxt,
                    "since": h.get("since", "")})
    # talks that went out with a restored deck and whose real deck has come in since: suggest the proper video
    # (Marek 2026-12-15: "suggest replacing the truncated video properly if the actual decks make it into the dump")
    for c in cuts.get("cuts", []):
        if not c.get("deck_restored"):
            continue
        from . import restore
        real = restore.real_deck(run, c["key"], fetch=fetch)
        if real:
            out.append({"kind": "replace", "talk": c["key"],
                        "what": "it shipped with a restored deck and the speaker's own deck is in now (%s)" % (
                            "deck dump" if real.startswith("origin/main:") else os.path.basename(real)),
                        "next": "replace the video with the real slides? `restore <event> \"%s\" --replace` (a public "
                                "video stays up unlisted with a pointer to the new one; its views stay with it)" % c["key"],
                        "since": ""})
    from . import tracks
    for s in cuts.get("skipped", []):
        why = s.get("why", "")
        noshow = "no-show" in why.lower() or "did not show" in why.lower()
        if tracks.absent(why) and not noshow:            # not on any recording: a count in the report, nobody waits
            continue
        out.append({"kind": "not cut", "talk": s.get("key", "?"), "what": why,
                    "next": "nothing to get (no-show)" if noshow else "send the missing material to cut it",
                    "since": s.get("since", "")})
    for key, t in sorted(talks.items()):
        if key in held_keys:
            continue
        if t.get("error"):
            failed = [k for k, v in (t.get("steps") or {}).items() if (v or {}).get("status") == "failed"]
            err = str(t["error"])
            step = ", ".join(failed) or "a step"
            what = err if err.startswith(step + ":") else "%s: %s" % (step, err)
            out.append({"kind": "stopped", "talk": key, "what": what[:220],
                        "next": "fix it and redo, or the next run tries again", "since": ""})
        elif t.get("finished") and t.get("problems"):
            out.append({"kind": "problematic", "talk": key, "what": "; ".join(t["problems"])[:220],
                        "next": "not uploaded - fix and redo", "since": ""})
    review = [k for k, t in talks.items() if ((t.get("steps") or {}).get("review") or {}).get("status") == "waiting"]
    if review:
        out.append({"kind": "review", "talk": "%d talk(s)" % len(review), "what": "waiting for your review in Descript",
                    "next": "review and tick Reviewed, then run again to export", "since": ""})
    for n, note in enumerate(load_notes(run), 1):
        if not note.get("done"):
            out.append({"kind": "note", "talk": "#%d" % n, "what": note.get("text", ""), "next": "",
                        "since": note.get("since", "")})
    return out


def text(run, fetch=False):
    rows = items(run, fetch=fetch)
    if not rows:
        return "%s: nothing waiting" % run.ev["title"]
    lines = ["%s - waiting on %d:" % (run.ev["title"], len(rows))]
    for r in rows:
        lines.append("  [%s] %s - %s%s%s" % (r["kind"], r["talk"], r["what"],
                                             " (since %s)" % r["since"] if r["since"] else "",
                                             " -> " + r["next"] if r["next"] else ""))
    return "\n".join(lines)


def ready_decks(run, copy=True):
    """Held talks whose deck has arrived: the keys catch-up can put through now. Copies a deck that is only on
    origin/main into the work folder first (copy=False: only look, for --dry)."""
    ready = []
    for c in run.cuts().get("cuts", []):
        h = c.get("held")
        if c.get("approved") or not h or "deck" not in str(h).lower():
            continue
        from . import picture
        if picture.find_deck(run, c["key"], c) or (bring_deck(run, c["key"]) if copy else deck_on_main(run, c["key"])):
            ready.append(c["key"])
    return ready


def release(run, keys, by="catchup"):
    """Held talks with their deck in: redo (cut again with the deck), approve, and keep the hold in the cut's history."""
    data = run.cuts()
    stamp = datetime.datetime.now().strftime("%Y-%m-%d %H:%M")
    for c in data["cuts"]:
        if c["key"] in keys:
            c["held_done"] = dict(c.pop("held") if isinstance(c.get("held"), dict) else {"why": str(c.pop("held"))},
                                  released=stamp, by=by)
    run.save_cuts(data)
    for k in keys:
        if k in run.state.get("talks", {}):
            run.request_redo(k, "the deck came in - cut again with the slides")
    ok, held = run.approve(keys, by)
    return ok, held
