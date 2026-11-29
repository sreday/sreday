"""Everything that differs between machines (copied from the Conf42 factory, conf42/factory/factory/machine.py, and
trimmed): where the Desktop really is, where ffmpeg lives, the Descript token, what the machine can run Whisper on,
and the health check (`doctor`).

The Descript token is never in the repo: DESCRIPT_API_TOKEN (Windows: the user variable set by setx), else the
private file ~/.live-factory/descript_token, else the Conf42 factory's ~/.conf42-factory/descript_token (same
Descript account, so a machine set up for Conf42 needs nothing more).
"""
import glob
import json
import os
import platform
import re
import shutil
import socket
import subprocess
import sys
import time

HOME_DIR = os.path.join(os.path.expanduser("~"), ".live-factory")
TOKEN_FILE = os.path.join(HOME_DIR, "descript_token")
CONF42_TOKEN_FILE = os.path.join(os.path.expanduser("~"), ".conf42-factory", "descript_token")


# ---- places ------------------------------------------------------------------------------------------------------

def swap_in(tmp, path):
    """os.replace(tmp, path), retried for up to 5 s. On Windows a process reading `path` at that moment blocks the swap
    ("Access is denied") - the workbench reading state.json killed the SREday Dallas run (2026-10-29). Use it for every
    JSON file the workbench and a run both touch."""
    for attempt in range(50):
        try:
            return os.replace(tmp, path)
        except PermissionError:
            if attempt == 49:
                raise
            time.sleep(0.1)

