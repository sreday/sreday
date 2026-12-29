# Set up the LIVE talk factory on this computer - for Claude

The person said something like *"Set up the LIVE talk factory on this computer: clone https://github.com/sreday/sreday
into Documents/GitHub and follow live-factory/SETUP.md"*. Do all of it yourself, in this order, without asking them
anything except where a step says so. They may not be technical: say in one short line what you are doing at each
step, nothing more. Never ask them for a token, a key or a password - the sign-ins come from their own Drive.

## 1. The tools the computer needs

- **Git:** `git --version`. Missing:
  - Windows: `winget install -e --id Git.Git --accept-source-agreements --accept-package-agreements`;
  - Mac: `xcode-select --install` (a system window asks them to click Install - tell them to).
- **Python 3.9+:** `python3 --version` (Windows: `py -3 --version`). Missing:
  - Windows: `winget install -e --id Python.Python.3.12 --accept-source-agreements --accept-package-agreements`;
  - Mac: the Command Line Tools above bring python3; else `brew install python`.
- On Windows a fresh install may not be on PATH in this shell yet: use the full path
  (`%LOCALAPPDATA%\Programs\Python\Python312\python.exe`, `C:\Program Files\Git\cmd\git.exe`).

## 2. The repos, side by side

In `~/Documents/GitHub` (make it if missing), clone what isn't there yet and `git pull` what is:

```
git clone https://github.com/sreday/sreday.git
git clone https://github.com/sreday/llmday.git
git clone https://github.com/sreday/platformday.git
git clone https://github.com/Prompt-Engineering-Conference/2026.promptengineering.rocks.git
```

All four are public, so no GitHub sign-in is needed to clone them. Not `devopsnotdead`: that brand is dead.

## 3. The factory itself

`python3 sreday/live-factory/bootstrap.py` (Windows: `py -3 sreday\live-factory\bootstrap.py`). It asks nothing.
It sets up:
- the Python environment and its packages;
- the CUDA libraries, on an NVIDIA PC;
- ffmpeg;
- this computer's settings file;
- then it runs the health check.

It takes 5-15 minutes. Run it in the background and wait for it to finish.

## 4. The sign-ins, from their Drive (no keys to type)

- Use the **Google Drive connector**: search `title = 'live-factory vault.json'`. It sits in their owner-only folder
  "Claude (private)".
- **No Drive tools in this session, or the search finds nothing:** this is the one thing to ask them. *"Please turn
  on the Google Drive connector for Claude (claude.ai > Settings > Connectors > Google Drive), signed in as
  mark@sreday.com, then tell me 'done'."* Then search again.
- **Install it:**
  1. `download_file_content` the vault.
  2. Write the base64 it returns, exactly as it is, to `~/.live-factory/vault.b64`.
  3. Run `env/bin/python -m live_factory vault install ~/.live-factory/vault.b64` from `sreday/live-factory`
     (Windows: `env\Scripts\python`). That deletes the file.
- The tokens pass through your context here. Never echo, quote or summarise them, and never write them anywhere
  else.

## 4b. The computer stays up (no sleep, no automatic restarts)

A macOS update restarted the Mac in the middle of an event (LLMday London 2026 Q4), and a laptop at 1% went to sleep
mid-export. Once per factory computer (needs the admin password - the person runs it):

- **Mac:** `sudo ./factory-mac.sh` - no sleep / Power Nap (mains and battery); macOS updates and security responses
  neither downloaded nor installed by themselves, an update already queued to install itself taken off the queue,
  App Store updates off, scheduled restarts/shutdowns cancelled. `doctor`: "No sleep, no auto-updates". Undo:
  `sudo ./factory-mac.sh --undo`; look: `./factory-mac.sh --check`.
- **Windows:** in an admin PowerShell in live-factory: `powershell -ExecutionPolicy Bypass -File .\factory-windows.ps1`
  - no sleep / hibernate; Windows Update never restarts while someone is signed in, downloads only when told, not
  "as soon as available", no driver updates through it (a GPU driver swap resets CUDA), updates paused 35 days (the
  most Windows allows - `doctor` warns a week before the end: run it again); the UpdateOrchestrator reboot tasks
  disabled where Windows allows; Automatic Maintenance (which wakes the PC at night) off; Store auto-updates off. A
  backup goes to `local\windows-settings-backup\`; undo: `-Undo`; look: `-Check`. `doctor`: "No sleep, no
  auto-restarts".

Install the pending updates by hand between events. The factory itself waits on a battery under
10% (`battery_floor` in settings) - a step never starts on a dying battery - and goes on when plugged in.

## 5. The scheduled catch-up (nothing left behind after a restart)

`python -m live_factory catchup` writes one line to `local/catchup.log` every round (so you can see it ran), starts
the workbench app again without opening a browser while any event still has work, and resumes a step-by-step `run`
cut off by a restart (an OS update, a dead battery) - never further than `run` goes. Then it looks at every autopilot
event on the computer:
- a run cut off (a dead battery, a restart, a crash: approved talks left mid-step with no job running, or never
  started) -> `ship <event>` again in the background, the computer kept awake, log `local/<event>-resume.log`. It
  picks up where it stopped; Descript's credit guards reuse a composition already made. A talk stopped on a failed
  step is a judgment call and is not resumed. To stop an event for good: `autopilot <event> off`.
- a checked talk not on YouTube yet, or its thumbnail, captions or playlist still to add (the day's quota) -> its
  upload pass.

It runs by itself at every login and every 3 hours; log `local/catchup.log`. `catchup --dry` says what it would do.

- **Mac:** `./schedule-catchup.sh` (a LaunchAgent, `com.sreday.live-factory.catchup`). Undo: the line at the top of the
  script.
- **Windows:** two scheduled tasks, from `sreday\live-factory` (the path is this computer's):
  `schtasks /Create /TN "live-factory catchup" /SC HOURLY /MO 3 /TR "conhost.exe --headless cmd /c cd /d %CD% && set "PYTHONUTF8=1"&& env\Scripts\python -m live_factory catchup >> local\catchup.log 2>&1"`
  and the same with `/TN "live-factory catchup at logon" /SC ONLOGON`. Keep `set "PYTHONUTF8=1"&&` exactly: written
  `set PYTHONUTF8=1 &&`, cmd keeps the space in the value and Python refuses to start (no log line at all). Undo: `schtasks /Delete /TN "<name>" /F`.

## 6. Check and hand over

- `env/bin/python -m live_factory doctor` (Windows: `env\Scripts\python`). Everything required must say OK:
  - the Descript token "works";
  - "YouTube sign-ins" lists sreday, llmday and platformday;
  - "Claude Code (transcript proofread)" is OK.
- Anything marked FIX: fix it yourself if you can (install it, run bootstrap again). Otherwise tell them in one plain
  sentence what is missing.
- Open the progress page: start `env/bin/python -m live_factory serve` in the background. It opens
  http://localhost:8043 in their browser.
- Tell them: *"Ready. To ship an event, start Claude Code in Documents/GitHub/sreday and say: please ship the talks
  from <event> through the live talk factory - and give me the recordings."*
- From then on, for any factory job, read `sreday/.claude/skills/live-factory/SKILL.md` first (in a new session
  started in the sreday folder it loads by itself).
