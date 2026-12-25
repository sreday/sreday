"""One YouTube pass of the LIVE factory for an event, on a computer that is not the laptop (Marek 2026-11-29: "offset
this from this machine I'm travelling soon"). The laptop's factory did everything up to the final videos; this does
only the upload pass (ytupload: video, thumbnail, captions, playlist, the site links), exactly as the laptop would.

  python cloud_upload.py <event id> <website checkout> <work root>

Reads events/<event id>/ (state.json, cuts.json, youtube.json, srt/) from this repo and the final videos from the
release named after the event (already downloaded into <work root>/finals by the workflow); writes youtube.json,
state.json and the ship report back into events/<event id>/ for the workflow to commit.

A release.json there with "done": false asks for something smaller: the event's videos that are still private go public
(ytupload.release; "dry": true only looks). How to ask: README.md of the factory, "Late events"."""
import glob
import json
import os
import shutil
import sys
import time


def unfinished(src):
    """An approved, finished, checked talk not on YouTube yet, or still missing its thumbnail / captions / playlist."""
    def load(name):
        try:
            return json.load(open(os.path.join(src, name), encoding="utf-8"))
        except (OSError, ValueError):
            return {}
    if load("release.json").get("done") is False:
        return True
    state, cuts, yt = load("state.json"), load("cuts.json"), load("youtube.json")
    approved = {c.get("key") for c in cuts.get("cuts") or [] if c.get("approved")}
    for key, t in (state.get("talks") or {}).items():
        rec = yt.get(key) or {}
        if rec.get("id"):
            if any(rec.get(x) is not True for x in ("thumbnail", "captions", "playlist")) or rec.get("captions_en") is False:
                return True
        elif t.get("finished") and t.get("selfcheck_ok") and key in approved:
            return True
    return False


if sys.argv[1:2] == ["--todo"]:                        # the workflow's "anything to do?" - no factory needed
    base = os.path.join(os.path.dirname(os.path.abspath(__file__)), "events")
    names = sys.argv[2:] or (sorted(os.listdir(base)) if os.path.isdir(base) else [])
    n = sum(1 for e in names if unfinished(os.path.join(base, e)))
    print(n if not sys.argv[2:] else int(n > 0))
    sys.exit(0)

event_id, website, root = sys.argv[1], os.path.abspath(sys.argv[2]), os.path.abspath(sys.argv[3])
here = os.path.dirname(os.path.abspath(__file__))
src = os.path.join(here, "events", event_id)
lf = os.path.join(website, "live-factory")
sys.path.insert(0, lf)

overlay = os.path.join(root, "settings.cloud.yml")
os.makedirs(root, exist_ok=True)
with open(overlay, "w", encoding="utf-8") as f:
    json.dump({"work_root": os.path.join(root, "work"), "proofread_claude": False}, f)   # JSON is YAML
os.environ["LIVE_FACTORY_SETTINGS"] = overlay

from live_factory import events, machine, pipeline   # noqa: E402

cfg = pipeline.settings()
ask = os.path.join(src, "release.json")
asked = json.load(open(ask, encoding="utf-8")) if os.path.exists(ask) else {}
if asked.get("done") is False:
    from live_factory import ytupload
    lines, left = ytupload.release(events.event(cfg, event_id), cfg, dry=bool(asked.get("dry")))
    print("\n".join("  " + line for line in lines), flush=True)
    tries = int(asked.get("tries") or 0) + 1               # one not opened (YouTube's day used up): the next pass goes on,
    asked.update(done=bool(asked.get("dry")) or left == 0 or tries >= 4, left=left, tries=tries, said=lines,   # 4 at most
                 at=time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()))
    with open(ask, "w", encoding="utf-8") as f:
        json.dump(asked, f, indent=1, ensure_ascii=False)
if not os.path.exists(os.path.join(src, "cuts.json")):    # nothing was handed over for an upload
    sys.exit(0)
work = machine.event_dir(cfg, event_id)
os.makedirs(work, exist_ok=True)
for name in os.listdir(src):
    p = os.path.join(src, name)
    (shutil.copytree(p, os.path.join(work, name), dirs_exist_ok=True) if os.path.isdir(p)
     else shutil.copy2(p, os.path.join(work, name)))

run = pipeline.Run(event_id)
final_dir = run.final_dir
os.makedirs(final_dir, exist_ok=True)
for mp4 in glob.glob(os.path.join(root, "finals", "*.mp4")):
    dst = os.path.join(final_dir, os.path.basename(mp4))
    if not os.path.exists(dst):
        os.symlink(mp4, dst)
missing = [k for k, t in run.state["talks"].items() if t.get("finished") and not os.path.exists(run.final_path(k))]
print("finals here: %d, missing: %s" % (len(glob.glob(os.path.join(final_dir, "*.mp4"))), ", ".join(missing) or "none"))

with run.job("upload"):
    for line in run.youtube_pass():
        print("  " + line, flush=True)
    try:
        print("  report: " + str(run.ship_report()))
    except Exception as ex:                              # noqa: BLE001
        print("  report not written: %s" % ex)

for name in ("youtube.json", "state.json", "ship report.md"):
    p = os.path.join(work, name)
    if os.path.exists(p):
        shutil.copy2(p, os.path.join(src, name))
done = json.load(open(os.path.join(src, "youtube.json"), encoding="utf-8")) if os.path.exists(
    os.path.join(src, "youtube.json")) else {}
up = sum(1 for k, r in done.items() if isinstance(r, dict) and r.get("id") and not k.startswith("_"))
print("on YouTube: %d of %d" % (up, sum(1 for t in run.state["talks"].values() if t.get("finished"))))
