"""The scheduled catch-up after a restart (Marek 2026-11-29: "make the update seamless"), with stand-in events:
  - it writes a line every round, even with nothing to do;
  - a step-by-step run cut off mid-step is resumed with `run` (never `ship`);
  - an event waiting for a review, a failed talk and an event with a job running are left alone;
  - an autopilot event cut off is resumed with `ship`;
  - the workbench app comes back when an event still has work.

  env/bin/python tests/catchup_smoke.py
"""
import contextlib
import io
import os
import sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, HERE)
FAILS = []


def check(what, ok, detail=""):
    print("  %s %s%s" % ("ok  " if ok else "FAIL", what, (" - " + str(detail)) if detail else ""))
    if not ok:
        FAILS.append(what)


class FakeRun:
    def __init__(self, eid, auto, talks, busy=None):
        self.ev = {"id": eid, "brand": "testbrand"}
        self._auto, self._busy = auto, busy
        self.state = {"talks": talks}
        self.cfg = {}

    def autopilot(self):
        return self._auto

    def busy(self):
        return self._busy

    def cuts(self):
        return {"cuts": [{"key": k, "approved": True} for k in self.state["talks"]]}


EVENTS = {
    "cut-off": FakeRun("cut-off", False, {"A": {"steps": {"cut": {"status": "done"}, "upload": {"status": "running"}}}}),
    "in-review": FakeRun("in-review", False, {"B": {"steps": {"edit": {"status": "done"}, "review": {"status": "waiting"}}}}),
    "failed": FakeRun("failed", False, {"C": {"steps": {"cut": {"status": "failed"}}}}),
    "busy": FakeRun("busy", False, {"D": {"steps": {"cut": {"status": "running"}}}}, busy="123 run"),
    "auto-cut-off": FakeRun("auto-cut-off", True, {"E": {"steps": {"edit": {"status": "running"}}}}),
}


def main():
    from live_factory import __main__ as cli, machine, pipeline, app, waiting
    resumed, started = [], []
    machine.event_dirs = lambda cfg: {k: "/nowhere/" + k for k in EVENTS}
    pipeline.Run = lambda eid: EVENTS[eid]
    pipeline.settings = lambda: {}
    cli.resume = lambda run, stamp, what="ship": (resumed.append((run.ev["id"], what)) or (1, "log"))
    waiting.ready_decks = lambda run, copy=True: []
    app._port_busy = lambda: False

    class P:
        pid = 7
    import subprocess
    real = subprocess.Popen
    subprocess.Popen = lambda cmd, **kw: started.append(cmd) or P()
    out = io.StringIO()
    try:
        with contextlib.redirect_stdout(out):
            cli.catchup()
    finally:
        subprocess.Popen = real
    text = out.getvalue()
    check("a line every round", "catchup: 5 event(s) on this computer" in text, text.splitlines()[:1])
    check("a step-by-step run cut off is resumed with run", ("cut-off", "run") in resumed, resumed)
    check("waiting for review, failed, busy: left alone",
          not any(e in ("in-review", "failed", "busy") for e, _ in resumed), resumed)
    check("an autopilot run cut off is resumed with ship", ("auto-cut-off", "ship") in resumed, resumed)
    check("the app comes back, no browser", any("serve" in c and "--no-browser" in c for c in started), started)
    print("\n" + ("all good" if not FAILS else "%d failed: %s" % (len(FAILS), ", ".join(FAILS))))
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
