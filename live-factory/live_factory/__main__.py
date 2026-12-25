"""LIVE talk factory command line. Events are <brand>-<folder>, e.g. sreday-2026-london-q1.

  python -m live_factory add <event> <file or folder ...> [--day N] [--track T] [--in-place]
                                       register recordings (copied in from the card; --in-place reads them where they
                                       are). --track is the schedule track (1, 2 ...) or the room ("screen 2"); a day
                                       with one track needs only --day
                                       --sound: the files are a separate sound recording (a recorder on the
                                       desk); .wav/.mp3/.m4a/... files are taken as sound by themselves
  python -m live_factory analyse <event> [r1 r2 ...]   levels, Whisper transcript, stills, review copy (local, free);
                                                       then places every separate sound recording on the videos
  python -m live_factory sync <event> [--again]        place the separate sound recordings on the videos (again)
  python -m live_factory look <event> ["<talk>" ...] [--again]
                                                       the picture pass before the run: deck pages found on screen,
                                                       night mode, the separate sound - per talk, with a before/after
                                                       sheet cuts/<talk>.picture.jpg (all cuts, or the talks named)
  python -m live_factory clipping <event> ["<talk>" ...] [--again]
                                                       which talks have saturated (clipped) sound, and where - before
                                                       the run (look does it too); those get the repair tools tried
  python -m live_factory ends <event> ["<talk>" ...] [--again]
                                                       every talk's sharp start and end (the speaker's first words,
                                                       the last sentence before the Q&A), heard closely; writes
                                                       ends_brief.md for Claude to confirm (run does it too)
  python -m live_factory brief <event>                 segment_brief_<track>.md for Claude's lineup match
  python -m live_factory draft <event> [--replace]     a first automatic guess at cuts.json (keeps approved cuts)
  python -m live_factory cuts <event> [file.json]      check cuts.json (or take this file as the new one) and list it
  python -m live_factory frame <event> <rec> <h:mm:ss> one still at that moment (prints the jpg's path)
  python -m live_factory run <event>                   approved cuts -> cut -> Descript edit; reviewed ones -> export
  python -m live_factory review <event> "<talk>"|--all  mark talks reviewed in Descript (or tick them in the app)
  python -m live_factory retry <event> "<talk>"        retry one talk from its failed step
  python -m live_factory redo <event> "<talk>" [why]   flag a talk to be cut again and re-uploaded (a fresh
                                                       composition "<talk> (redo N)") on the next run
  python -m live_factory unpause <event>               clear "edits paused" after checking the talk in Descript
  python -m live_factory publish                       update the Factory tab of sreday.com/factory now
  python -m live_factory youtube <event>               <event>/YouTube items.txt again (+ each talk's video link)
  python -m live_factory sitetext <event> [--dry]      the transcripts of the talks whose video is public, folded
                                                       under the video on the brand site (closed: crawlers read it);
                                                       the catch-up does this every round
  python -m live_factory sitetext --backfill [--dry] [--limit=N]
                                                       older talks (before the factory, other computers): every
                                                       talk video on the SREday/LLMday/PLATFORMday/PEC sites without
                                                       a transcript gets one from the captions YouTube shows (no API
                                                       allowance used); one push per repo at the end
  python -m live_factory autopilot <event> on|off      the event runs on its own to YouTube: Claude approves the
                                                       cuts, the factory checks each final itself (no review in
                                                       Descript), the checked talks go to the brand's channel
  python -m live_factory whole <event> [on|off]        on = Marek shipped the WHOLE event, this is all the material:
                                                       talks without a recording count as missing and get a grey
                                                       "No recording" button on the site. Never for a named track
  python -m live_factory approve <event> ["<talk>"...] [--by NAME]
                                                       gate 1 by Claude on autopilot (all cuts when none named; a
                                                       talk with flagged sharp ends is held, never guessed)
  python -m live_factory selfcheck <event> ["<talk>"...] [--again]
                                                       the factory's own look at the finished videos (edges heard
                                                       again, silences, black picture, loudness, length)
  python -m live_factory upload <event> ["<talk>"...]  the checked talks to the brand's YouTube channel: private,
                                                       public 5 weeks after the event at 09:00 local, thumbnail,
                                                       captions, the event's playlist
  python -m live_factory release <event> [--dry]       the event's videos that are still private go public now, once
                                                       its five weeks are over (a late event goes up public by itself;
                                                       this is for videos put up private with a later date)
  python -m live_factory ship <event>                  the whole night in one job, after the judgment calls: run,
                                                       failed talks again later, YouTube's next day when its limit is
                                                       hit, the ship report - nothing waits for a person
  python -m live_factory waiting [<event>] [--fetch]   the "Waiting on" list: held talks (waiting for a deck ...),
                                                       talks not cut, stopped, problematic, notes; every event when
                                                       none is named (--fetch: look on the brand repo's main first)
  python -m live_factory waiting <event> add "text"    a free note on the list; `waiting <event> done N` ticks it off
  python -m live_factory restore <event> ["<talk>" ...] the last resort for a deck that never came (restore.py): one
                                                       sharp frame per slide of every talk held for its deck (or
                                                       the talks named) + restore_brief.md for Claude to read into
                                                       deck.json. Nothing ships.
  python -m live_factory restore <event> "<talk>" --build   deck.json -> restored/<talk>.pdf (sticker on every page)
                                                       + the before/after sheet; `waiting` then proposes it, from a
                                                       month after the event
  python -m live_factory restore <event> "<talk>" --serve   on the person's word: the talk ships with the restored deck
  python -m live_factory restore <event> "<talk>" --replace the speaker's own deck came in later: redo with it
  python -m live_factory catchup [--dry]               the scheduled job (login + every 3 h, see SETUP.md): a line in
                                                       local/catchup.log every round; the app started again (no
                                                       browser) while an event has work; a run cut off (dead battery,
                                                       restart, an OS update) -> `run` again, `ship` on autopilot;
                                                       autopilot only: a held talk whose deck came in -> redo with the
                                                       slides, approve, ship; a checked talk not on YouTube yet or a
                                                       thumbnail/captions/playlist still to add -> its upload pass
  python -m live_factory report <event>                <work folder>/ship report.md: on YouTube / problematic /
                                                       stopped / missing, credits, Descript leftovers
  python -m live_factory vault pack <file>              this computer's sign-ins (YouTube channels + Descript token)
                                                       into one file - for the person's private Drive vault
  python -m live_factory vault install <file> [--keep] a vault file's sign-ins onto this computer (then deleted)
  python -m live_factory youtube-login <brand> <client_secret.json>
                                                       one-time per channel (the person, in the browser): pick the
                                                       brand's channel; the token stays on this computer
  python -m live_factory leftovers <event>             list the Descript compositions failed uploads left behind
                                                       (empty or unedited twins of a talk) for deleting by hand
  python -m live_factory status <event>
  python -m live_factory serve [<event>] [--no-browser] the local app on http://localhost:8043, opened on the event
                                                       (an older app still running is replaced)
  python -m live_factory doctor                        check this machine
  python -m live_factory setup                         one-time setup (Descript token, launcher, check)
"""
import getpass
import json
import os
import socket
import stat
import sys

