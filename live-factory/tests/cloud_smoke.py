"""The upload handed to GitHub (cloud.py), with stand-ins for gh and git - nothing leaves this computer:
  - not handed off while a talk is not finished, or when the cloud has no sign-in for the brand (the line says how);
  - handed off when the work is done: state copied (cuts.json there without the mark), finals uploaded once with
    their names as labels, the laptop's cuts.json marked;
  - a marked event uploads nothing from this computer (ytupload.event_pass);
  - the catch-up brings the cloud's youtube.json home.

  env/bin/python tests/cloud_smoke.py
"""
import json
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, HERE)
FAILS = []


def check(what, ok, detail=""):
    print("  %s %s%s" % ("ok  " if ok else "FAIL", what, (" - " + str(detail)) if detail else ""))
    if not ok:
        FAILS.append(what)


def main():
    from live_factory import cloud, ytupload
    tmp = tempfile.mkdtemp(prefix="live-factory-cloud-")
    work, gh_root = os.path.join(tmp, "work"), os.path.join(tmp, "GitHub")
    final = os.path.join(work, "final videos for YouTube")
    os.makedirs(final)
    os.makedirs(os.path.join(gh_root, "live-factory-cloud", ".git"))
    os.makedirs(os.path.join(gh_root, "brandrepo", "2026-x-q4"))
    cuts = {"cuts": [{"key": "A", "approved": True}, {"key": "B", "approved": True}]}
    json.dump(cuts, open(os.path.join(work, "cuts.json"), "w"))
    json.dump({"talks": {}}, open(os.path.join(work, "state.json"), "w"))

    class Run:
        cfg = {"github_root": gh_root, "brands": {"testbrand": {"repo": "brandrepo"}}}
        ev = {"id": "testbrand-2026-x-q4", "brand": "testbrand", "title": "Test 2026 X Q4",
              "path": os.path.join(gh_root, "brandrepo", "2026-x-q4")}
        dir, final_dir, srt_dir = work, final, os.path.join(work, "srt")
        cuts_path = os.path.join(work, "cuts.json")
        state = {"talks": {"A": {"finished": "x", "selfcheck_ok": True}, "B": {"finished": None}}}

        def cuts(self):
            return json.load(open(self.cuts_path))

        def final_path(self, k):
            return os.path.join(final, "%s - Test.mp4" % k)
    run = Run()
    for k in "AB":
        open(run.final_path(k), "wb").write(b"x" * 10)
    calls, assets, secrets = [], {}, {"SITE_PUSH_TOKEN"}

    def fake(cmd, cwd=None, timeout=0):
        calls.append(cmd)
        if cmd[:3] == ["gh", "secret", "list"]:
            return 0, "".join("%s\t2026\n" % s for s in secrets), ""
        if cmd[:3] == ["gh", "release", "upload"]:
            path, label = cmd[-1].split("#")
            assets[label] = os.path.getsize(path)
        if cmd[:2] == ["gh", "api"]:
            return 0, json.dumps([{"label": k, "size": v} for k, v in assets.items()]), ""
        if cmd[:3] == ["git", "remote", "get-url"]:
            return 0, "https://github.com/someone/brandrepo.git\n", ""
        if cmd[:3] == ["git", "diff", "--cached"]:
            return 1, "", ""
        return 0, "", ""
    cloud._run = fake
    cloud.CODE = os.path.join(tmp, "code")
    os.makedirs(cloud.CODE)

    ok, line = cloud.handoff(run)
    check("a talk not finished: not handed off", not ok and "B not finished" in line, line)
    run.state["talks"]["B"] = {"finished": "x", "selfcheck_ok": True}
    ok, line = cloud.handoff(run)
    check("no sign-in for the brand: not handed off, the line says how",
          not ok and "gh secret set YOUTUBE_TESTBRAND" in line, line)
    secrets.add("YOUTUBE_TESTBRAND")
    ok, line = cloud.handoff(run)
    dst = os.path.join(gh_root, "live-factory-cloud", "events", run.ev["id"])
    check("work done + sign-in: handed off", ok, line)
    check("finals in the release, by their names", sorted(assets) == ["A - Test.mp4", "B - Test.mp4"], assets)
    check("the cloud's cuts.json has no mark", "youtube_elsewhere" not in json.load(open(os.path.join(dst, "cuts.json"))))
    check("where.json names the brand repo and folder",
          json.load(open(os.path.join(dst, "where.json"))) == {"repo": "someone/brandrepo", "dir": "brandrepo",
                                                               "folder": "2026-x-q4"})
    check("the laptop is marked", cloud.is_handed_off(run), run.cuts().get("youtube_elsewhere"))
    n = sum(1 for c in calls if c[:3] == ["gh", "release", "upload"])
    ok, line = cloud.handoff(run)
    check("again: nothing uploaded twice", ok and sum(1 for c in calls if c[:3] == ["gh", "release", "upload"]) == n, line)
    lines = list(ytupload.event_pass(run))
    check("a marked event uploads nothing here", lines and "not from this computer" in lines[0], lines)
    json.dump({"A": {"id": "v1"}, "_playlist": {}}, open(os.path.join(dst, "youtube.json"), "w"))
    line = cloud.bring_home(run)
    check("the catch-up brings the links home", line and "1 video" in line and
          json.load(open(os.path.join(work, "youtube.json")))["A"]["id"] == "v1", line)
    check("nothing new: quiet", cloud.bring_home(run) is None)
    print("\n" + ("all good" if not FAILS else "%d failed: %s" % (len(FAILS), ", ".join(FAILS))))
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
