"""The "Waiting on" list (waiting.py) and the deck-overlay graph, without a brand repo or Descript.

  env/bin/python tests/waiting_smoke.py          (Windows: env\\Scripts\\python.exe tests\\waiting_smoke.py)
"""
import json
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, HERE)
from live_factory import waiting  # noqa: E402

FAILS = []


def check(what, ok, detail=""):
    print("  %s %s%s" % ("ok  " if ok else "FAIL", what, (" - " + str(detail)) if detail else ""))
    if not ok:
        FAILS.append(what)


class FakeRun:
    """Just what waiting.py reads and writes."""

    def __init__(self, folder):
        self.dir = folder
        csv_path = os.path.join(folder, "talks.csv")
        with open(csv_path, "w", encoding="utf-8") as f:
            f.write("YouTube,status,name,track,day,organization,photo,linkedin,linkedin2,twitter,twitter2,title,abstract,"
                    "description,bio\n")
        self.ev = {"title": "TESTday Testcity 2026 Q4", "path": os.path.join(folder, "no-repo"), "id": "testbrand-x",
                   "csv": csv_path, "breaks": [], "rooms": ["main"], "start_time": "2026-11-05T09:00:00+01:00"}
        self.data = {"cuts": [
            {"key": "Ann Lee", "approved": False, "held": {"why": "waiting for the deck", "since": "2026-01-01"}},
            {"key": "Bo Chen", "approved": False, "held": {"why": "waiting for the deck", "since": "2099-01-01"},
             "deck": "decks/bo.pdf"},
            {"key": "Cy Ok", "approved": True}],
            "skipped": [{"key": "Dee Gone", "why": "no-show: the MC says so"},
                        {"key": "Eve Lost", "why": "start lost"},
                        {"key": "Gus Away", "why": "no recording: the files cover the afternoon only"}]}
        self.state = {"talks": {
            "Bo Chen": {"finished": True, "steps": {}},
            "Cy Ok": {"error": "cut: cutting failed: x", "steps": {"cut": {"status": "failed"}}},
            "Fay Two": {"steps": {"review": {"status": "waiting"}}}}}
        self.redone, self.approved = [], []

    def cuts(self):
        return json.loads(json.dumps(self.data))

    def save_cuts(self, data):
        self.data = data

    def request_redo(self, key, why):
        self.redone.append(key)

    def approve(self, keys, by):
        for c in self.data["cuts"]:
            if c["key"] in keys:
                c["approved"] = True
        self.approved += keys
        return keys, {}


def main():
    tmp = tempfile.mkdtemp(prefix="live-factory-waiting-")
    run = FakeRun(tmp)
    rows = waiting.items(run)
    kinds = {(r["kind"], r["talk"]): r for r in rows}
    check("held talk listed, a week old -> nudge again", "nudge" in kinds.get(("held", "Ann Lee"), {}).get("next", ""),
          kinds.get(("held", "Ann Lee")))
    check("held talk with no deck yet -> waiting", kinds.get(("held", "Bo Chen"), {}).get("next") == "waiting for them")
    check("no-show: nothing to get", kinds.get(("not cut", "Dee Gone"), {}).get("next") == "nothing to get (no-show)")
    check("on no recording: not on the Waiting list", ("not cut", "Gus Away") not in kinds)
    check("start lost: asks for material", "material" in kinds.get(("not cut", "Eve Lost"), {}).get("next", ""))
    check("stopped talk with its reason once", kinds.get(("stopped", "Cy Ok"), {}).get("what") == "cut: cutting failed: x")
    check("Descript review counted", ("review", "1 talk(s)") in kinds)
    check("nothing ready without a deck", waiting.ready_decks(run) == [])

    os.makedirs(os.path.join(tmp, "decks"))
    with open(os.path.join(tmp, "decks", "bo.pdf"), "wb") as f:
        f.write(b"%PDF-1.4 test")
    rows = {(r["kind"], r["talk"]): r for r in waiting.items(run)}
    check("deck arrived -> said on the list", "deck is here" in rows[("held", "Bo Chen")]["next"])
    ready = waiting.ready_decks(run)
    check("deck arrived -> ready for catch-up", ready == ["Bo Chen"], ready)
    waiting.release(run, ready)
    bo = next(c for c in run.data["cuts"] if c["key"] == "Bo Chen")
    check("release: approved, redone, hold kept as history", bo.get("approved") and run.redone == ["Bo Chen"]
          and "held" not in bo and bo.get("held_done", {}).get("why") == "waiting for the deck", bo)
    check("release: the other held talk untouched", next(c for c in run.data["cuts"] if c["key"] == "Ann Lee").get("held"))

    notes = [{"text": "ask Sameer for the phone video", "since": "2026-11-28", "done": False}]
    waiting.save_notes(run, notes)
    check("free note listed", any(r["kind"] == "note" for r in waiting.items(run)))
    notes[0]["done"] = "2026-11-29"
    waiting.save_notes(run, notes)
    check("ticked note gone", not any(r["kind"] == "note" for r in waiting.items(run)))

    import inspect
    from live_factory import media
    src = inspect.getsource(media.compose)
    check("deck overlay: no fps filter on the deck input (it buffered a whole slide of video in memory)",
          "fps=%.3f,scale=%d:%d,setsar=1,format=yuv420p[deck]" not in src and "[deck]" in src)

    print("\n" + ("all good" if not FAILS else "FAILED: " + ", ".join(FAILS)))
    sys.exit(1 if FAILS else 0)


if __name__ == "__main__":
    main()