from . import events, machine, pipeline, saturation, segment


def print_doctor(check_descript=True):
    bad = 0
    for c in machine.doctor(pipeline.settings(), check_descript):
        mark = "OK  " if c["ok"] else ("FIX " if c["required"] else "opt ")
        bad += (not c["ok"] and c["required"])
        print("  %s %-24s %s" % (mark, c["name"], c["detail"]))
        if not c["ok"] and c["fix"]:
            print("       -> %s" % c["fix"])
    print("\n  ready to run." if not bad else "\n  %d thing(s) to fix before running." % bad)
    return bad


def setup():
    here = pipeline.HERE
    local = os.path.join(here, "settings.local.yml")
    if not os.path.exists(local):
        name = socket.gethostname()
        if sys.stdin.isatty():
            try:
                name = input("Name for this machine [%s]: " % name).strip() or name
            except EOFError:
                pass
        with open(local, "w", encoding="utf-8") as f:
            f.write("# this machine only (git-ignored). Anything from settings.yml can be overridden here.\n"
                    "machine_name: %s\n# work_root: D:/video-factory    # where the \"video factory - <event>\" folders go; default: the Desktop\n" % name)
        print("wrote " + local)
    if not machine.read_token() and sys.stdin.isatty():
        print("\nDescript API token (Descript > Settings > API tokens). Stored on this machine only, never in git.")
        tok = getpass.getpass("token (hidden): ").strip()
        if tok:
            print("stored as " + machine.store_token(tok))
    desk = machine.desktop()
    if os.name == "nt":
        path = os.path.join(desk, "LIVE talk factory.cmd")
        with open(path, "w", encoding="utf-8") as f:
            f.write('@start "" "%s"\r\n' % os.path.join(here, "run.cmd"))
    else:
        path = os.path.join(desk, "LIVE talk factory.command")
        with open(path, "w", encoding="utf-8") as f:
            f.write('#!/bin/bash\n"%s"\n' % os.path.join(here, "run.sh"))
        os.chmod(path, os.stat(path).st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)
    print("launcher: " + path + "\n\nchecking this machine:")
    return print_doctor()


def flag(argv, name, has_value=True):
    """Pull --name [value] out of argv; returns (value or True/None, argv without it)."""
    if name not in argv:
        return None, argv
    i = argv.index(name)
    if not has_value:
        return True, argv[:i] + argv[i + 1:]
    if i + 1 >= len(argv):
        raise SystemExit("%s needs a value" % name)
    return argv[i + 1], argv[:i] + argv[i + 2:]


