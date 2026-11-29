#!/bin/bash
# The factory Mac stays up for a night's run (Marek, 2026-11-29: "force no sleeping, no upgrades, all that jazz"):
#   - no sleep, no disk sleep, no standby / Power Nap, on mains AND on battery (the screen may still go dark);
#   - macOS updates are not installed by themselves (they restart the Mac mid-run: LLMday London 2026 Q4, 10:22),
#     nor App Store app updates; downloading them and the security data files (XProtect) stay on.
# A dead battery still sleeps (macOS forces it at ~1%) - keep the Mac plugged in; the factory waits on a low battery.
#
#   sudo ./factory-mac.sh          factory mode (prints the settings before, so you can see what changed)
#   sudo ./factory-mac.sh --undo   back to the macOS defaults (sleep after 10 min on mains / 1 min on battery,
#                                  automatic updates on)
#   ./factory-mac.sh --check       what is set now (no sudo)
# Install the pending macOS updates by hand between events: System Settings > General > Software Update.
set -e
SU=/Library/Preferences/com.apple.SoftwareUpdate
CO=/Library/Preferences/com.apple.commerce

show() {
  echo "sleep (mains / battery):  $(pmset -g custom | awk '/AC Power/{a=1} /Battery Power/{a=0} $1=="sleep"{print (a?"mains ":"battery ") $2}' | tr '\n' ' ')"
  echo "macOS updates installed by themselves: $(defaults read $SU AutomaticallyInstallMacOSUpdates 2>/dev/null || echo default-on)"
  echo "security responses installed by themselves: $(defaults read $SU CriticalUpdateInstall 2>/dev/null || echo default-on)"
  echo "App Store updates by themselves: $(defaults read $CO AutoUpdate 2>/dev/null || echo default-on)"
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
  defaults write $SU AutomaticallyInstallMacOSUpdates -bool true
  defaults write $SU CriticalUpdateInstall -bool true
  defaults write $CO AutoUpdate -bool true
else
  pmset -a sleep 0 disksleep 0 standby 0 powernap 0
  defaults write $SU AutomaticallyInstallMacOSUpdates -bool false
  defaults write $SU CriticalUpdateInstall -bool false
  defaults write $CO AutoUpdate -bool false
fi
echo "after:"; show