def on_battery():
    """None on mains power (or a desktop with no battery); else {"percent", "minutes" (left, or None)} - the laptop is
    running from its battery (Marek 2026-11-28: "point out that the laptop is running from battery, suggest to keep
    it plugged"). Works on Windows and macOS (psutil)."""
    try:
        import psutil
        b = psutil.sensors_battery()
    except Exception:                                    # noqa: BLE001 - no battery API: say nothing
        return None
    if b is None or b.power_plugged in (True, None):
        return None
    left = b.secsleft if isinstance(b.secsleft, (int, float)) and b.secsleft > 0 else None
    return {"percent": int(round(b.percent)), "minutes": int(left // 60) if left else None}


def mac_factory_mode():
    """"" when the Mac is set to stay up for a night's run (factory-mac.sh: no sleep, no automatic macOS / App Store
    installs - a macOS update restarted the Mac mid-event, LLMday London 2026 Q4), else what is still on."""
    import subprocess
    left = []
    try:
        pm = subprocess.run(["pmset", "-g", "custom"], capture_output=True, text=True, timeout=10).stdout
        if any(ln.split()[1] != "0" for ln in pm.splitlines() if ln.split()[:1] == ["sleep"]):
            left.append("the Mac sleeps")
        rd = lambda dom, k: subprocess.run(["defaults", "read", "/Library/Preferences/" + dom, k], capture_output=True,
                                           text=True, timeout=10).stdout.strip()
        for dom, k, what in (("com.apple.SoftwareUpdate", "AutomaticallyInstallMacOSUpdates", "macOS updates install by themselves"),
                             ("com.apple.SoftwareUpdate", "AutomaticDownload", "macOS updates download by themselves"),
                             ("com.apple.SoftwareUpdate", "CriticalUpdateInstall", "security responses install by themselves"),
                             ("com.apple.commerce", "AutoUpdate", "App Store updates install by themselves")):
            if rd(dom, k) != "0":
                left.append(what)
        if rd("com.apple.SoftwareUpdate", "AutoInstallProductKeys").strip("() \n"):
            left.append("an update is queued to install by itself")
        sched = subprocess.run(["pmset", "-g", "sched"], capture_output=True, text=True, timeout=10).stdout.lower()
        if any(w in sched for w in ("restart", "shutdown", " sleep at")):
            left.append("a restart/shutdown is scheduled")
    except Exception:                                    # noqa: BLE001 - can't tell: say nothing
        return ""
    return "; ".join(left)


def windows_factory_mode(now=None):
    """"" when the PC is set to stay up for a night's run (factory-windows.ps1: no sleep, no restart while signed in,
    updates paused, maintenance off), else what is still on. The pause lasts 35 days: under 7 left counts as not set,
    so the doctor says to run the script again in time."""
    import datetime
    import subprocess
    try:
        import winreg
    except ImportError:
        return ""

    def val(path, name):
        try:
            with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, path) as k:
                return winreg.QueryValueEx(k, name)[0]
        except OSError:
            return None
    left = []
    au = r"SOFTWARE\Policies\Microsoft\Windows\WindowsUpdate\AU"
    ux = r"SOFTWARE\Microsoft\WindowsUpdate\UX\Settings"
    if val(au, "NoAutoRebootWithLoggedOnUsers") != 1:
        left.append("Windows Update may restart while signed in")
    if val(au, "AUOptions") != 2:
        left.append("updates download by themselves")
    if val(r"SOFTWARE\Microsoft\Windows NT\CurrentVersion\Schedule\Maintenance", "MaintenanceDisabled") != 1:
        left.append("automatic maintenance on")
    if val(r"SOFTWARE\Policies\Microsoft\Windows\WindowsUpdate", "ExcludeWUDriversInQualityUpdate") != 1:
        left.append("driver updates via Windows Update")
    until = val(ux, "PauseUpdatesExpiryTime")
    try:
        end = datetime.datetime.strptime(until, "%Y-%m-%dT%H:%M:%SZ")
        days = (end - (now or datetime.datetime.utcnow())).days
        if days < 7:
            left.append("the update pause ends %s" % ("in %d day(s)" % days if days >= 0 else "- it ended"))
    except (TypeError, ValueError):
        left.append("updates not paused")
    try:
        q = subprocess.run(["powercfg", "/q", "SCHEME_CURRENT", "SUB_SLEEP", "STANDBYIDLE"], capture_output=True,
                           text=True, timeout=10).stdout
        idx = [ln.split(":")[-1].strip() for ln in q.splitlines() if "Power Setting Index" in ln]
        if any(int(x, 16) != 0 for x in idx):
            left.append("the PC sleeps")
    except Exception:                                    # noqa: BLE001
        pass
    return "; ".join(left)


def battery_line():
    """The plain sentence for a person, or "" on mains power."""
    b = on_battery()
    if not b:
        return ""
    return ("This laptop is running on its battery (%d%%%s) - plug it in, or the night's work stops when the battery "
            "runs out." % (b["percent"], ", about %d min left" % b["minutes"] if b["minutes"] else ""))


class keep_awake:
    """The computer doesn't fall asleep while a job runs (an autopilot run goes on for hours, unattended; Marek
    2026-11-27: "ship the whole conference A-Z on every machine"). macOS: `caffeinate -i -s` tied to this process;
    Windows: SetThreadExecutionState (system required, away mode). The screen may still go dark. Nothing on other
    systems."""
    def __init__(self):
        self.proc = None

    def __enter__(self):
        try:
            if sys.platform == "darwin" and shutil.which("caffeinate"):
                import subprocess
                self.proc = subprocess.Popen(["caffeinate", "-i", "-s", "-w", str(os.getpid())])
            elif os.name == "nt":
                import ctypes
                ctypes.windll.kernel32.SetThreadExecutionState(0x80000000 | 0x00000001 | 0x00000040)
        except Exception:                                # noqa: BLE001 - never stops a job
            pass
        return self

    def __exit__(self, *a):
        try:
            if self.proc:
                self.proc.terminate()
            elif os.name == "nt":
                import ctypes
                ctypes.windll.kernel32.SetThreadExecutionState(0x80000000)
        except Exception:                                # noqa: BLE001
            pass
        return False


def desktop():
    """The user's real Desktop folder (on Windows it may live in OneDrive)."""
    if os.name == "nt":
        try:
            import winreg
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER,
                                r"Software\Microsoft\Windows\CurrentVersion\Explorer\User Shell Folders") as k:
                path = os.path.expandvars(winreg.QueryValueEx(k, "Desktop")[0])
            if os.path.isdir(path):
                return path
        except OSError:
            pass
    elif sys.platform.startswith("linux") and shutil.which("xdg-user-dir"):
        path = subprocess.run(["xdg-user-dir", "DESKTOP"], capture_output=True, text=True).stdout.strip()
        if path and os.path.isdir(path):
            return path
    return os.path.join(os.path.expanduser("~"), "Desktop")


def work_root(cfg):
    """Where the events' folders go: settings `work_root` (absolute, e.g. a bigger disk) or the Desktop."""
    root = cfg.get("work_root")
    return os.path.expanduser(root) if root else desktop()


def legacy_root(cfg):
    """Before 2026-10-17 every event sat in <work root or Desktop>/live-factory/<event id>."""
    return os.path.join(work_root(cfg), "live-factory") if not cfg.get("work_root") else work_root(cfg)


def event_dir(cfg, event_id, title=None):
    """One folder per event, named after the conference so several can run side by side (Marek 2026-10-17):
    "<work root>/video factory - LLMday Austin 2026 Q4" (settings `event_folder`). A folder from before that
    (<root>/live-factory/<event id>) is used where it still exists."""
    if title is None:
        from . import events
        title = events.event(cfg, event_id)["title"]
    name = (cfg.get("event_folder") or "video factory - {event}").format(event=title, id=event_id)
    new = os.path.join(work_root(cfg), re.sub(r'[<>:"/\\|?*]', "-", name).strip())
    old = os.path.join(legacy_root(cfg), event_id)
    return old if not os.path.exists(new) and os.path.exists(os.path.join(old, "state.json")) else new