def list_cuts(run, data):
    recs = run.state["recordings"]
    for c in data["cuts"]:
        parts = " + ".join("%s %s-%s" % (p["rec"], segment.stamp(p["start"]), segment.stamp(p["end"])) for p in c["parts"])
        mins = sum(p["end"] - p["start"] for p in c["parts"]) / 60
        print("  %s %-32s %-40s %5.1f min  %-6s %s" % ("✓" if c.get("approved") else " ", c["key"][:32], parts, mins,
                                                     c.get("confidence", ""), c.get("reason", "")[:60]))
        for f in c.get("flags") or []:
            print("      FLAG  " + f)
        for n in c.get("notes") or []:
            print("      note  " + n)
    for s in data.get("skipped", []):
        print("  - %-32s NOT CUT: %s" % (s["key"][:32], s.get("why", "")))
    for k in data.get("missing") or []:
        print("  ? %-32s in the lineup, neither cut nor skipped" % k[:32])
    if not recs:
        print("  (no recordings yet)")


def interrupted(run):
    """A run cut off (dead battery, restart, crash): approved talks left mid-step with no job running, or
    approved talks never started. A talk stopped on a failed step is a judgment call - not resumed here."""
    out = []
    for c in run.cuts()["cuts"]:
        if not c.get("approved"):
            continue
        t = run.state["talks"].get(c["key"]) or {}
        steps = t.get("steps") or {}
        if t.get("finished") or any((v or {}).get("status") == "failed" for v in steps.values()):
            continue
        if not steps:
            out.append("%s (not started)" % c["key"])
        elif any((v or {}).get("status") == "running" for v in steps.values()):
            out.append("%s (cut off at %s)" % (c["key"], next(k for k, v in steps.items() if (v or {}).get("status") == "running")))
    return out


def resume(run, stamp, what="ship"):
    """`ship <event>` (or `run <event>` for a step-by-step event) again in the background, the computer kept awake
    while it runs (its own log in local/)."""
    import subprocess
    here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    log = os.path.join(here, "local", "%s-resume.log" % run.ev["id"])
    os.makedirs(os.path.dirname(log), exist_ok=True)
    cmd = [sys.executable, "-m", "live_factory", what, run.ev["id"]]
    if sys.platform == "darwin":
        cmd = ["caffeinate", "-ims"] + cmd                # awake (lid open, on power) until ship ends
    env = dict(os.environ, PYTHONUTF8="1")
    with open(log, "a", encoding="utf-8") as f:
        f.write("\n== %s %s resumed by catchup\n" % (stamp, what))
        f.flush()
        kw = {"creationflags": 0x00000008 | 0x00000200} if os.name == "nt" else {"start_new_session": True}
        p = subprocess.Popen(cmd, cwd=here, env=env, stdout=f, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL, **kw)
    return p.pid, log


def app_back(events, stamp):
    """After a restart (a macOS update, a dead battery) the workbench app is gone while an event still has work:
    start it again quietly - no browser window pops up at login (LLMday London 2026 Q4, 2026-11-29)."""
    import subprocess
    from live_factory import app
    if app._port_busy():
        return
    left = []
    for event_id in events:
        try:
            run = pipeline.Run(event_id)
        except Exception:                                # noqa: BLE001 - an event no longer in the brand repo
            continue
        if run.busy() or any(not t.get("finished") for t in run.state["talks"].values()) or interrupted(run):
            left.append(event_id)
    if not left:
        return
    here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    log = os.path.join(here, "local", "app.log")
    kw = {"creationflags": 0x00000008 | 0x00000200} if os.name == "nt" else {"start_new_session": True}
    with open(log, "a", encoding="utf-8") as f:
        p = subprocess.Popen([sys.executable, "-m", "live_factory", "serve", left[0], "--no-browser"], cwd=here,
                             env=dict(os.environ, PYTHONUTF8="1"), stdout=f, stderr=subprocess.STDOUT,
                             stdin=subprocess.DEVNULL, **kw)
    print("%s app started again (pid %d, http://localhost:%d/?event=%s)" % (stamp, p.pid, app.PORT, left[0]), flush=True)


