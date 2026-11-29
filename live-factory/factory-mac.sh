#!/bin/bash
# The factory Mac stays up for a night's run (Marek, 2026-11-29: "force no sleeping, no upgrades, all that jazz";
# "prevent the auto restart (or scheduled, hidden, etc.) - this is crucial to have the factory working properly"):
#   - no sleep, no disk sleep, no standby / Power Nap, on mains AND on battery (the screen may still go dark);
#   - macOS updates: not downloaded or installed by themselves, nor the security responses (they restart too), and the
#     update already queued to install by itself is taken off the queue (AutoInstallProductKeys - LLMday London 2026
#     Q4 had one waiting); the Mac still checks and shows what's available - install by hand between events;
#   - App Store app updates not installed by themselves;
#   - scheduled restarts / shutdowns / sleeps (pmset schedule, pmset repeat) cancelled.
# Kept: the security data files (XProtect, ConfigDataInstall - no restart). A dead battery still sleeps (macOS forces
# it at ~1%) - keep the Mac plugged in; the factory waits on a battery under 10%.
#
#   sudo ./factory-mac.sh          factory mode (prints the settings before and after)
#   sudo ./factory-mac.sh --undo   back to the macOS defaults (sleep after 10 min on mains / 1 min on battery,
#                                  automatic updates on) - a queued update or a cancelled schedule is not put back
#   ./factory-mac.sh --check       what is set now (no sudo)
set -e
SU=/Library/Preferences/com.apple.SoftwareUpdate
CO=/Library/Preferences/com.apple.commerce

show() {
  echo "sleep (mains / battery):  $(pmset -g custom | awk '/AC Power/{a=1} /Battery Power/{a=0} $1=="sleep"{print (a?"mains ":"battery ") $2}' | tr '\n' ' ')"
  echo "macOS updates downloaded by themselves: $(defaults read $SU AutomaticDownload 2>/dev/null || echo default-on)"
  echo "macOS updates installed by themselves: $(defaults read $SU AutomaticallyInstallMacOSUpdates 2>/dev/null || echo default-on)"
  echo "security responses installed by themselves: $(defaults read $SU CriticalUpdateInstall 2>/dev/null || echo default-on)"
  echo "queued to install by itself: $(defaults read $SU AutoInstallProductKeys 2>/dev/null | tr -d '\n ' || true)"
  echo "App Store updates by themselves: $(defaults read $CO AutoUpdate 2>/dev/null || echo default-on)"
  echo "scheduled restart/shutdown/sleep: $(pmset -g sched | grep -Ei 'restart|shutdown|sleep' | tr '\n' ' ' || true)"
}

case "$1" in
  --check) show; exit 0 ;;
esac
if [ "$(id -u)" != 0 ]; then
  echo "run it with sudo: sudo $0 $*"; exit 1
fi
echo "before:"; show
if [ "$1" = "--undo" ]; then
  pmset -c sleep 10 disksleep 10 standby 1 powernap 1
  pmset -b sleep 1 disksleep 10 standby 1 powernap 1
  defaults write $SU AutomaticDownload -bool true
  defaults write $SU AutomaticallyInstallMacOSUpdates -bool true
  defaults write $SU CriticalUpdateInstall -bool true
  defaults write $CO AutoUpdate -bool true
  defaults write $CO AutoUpdateRestartRequired -bool true
else
  pmset -a sleep 0 disksleep 0 standby 0 powernap 0
  defaults write $SU AutomaticDownload -bool false
  defaults write $SU AutomaticallyInstallMacOSUpdates -bool false
  defaults write $SU CriticalUpdateInstall -bool false
  defaults delete $SU AutoInstallProductKeys 2>/dev/null || true
  defaults write $CO AutoUpdate -bool false
  defaults write $CO AutoUpdateRestartRequired -bool false
  pmset repeat cancel 2>/dev/null || true
  # one by one, highest index first: restarts, shutdowns and sleeps only (wakes are harmless)
  pmset -g sched | grep -Ei '^\s*\[[0-9]+\].*(restart|shutdown|sleep)' | sed -E 's/^\s*\[([0-9]+)\].*/\1/' | sort -rn |
    while read -r i; do pmset schedule cancel "$i" || true; done
fi
echo "after:"; show