def event_dirs(cfg):
    """The event folders on this machine that have been started: {event id: folder}."""
    out = {}
    for root in {work_root(cfg), legacy_root(cfg)}:
        for name in sorted(os.listdir(root)) if os.path.isdir(root) else []:
            st = os.path.join(root, name, "state.json")
            if os.path.exists(st):
                try:
                    with open(st, encoding="utf-8") as f:
                        ev = json.load(f)["event"]
                    if "short_url" not in ev:         # not the Conf42 factory's folder (same "video factory - " names)
                        out.setdefault(ev["id"], os.path.join(root, name))
                except (OSError, ValueError, KeyError, TypeError, AttributeError):
                    pass                                 # not a factory's state.json
    return out


def shared_dir(cfg):
    """Machine-wide files that belong to no single event (the ledger of paid Descript edits, the app's log):
    live-factory/local/ next to the code (git-ignored)."""
    d = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "local")
    os.makedirs(d, exist_ok=True)
    return d


def final_folder(cfg, event_dir_path):
    """The event's finished videos: inside its own folder."""
    return os.path.join(event_dir_path, cfg.get("final_folder") or "final videos for YouTube")


def open_folder(path):
    """Show a folder (or open a file) in Explorer / Finder / the Linux desktop."""
    if not os.path.isfile(path):
        os.makedirs(path, exist_ok=True)
    if os.name == "nt":
        os.startfile(path)
    else:
        subprocess.Popen(["open" if sys.platform == "darwin" else "xdg-open", path])


def find_tool(name):
    """ffmpeg / ffprobe: PATH, then winget's and Homebrew's usual folders."""
    found = shutil.which(name)
    if found:
        return found
    patterns = [os.path.expanduser(r"~\AppData\Local\Microsoft\WinGet\Packages\*FFmpeg*\*\bin\%s.exe" % name),
                "/opt/homebrew/bin/%s" % name, "/usr/local/bin/%s" % name]
    for pat in patterns:
        hits = glob.glob(pat)
        if hits:
            return hits[0]
    return None


def install_hint(what):
    mac, win = sys.platform == "darwin", os.name == "nt"
    return {"ffmpeg": "winget install Gyan.FFmpeg" if win else "brew install ffmpeg" if mac else "sudo apt install ffmpeg",
            "whisper": "pip install -r live-factory/requirements.txt (in the live-factory venv)"}.get(what, "")


def machine_name(cfg):
    return str(cfg.get("machine_name") or socket.gethostname())


# ---- Whisper ------------------------------------------------------------------------------------------------------
def cuda_available():
    """An NVIDIA card CTranslate2 can use (faster-whisper's engine; it has no Apple GPU support, the Mac runs on CPU)."""
    try:
        import ctranslate2
        return ctranslate2.get_cuda_device_count() > 0
    except Exception:
        return False


def whisper_setup(cfg):
    """(model, device, compute_type) for this machine: large-v3 in float16 on an NVIDIA card, `small` in int8 on the
    CPU - the transcript only has to find names, titles and pauses, and small runs ~10x faster than real time on
    an M1 Max (an 8 h day in under an hour)."""
    model = str(cfg.get("whisper_model") or "auto")
    if cuda_available():
        return (model if model != "auto" else "large-v3"), "cuda", "float16"
    return (model if model != "auto" else "small"), "cpu", "int8"


# ---- the Descript token --------------------------------------------------------------------------------------------
def read_token():
    t = os.environ.get("DESCRIPT_API_TOKEN", "").strip()
    if not t and os.name == "nt":      # a fresh `setx` is not visible to already-open shells: ask the registry
        try:
            import winreg
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, "Environment") as k:
                t = str(winreg.QueryValueEx(k, "DESCRIPT_API_TOKEN")[0]).strip()
        except OSError:
            t = ""
    for path in (TOKEN_FILE, CONF42_TOKEN_FILE):
        if not t and os.path.exists(path):
            with open(path, encoding="utf-8") as f:
                t = f.read().strip()
    return t


def store_token(t):
    """Windows: user environment variable (setx). Elsewhere: a private file only this user can read."""
    t = t.strip()
    if os.name == "nt":
        subprocess.run(["setx", "DESCRIPT_API_TOKEN", t], capture_output=True)
        os.environ["DESCRIPT_API_TOKEN"] = t
        return "Windows user environment variable DESCRIPT_API_TOKEN"
    os.makedirs(HOME_DIR, exist_ok=True)
    with open(TOKEN_FILE, "w", encoding="utf-8") as f:
        f.write(t)
    os.chmod(TOKEN_FILE, 0o600)
    return TOKEN_FILE