def catchup(dry=False):
    """The scheduled job (SETUP.md): every autopilot event on this computer whose upload is not finished - a checked
    talk not on YouTube, or a thumbnail/captions/playlist still to add (the day's YouTube quota ran out, the machine
    was off) - gets its upload pass. An event with a job running is left for the next round. Marek 2026-11-28: "so
    if a machine resets no talks are left strayed"."""
    import datetime
    from live_factory import machine, ytupload
    cfg = pipeline.settings()
    stamp = datetime.datetime.now().strftime("%Y-%m-%d %H:%M")
    events = sorted(machine.event_dirs(cfg))
    # one line every round, even with nothing to do: after a restart (a macOS update at 10:22, LLMday London 2026 Q4)
    # the log showed nothing and nobody could tell the catch-up had run
    print("%s catchup: %d event(s) on this computer" % (stamp, len(events)), flush=True)
    if not dry:
        app_back(events, stamp)
    for event_id in events:
        try:
            run = pipeline.Run(event_id)
        except Exception as ex:                          # noqa: BLE001 - an event no longer in the brand repo
            print("%s %s: skipped - %s" % (stamp, event_id, ex))
            continue
        # the transcripts of videos that went public since the last round, onto the brand site (sitetext.py,
        # Marek 2026-12-12); every round, whatever else the event is doing, and never in the way of it
        try:
            from live_factory import sitetext
            line = sitetext.hand_over(run, dry=dry)
        except Exception as ex:                          # noqa: BLE001
            line = "site transcripts not done - %s" % ex
        if line:
            print("%s %s: %s" % (stamp, event_id, line), flush=True)
        # the last resort for decks that never came (restore.py, Marek 2026-12-15): once the event is three weeks old
        # the frames of every talk still held for its deck are made ready to be read, and the Deck dump job - which
        # stops looking 14 days after an event - is started for the event once a day, so a late deck still lands
        try:
            from live_factory import restore
            if not run.busy():
                for line in restore.catchup(run, dry=dry):
                    print("%s %s: %s" % (stamp, event_id, line), flush=True)
        except Exception as ex:                          # noqa: BLE001 - never in the way of the uploads
            print("%s %s: restored decks not looked at - %s" % (stamp, event_id, str(ex)[:160]), flush=True)
        if not run.autopilot():
            # a step-by-step run cut off by a restart or a dead battery (Marek 2026-11-29: "make the update
            # seamless"): the approved talks carry on to Descript / the export - never further than `run` goes
            cut_off = interrupted(run)
            if cut_off and not run.busy():
                if dry:
                    print("%s %s: would resume run - %s" % (stamp, event_id, "; ".join(cut_off)))
                else:
                    pid, log = resume(run, stamp, "run")
                    print("%s %s: run resumed (pid %d, log %s) - %s" % (stamp, event_id, pid, log, "; ".join(cut_off)))
            continue
        # held talks whose deck came in (the deck dump, the work folder): redo with the slides, approve, ship
        # (waiting.py; Marek 2026-11-28: "nudge speakers ... we have to keep track somewhere")
        from live_factory import waiting
        ready = waiting.ready_decks(run, copy=not dry) if not run.busy() else []
        if ready:
            if dry:
                print("%s %s: would put the deck in and ship - %s" % (stamp, event_id, ", ".join(ready)))
            else:
                ok, held = waiting.release(run, ready)
                pid, log = resume(run, stamp)
                print("%s %s: deck in, shipping (pid %d, log %s) - %s%s" % (
                    stamp, event_id, pid, log, ", ".join(ok),
                    "; still held: " + "; ".join("%s (%s)" % kv for kv in held.items()) if held else ""))
            continue
        cut_off = interrupted(run)
        if cut_off:
            # Marek 2026-11-28: "a laptop going dead battery mid run is unfortunately a real scenario ... we want to
            # always be able to resume". ship picks up where the run stopped (Descript's credit guards reuse a
            # composition already made); its YouTube pass comes at its end.
            if run.busy():
                print("%s %s: %d talk(s) to resume, a job is running (%s) - next round" % (stamp, event_id, len(cut_off), run.busy()))
            elif dry:
                print("%s %s: would resume ship - %s" % (stamp, event_id, "; ".join(cut_off)))
            else:
                pid, log = resume(run, stamp)
                print("%s %s: ship resumed (pid %d, log %s) - %s" % (stamp, event_id, pid, log, "; ".join(cut_off)))
            continue
        if ytupload.shelved(run.cfg, run.ev["brand"]):
            continue
        from live_factory import cloud
        if cloud.is_handed_off(run):
            # the cloud uploads this one (cloud.py): only its links come home
            line = None if dry else cloud.bring_home(run)
            if line:
                print("%s %s: %s" % (stamp, event_id, line))
            continue
        try:
            with open(ytupload.state_path(run), encoding="utf-8") as f:
                yt = json.load(f)
        except (OSError, ValueError):
            yt = {}
        todo = []
        # replaced videos the person asked to delete (youtube.json "delete_old": true on the new one; the factory
        # never deletes a video that has been public by itself)
        gone = [(k, r) for k, r in yt.items() if isinstance(r, dict) and r.get("delete_old") is True and
                r.get("replaces") and not r.get("old_deleted")]
        todo += ["%s (delete the old %s)" % (k, ", ".join(r["replaces"])) for k, r in gone]
        approved = {c["key"] for c in run.cuts()["cuts"] if c.get("approved")}   # held talks wait (waiting.py)
        for key, t in run.state["talks"].items():
            rec = yt.get(key) or {}
            if rec.get("id"):
                extras = ytupload.missing(rec)
                if extras:
                    todo.append("%s (%s)" % (key, ", ".join(extras)))
            elif t.get("finished") and t.get("selfcheck_ok") and key in approved:
                todo.append("%s (not on YouTube)" % key)
        if not todo:
            continue
        if run.busy():
            print("%s %s: %d to finish, a job is running (%s) - next round" % (stamp, event_id, len(todo), run.busy()))
            continue
        print("%s %s: %d to finish - %s" % (stamp, event_id, len(todo), "; ".join(todo)))
        if dry:
            continue
        with run.job("upload"):
            if gone:
                try:
                    client = ytupload.YouTube.for_brand(run.ev["brand"])
                    for k, r in gone:
                        left = [v for v in r["replaces"] if v not in (r.get("deleted") or [])]
                        for vid in left:
                            ok, why = client.delete(vid)
                            st = None if ok else client.status(vid)
                            if ok or st is None and "quota" not in why:   # deleted, or already gone
                                r.setdefault("deleted", []).append(vid)
                                print("  youtube: %s - the old video %s deleted" % (k, vid))
                            else:
                                print("  youtube: %s - the old video %s not deleted yet: %s" % (k, vid, why[:120]))
                        r["old_deleted"] = all(v in (r.get("deleted") or []) for v in r["replaces"])
                    with ytupload.upload_lock(run):
                        cur = json.load(open(ytupload.state_path(run), encoding="utf-8"))
                        for k, r in gone:
                            cur[k].update(deleted=r.get("deleted", []), old_deleted=r["old_deleted"])
                        tmp = ytupload.state_path(run) + ".tmp"
                        with open(tmp, "w", encoding="utf-8") as f:
                            json.dump(cur, f, indent=1, ensure_ascii=False)
                        os.replace(tmp, ytupload.state_path(run))
                except Exception as ex:                  # noqa: BLE001 - next round
                    print("  youtube: deleting old videos stopped - %s" % str(ex)[:200])
            for line in run.youtube_pass():
                print("  " + line)
            print("  report: " + run.ship_report())
    return 0


