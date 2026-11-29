"""The scheduled catch-up after a restart (Marek 2026-11-29: "make the update seamless"), with stand-in events:
  - it writes a line every round, even with nothing to do;
  - a step-by-step run cut off mid-step is resumed with `run` (never `ship`);
  - an event waiting for a review, a failed talk and an event with a job running are left alone;
  - an autopilot event cut off is resumed with `ship`;
  - the workbench app comes back when an event still has work;
  - on a low battery no new step starts until the laptop is plugged in (Run.wait_for_power);
  - the Windows "no auto-restart" check reads the registry right and warns before the update pause ends.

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
    from live_factory.pipeline import Run as RealRun                     # before pipeline.Run is stood in for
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
    # the battery floor
    readings = iter([{"percent": 5, "minutes": 3}, {"percent": 4, "minutes": 2}, None])
    machine.on_battery = lambda: next(readings)
    notes = []
    fake = type("R", (), {"cfg": {"battery_floor": 10}, "note": lambda self, m: notes.append(m)})()
    pipeline.time = type("T", (), {"sleep": staticmethod(lambda s: None)})
    RealRun.wait_for_power(fake, "Talk A", every=0)
    check("low battery: waits, says so once, goes on when plugged in",
          len(notes) == 2 and "battery is at 5%" in notes[0] and "power back" in notes[1], notes)
    # the Windows check (factory-windows.ps1), with a stand-in registry
    import datetime
    import types
    reg = {}
    fake = types.SimpleNamespace(HKEY_LOCAL_MACHINE=0)

    class K:
        def __init__(self, path):
            self.path = path

        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False
    fake.OpenKey = lambda root, path: K(path)

    def q(k, name):
        if (k.path, name) not in reg:
            raise OSError
        return (reg[(k.path, name)], 1)
    fake.QueryValueEx = q
    sys.modules["winreg"] = fake
    now = datetime.datetime(2026, 11, 29)
    check("Windows: nothing set is named", "restart while signed in" in machine.windows_factory_mode(now) and
          "updates not paused" in machine.windows_factory_mode(now), machine.windows_factory_mode(now))
    reg.update({(r"SOFTWARE\Policies\Microsoft\Windows\WindowsUpdate\AU", "NoAutoRebootWithLoggedOnUsers"): 1,
                (r"SOFTWARE\Policies\Microsoft\Windows\WindowsUpdate\AU", "AUOptions"): 2,
                (r"SOFTWARE\Microsoft\Windows NT\CurrentVersion\Schedule\Maintenance", "MaintenanceDisabled"): 1,
                (r"SOFTWARE\Policies\Microsoft\Windows\WindowsUpdate", "ExcludeWUDriversInQualityUpdate"): 1,
                (r"SOFTWARE\Microsoft\WindowsUpdate\UX\Settings", "PauseUpdatesExpiryTime"): "2027-01-03T10:00:00Z"})
    w = machine.windows_factory_mode(now)
    check("Windows: all set (powercfg aside on a Mac)", not w or w == "the PC sleeps", w)
    check("Windows: a pause ending in 3 days is named", "pause ends in 3 day" in
          machine.windows_factory_mode(datetime.datetime(2026, 12, 31)), machine.windows_factory_mode(datetime.datetime(2026, 12, 31)))
    del sys.modules["winreg"]
    print("\n" + ("all good" if not FAILS else "%d failed: %s" % (len(FAILS), ", ".join(FAILS))))
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