# ---- health check -------------------------------------------------------------------------------------------------
def doctor(cfg, check_descript=True):
    """Returns [{name, ok, detail, fix, required}] for the dashboard and `python -m live_factory doctor`."""
    from . import events
    out = []
    def add(name, ok, detail="", fix="", required=True):
        out.append({"name": name, "ok": bool(ok), "detail": detail, "fix": fix, "required": required})

    add("Python", sys.version_info >= (3, 9), platform.python_version(), "Python 3.9 or newer")
    missing = []
    for mod in ("requests", "yaml", "numpy", "faster_whisper"):
        try:
            __import__(mod)
        except ImportError:
            missing.append(mod)
    add("Python packages", not missing, "all there" if not missing else "missing: " + ", ".join(missing),
        install_hint("whisper"))
    from . import picture
    why = picture.available()
    add("Picture pass", not why, "deck pages over the slides, night mode: ready" if not why else why,
        "env/bin/python -m pip install opencv-python-headless pypdfium2 (or run setup again)", required=False)
    from . import saturation
    dc = saturation.tools_available(cfg)
    add("Repair tools for clipped sound", dc, "ready: " + ", ".join(dc) if dc else
        "not installed - clipped talks get Studio Sound %s%% only" % cfg.get("saturated_studio_sound_percent", 100),
        "make local/declip-env as requirements-declip.txt says", required=False)
    ff, fp = find_tool("ffmpeg"), find_tool("ffprobe")
    add("ffmpeg / ffprobe", ff and fp, ff or "not found", install_hint("ffmpeg"))
    model, device, compute = whisper_setup(cfg)
    add("Whisper", True, "%s on %s (%s)" % (model, device.upper(), compute), required=False)
    repos = []
    for brand in sorted(events.brands(cfg)):
        repos.append("%s %s" % (brand, "ok" if os.path.isdir(events.brand_repo(cfg, brand)) else "MISSING"))
    add("Brand repos", all(r.endswith("ok") for r in repos), ", ".join(repos),
        "clone the missing repos next to this one, or set github_root in settings.local.yml", required=False)
    root = work_root(cfg)
    try:
        os.makedirs(root, exist_ok=True)
        free = shutil.disk_usage(root).free / 1e9
        add("Work folder", free > 50, "%s (%.0f GB free)" % (root, free),
            "free some space - ask Claude to clean up junk and cache files (a day of recordings needs ~2x its size)")
    except OSError as ex:
        add("Work folder", False, str(ex), "set work_root in live-factory/settings.local.yml")
    tok = read_token()
    if not tok:
        add("Descript token", False, "not set", "python -m live_factory setup")
    elif check_descript:
        try:
            import requests
            r = requests.get("https://descriptapi.com/v1/status", headers={"Authorization": "Bearer " + tok}, timeout=20)
            add("Descript token", r.status_code == 200,
                ("works, drive: %s" % r.json().get("drive_name")) if r.status_code == 200 else "rejected (%s)" % r.status_code,
                "make a new token: Descript > Settings > API tokens, then python -m live_factory setup")
        except Exception as ex:
            add("Descript token", False, "no answer: %s" % ex, "check the internet connection")
    else:
        add("Descript token", True, "set")
    bl = battery_line()
    add("Power", not bl, bl or "on mains power (or no battery)", "plug the laptop in", required=False)
    if sys.platform == "darwin":
        why = mac_factory_mode()
        add("No sleep, no auto-updates", not why, why or "set (factory-mac.sh)",
            "sudo live-factory/factory-mac.sh  (undo: --undo)", required=False)
    elif os.name == "nt":
        why = windows_factory_mode()
        add("No sleep, no auto-restarts", not why, why or "set (factory-windows.ps1)",
            "admin PowerShell in live-factory: powershell -ExecutionPolicy Bypass -File .\\factory-windows.ps1",
            required=False)
    from . import cloud
    ok, text = cloud.doctor_line(cfg)
    add("Cloud upload (off the laptop)", ok, text, "the gh secret set line above, once per brand", required=False)
    from . import proofread
    cl = proofread.claude_cli()
    add("Claude Code (transcript proofread)", bool(cl), cl or "not found - the captions get the glossary fixes only",
        "install Claude Code and sign in (claude.com/claude-code)", required=False)
    from . import ytupload
    signed = [b for b in sorted(cfg.get("brands") or {}) if ytupload.has_token(b)]
    missing = [b for b in sorted((cfg.get("youtube") or {}).get("channels") or {}) if b not in signed and
               b not in ((cfg.get("youtube") or {}).get("no_upload") or {})]
    add("YouTube sign-ins", bool(signed), (", ".join(signed) or "none") + (" (missing: %s)" % ", ".join(missing) if missing else ""),
        "python -m live_factory youtube-login <brand> <client_secret.json> - once per channel, for the autopilot's upload",
        required=False)
    return out