def main(argv):
    for stream in (sys.stdout, sys.stderr):              # "Łukasz", "✓" on a Windows console without PYTHONUTF8
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError):
            pass
    if not argv or argv[0] in ("-h", "--help") or "-h" in argv[1:2] or "--help" in argv[1:2]:
        print(__doc__)
        return
    cmd = argv[0]
    if cmd == "doctor":
        sys.exit(1 if print_doctor() else 0)
    if cmd == "catchup":
        sys.exit(catchup(dry="--dry" in argv[1:]))
    if cmd == "sitetext" and "--backfill" in argv:      # older talks: YouTube's captions, every brand site
        from live_factory import sitetext
        lim = [a.split("=", 1)[1] for a in argv if a.startswith("--limit=")]
        sitetext.backfill(pipeline.settings(), dry="--dry" in argv, limit=int(lim[0]) if lim else None)
        return
    if cmd == "waiting" and (len(argv) < 2 or argv[1].startswith("--")):   # every event on this computer
        from live_factory import machine, waiting
        for event_id in sorted(machine.event_dirs(pipeline.settings())):
            try:
                print(waiting.text(pipeline.Run(event_id), fetch="--fetch" in argv))
            except Exception as ex:                  # noqa: BLE001 - an event no longer in the brand repo
                print("%s: skipped - %s" % (event_id, ex))
        return
    if cmd == "setup":
        sys.exit(1 if setup() else 0)
    if cmd == "serve":
        from . import app
        rest = [a for a in argv[1:] if a != "--no-browser"]
        app.serve(rest[0] if rest else None, browser="--no-browser" not in argv)
        return
    if cmd == "publish":
        from . import publish
        print(publish.publish())
        return
    if cmd == "vault":                                   # the sign-ins follow the person (vault.py)
        from . import vault
        if len(argv) < 3 or argv[1] not in ("pack", "install"):
            raise SystemExit("vault pack <file> | vault install <file> [--keep]")
        if argv[1] == "pack":
            brands, desc = vault.pack(argv[2])
            print("packed: YouTube %s, Descript token %s -> %s" % (", ".join(brands) or "none", "yes" if desc else "no",
                                                                   argv[2]))
        else:
            for line in vault.install(argv[2], keep="--keep" in argv):
                print(line)
        return
    if cmd == "youtube-login":
        from . import ytupload
        if len(argv) < 3:
            raise SystemExit("youtube-login <brand> <client_secret.json>")
        ytupload.login(argv[1], argv[2], pipeline.settings())
        return
    if len(argv) < 2:
        raise SystemExit(__doc__)
    if cmd == "release":                                 # needs the sign-in and the website, no work folder
        from . import ytupload
        cfg = pipeline.settings()
        lines, left = ytupload.release(events.event(cfg, argv[1]), cfg, dry="--dry" in argv)
        print("\n".join(lines))
        sys.exit(1 if left and "--dry" not in argv else 0)
    run = pipeline.Run(argv[1])
    try:
        dispatch(run, cmd, argv)
    except pipeline.SpaceError as ex:
        raise SystemExit("NOT ENOUGH DISK SPACE: %s" % ex)


def datetime_today():
    import datetime
    return datetime.date.today().isoformat()


def dispatch(run, cmd, argv):
    if cmd in ("add", "unpause", "redo", "retry", "run", "ship", "analyse", "approve", "autopilot", "whole") and run.busy():
        raise SystemExit("a job is running on this event (%s) - wait for it to finish first" % run.busy())
    if cmd == "sitetext":                                # the public videos' transcripts onto the brand site
        from live_factory import sitetext
        print(sitetext.hand_over(run, dry="--dry" in argv) or "%s: nothing to add (no public video with a transcript "
              "missing from the site)" % run.ev["id"])
        return
    if cmd == "add":
        day, rest = flag(argv[2:], "--day")
        track, rest = flag(rest, "--track")
        in_place, rest = flag(rest, "--in-place", has_value=False)
        sound, rest = flag(rest, "--sound", has_value=False)
        ids = run.add(rest, day=day, track=track, in_place=bool(in_place), sound=bool(sound))
        print("added: %s - next: python -m live_factory analyse %s" % (", ".join(ids) or "nothing new", run.ev["id"]))
    elif cmd == "analyse":
        with run.job("analyse"):
            run.analyse(argv[2:] or None)
        print(json.dumps(pipeline.summary(run.state), indent=1))
    elif cmd == "sync":
        again, _ = flag(argv[2:], "--again", has_value=False)
        with run.job("sync"):
            run.sync_sound(force=bool(again))
        for sid, d in run.syncs().items():
            print("%s (%s):" % (sid, run.state["recordings"][sid]["file"]))
            for n in d.get("notes") or []:
                print("  " + n)
        if not run.syncs():
            print("no separate sound recordings placed (add them with: add <event> <file> --day N --sound)")
    elif cmd == "look":
        again, rest = flag(argv[2:], "--again", has_value=False)
        cuts = run.cuts()["cuts"]
        if rest:
            cuts = [c for c in cuts if c["key"] in rest]
            missing = set(rest) - {c["key"] for c in cuts}
            if missing:
                raise SystemExit("no cut for: %s" % ", ".join(sorted(missing)))
        def report(key, plans, deck, notes, snd):
            c = next(x for x in cuts if x["key"] == key)
            lines = ["%s%s" % (key, "" if c.get("approved") else "  (not approved yet)")] + ["  " + n for n in notes + snd]
            sheet = os.path.join(run.cut_dir, key + ".picture.jpg")
            if os.path.exists(sheet):
                lines.append("  before/after: " + sheet)
            print("\n".join(lines), flush=True)
        with run.job("look"):
            run.look_all([c["key"] for c in cuts], force=bool(again), report=report)
    elif cmd == "clipping":
        again, rest = flag(argv[2:], "--again", has_value=False)
        cuts = [c for c in run.cuts()["cuts"] if not rest or c["key"] in rest]
        hit = []
        for c in cuts:
            padded, _, _ = run.padded(c["key"], c["parts"])
            r = run.clipping_for(c["key"], c, padded, force=bool(again))
            print("%-45s %s%s" % (c["key"][:45], saturation.describe(r), (" at " + ", ".join(
                segment.stamp(w) for w in r["where"][:6])) if r["where"] else ""), flush=True)
            if r.get("saturated"):
                hit.append(c["key"])
        print("saturated: %s" % (", ".join(hit) if hit else "none") + (
            "" if saturation.tools_available(run.cfg) else
            "  (no repair tools installed: Studio Sound 100% only - requirements-declip.txt)"))
    elif cmd == "ends":
        again, rest = flag(argv[2:], "--again", has_value=False)
        cuts = [c for c in run.cuts()["cuts"] if not rest or c["key"] in rest]
        with run.job("ends"):
            for c in cuts:
                r = run.ends_for(c["key"], c, force=bool(again))
                if not r:
                    print("%-40s sharp ends off" % c["key"][:40])
                    continue
                print("%s%s\n  starts %s (%+.1f s): \"%s\"\n  ends   %s (%+.1f s): \"%s\"\n  %s | %s" % (
                    c["key"], "  FLAGGED: " + "; ".join(r["flags"]) if r.get("flags") else "",
                    segment.stamp(r["start"]), r["start"] - c["parts"][0]["start"], r.get("first", "")[:70],
                    segment.stamp(r["end"]), r["end"] - c["parts"][-1]["end"], r.get("last", "")[-70:],
                    r.get("why_start", ""), r.get("why_end", "")), flush=True)
            print("brief: " + run.ends_brief([c["key"] for c in cuts]))
    elif cmd == "brief":
        for p in segment.brief(run):
            print(p)
    elif cmd == "draft":
        replace, _ = flag(argv[2:], "--replace", has_value=False)
        old, new = run.cuts(), segment.draft(run)
        keep = {c["key"]: c for c in old["cuts"] if c.get("approved") or (c.get("by") != "draft" and not replace)}
        hand = {s["key"]: s for s in old.get("skipped") or [] if s.get("by") != "draft"}
        data = dict(old, cuts=list(keep.values()) + [c for c in new["cuts"] if c["key"] not in keep and c["key"] not in hand],
                    skipped=list(hand.values()) + [s for s in new["skipped"] if s["key"] not in keep and s["key"] not in hand])
        for p in run.save_cuts(data):
            print("  note: " + p)
        list_cuts(run, segment.annotate(run, run.cuts()))
    elif cmd == "cuts":
        if len(argv) > 2:
            with open(argv[2], encoding="utf-8") as f:
                data = json.load(f)
            for p in run.save_cuts(data):
                print("  note: " + p)
        data = segment.annotate(run, run.cuts())
        for p in segment.validate(run, data):
            print("  " + p)
        list_cuts(run, data)
    elif cmd == "frame":
        from . import media
        sec = segment.parse_stamp(argv[3])
        out = os.path.join(run.rec_dir(argv[2]), "frames", "at_%d.jpg" % sec)
        os.makedirs(os.path.dirname(out), exist_ok=True)
        print(media.still_at(run.rec_path(argv[2]), sec, out))
    elif cmd == "run":
        with run.job("run"):
            run.run()
        print(json.dumps(pipeline.summary(run.state), indent=1))
    elif cmd == "review":
        keys = list(run.state["talks"]) if "--all" in argv else argv[2:]
        for k in keys:
            t = run.state["talks"].get(k)
            if not t:
                raise SystemExit("no talk %r in this run" % k)
            if (t["steps"].get("edit") or {}).get("status") == "done":
                run.set_reviewed(k)
                print("reviewed: " + k)
            else:
                print("not edited in Descript yet: " + k)
    elif cmd == "redo":
        if argv[2] not in run.state["talks"]:
            raise SystemExit("no talk %r in this run" % argv[2])
        run.request_redo(argv[2], " ".join(argv[3:]))
        print("flagged: %s - the next run cuts it again and uploads it as a fresh composition" % argv[2])
    elif cmd == "unpause":
        why = run.state.pop("edits_paused", None)
        run.save()
        print(("edits resumed (was: %s) - press Run" % why) if why else "edits were not paused")
    elif cmd == "retry":
        t = run.state["talks"][argv[2]]
        for step, v in list(t["steps"].items()):
            if v.get("status") in ("failed", "running"):
                del t["steps"][step]
        t["error"] = None
        run.save()
        with run.job("retry"):
            run.run(only=[argv[2]])
    elif cmd == "youtube":
        from . import ytupload
        run.write_youtube()
        print(open(os.path.join(run.dir, "YouTube items.txt"), encoding="utf-8").read())
        when, note = ytupload.release_at(run.ev, run.cfg)
        print("release: %s UTC%s" % (when.strftime("%Y-%m-%d %H:%M"), " (" + note + ")" if note else ""))
        for k, rec in sorted(ytupload.load(run).items()):
            print("  %-32s %s %s %s" % (k[:32], rec.get("url", "-"), rec.get("privacy", ""), rec.get("publish_at", "")))
    elif cmd == "whole":
        from live_factory import tracks
        if len(argv) > 2:
            on = argv[2].lower() in ("on", "true", "yes", "1")
            if not on and tracks.whole(run):
                from live_factory import sitepush
                print(sitepush.push(run.ev, no_recording=[]))   # the buttons come off the site with it
            tracks.set_whole(run, on)
            if on:
                print(run.mark_site())
        print("%s: %s" % (run.ev["title"], "the whole event is delivered" if tracks.whole(run) else
                          "track by track - nothing counts as missing"))
        for x in tracks.lines(run):
            print("  " + x)
        for k in tracks.confirmed(run):
            print("  no recording: " + k)
    elif cmd == "autopilot":
        data = run.cuts()
        if len(argv) > 2:
            data["autopilot"] = argv[2].lower() in ("on", "true", "yes", "1")
            run.save_cuts(data)
        print("autopilot %s for %s" % ("ON" if run.autopilot() else "off", run.ev["title"]))
    elif cmd == "approve":
        by, rest = flag(argv[2:], "--by")
        ok, held = run.approve(rest or None, by or "claude")
        print("approved: %s" % (", ".join(ok) or "none"))
        for k, why in held.items():
            print("HELD %s - %s" % (k, why))
    elif cmd == "selfcheck":
        from . import selfcheck
        again, rest = flag(argv[2:], "--again", has_value=False)
        with run.job("selfcheck"):
            for k, t in sorted(run.state["talks"].items()):
                if rest and k not in rest or not t.get("finished"):
                    continue
                if (t["steps"].get("selfcheck") or {}).get("status") == "done" and not again:
                    st = t["steps"]["selfcheck"]
                else:
                    final = run.final_path(k)
                    lean = os.path.join(run.cut_dir, k + ".mp4")
                    problems, notes = selfcheck.check(final, t, run.cfg, t.get("ends"),
                                                      lean=lean if os.path.exists(lean) else None)
                    t["selfcheck_ok"], t["problems"] = not problems, problems
                    t["doubts"] = run.doubts_for(k, notes)   # with the cut's own note, as the run writes them
                    run.set(k, "selfcheck", "done", problems=problems, notes=notes, doubts=t["doubts"],
                            note=("PROBLEMATIC - not for YouTube: " + "; ".join(problems)) if problems else
                            ("shipped, please check: " + "; ".join(t["doubts"])) if t["doubts"] else
                            "; ".join(notes[:3]) or "all good")
                    st = t["steps"]["selfcheck"]
                print("%s %s\n    %s" % ("PROBLEMATIC" if st.get("problems") else "ok         ", k,
                                         "; ".join(st.get("problems") or st.get("notes") or [])[:400]), flush=True)
    elif cmd == "ship":                              # the whole night in one job (Pipeline.ship)
        with run.job("ship"):
            path = run.ship()
        print("report: %s" % path)
        print(json.dumps(pipeline.summary(run.state), indent=1))
    elif cmd == "upload":
        with run.job("upload"):
            run.youtube_pass(argv[2:] or None)
            print("report: " + run.ship_report())
    elif cmd == "report":
        print(open(run.ship_report(), encoding="utf-8").read())
    elif cmd == "leftovers":
        left = run.find_leftovers()
        for c in left:
            print("%-32s the %-18s one, %s  (%s)" % (c["name"], c["kind"], segment.stamp(c["seconds"]), c["id"]))
        print("%d leftover(s) to delete in Descript" % len(left) if left else "no leftovers in Descript")
    elif cmd == "waiting":
        from live_factory import waiting
        rest = argv[2:]
        if rest[:1] == ["add"] and len(rest) > 1:
            notes = waiting.load_notes(run)
            notes.append({"text": " ".join(rest[1:]), "since": datetime_today(), "done": False})
            waiting.save_notes(run, notes)
        elif rest[:1] == ["done"] and len(rest) > 1:
            notes = waiting.load_notes(run)
            n = int(rest[1].lstrip("#"))
            if not 1 <= n <= len(notes):
                raise SystemExit("no note #%d" % n)
            notes[n - 1]["done"] = datetime_today()
            waiting.save_notes(run, notes)
        print(waiting.text(run, fetch="--fetch" in rest))
    elif cmd == "restore":
        from live_factory import restore
        rest = [a for a in argv[2:] if not a.startswith("--")]
        flags = {a for a in argv[2:] if a.startswith("--")}
        known = {c["key"] for c in run.cuts()["cuts"]}
        if set(rest) - known:
            raise SystemExit("no cut for: %s" % ", ".join(sorted(set(rest) - known)))
        if flags & {"--build", "--serve", "--replace"} and len(rest) != 1:
            raise SystemExit("name one talk")
        try:
            if "--build" in flags:
                with run.job("restore"):
                    pdf, notes = restore.build(run, rest[0])
                    print("\n".join(["%s: restored deck built" % rest[0]] + ["  " + n for n in notes]), flush=True)
                    if "--no-preview" not in flags:
                        pv = restore.preview(run, rest[0])
                        print("  the pages cover %d%% of the talk by what is on screen" % round(100 * pv["shown"]))
                        print("\n".join("  before/after: " + s for s in pv["sheets"]))
            elif "--serve" in flags:
                print("\n".join(restore.serve(run, rest[0])))
            elif "--replace" in flags:
                print("\n".join(restore.replace(run, rest[0])))
            else:
                keys = rest or [c["key"] for c in run.cuts()["cuts"] if restore.held_for_deck(c)]
                if not keys:
                    print("no talk is held for its deck")
                with run.job("restore"):
                    for k in keys:
                        rec = restore.prepare(run, k, force="--again" in flags, on_progress=lambda m: print("  " + m, flush=True))
                        print("%s: %d slide state(s) - %s" % (k, len(rec["states"]),
                                                             os.path.join(restore.folder(run, k), "restore_brief.md")), flush=True)
        except (ValueError, RuntimeError) as ex:
            raise SystemExit(str(ex))
    elif cmd == "status":
        print(json.dumps(pipeline.summary(run.state), indent=1))
    else:
        print(__doc__)


main(sys.argv[1:])
