<#
The factory PC stays up for a night's run (Marek, 2026-11-29: "prevent the auto restart (or scheduled, hidden, etc.)
- this is crucial to have the factory working properly"). The Windows twin of factory-mac.sh.

  Run in an ADMIN PowerShell, from live-factory\:
    powershell -ExecutionPolicy Bypass -File .\factory-windows.ps1           factory mode
    powershell -ExecutionPolicy Bypass -File .\factory-windows.ps1 -Undo     back (registry + power plan restored)
    powershell -ExecutionPolicy Bypass -File .\factory-windows.ps1 -Check    what is set now (no admin needed)

What it does:
  - power: no sleep, no hibernate, no disk sleep, on mains and on battery (the screen may still go dark);
  - Windows Update: no restart while someone is signed in (NoAutoRebootWithLoggedOnUsers), updates downloaded only
    when you say so (AUOptions 2 = notify), not "as soon as available" (IsExpedited 0), no driver updates through
    Windows Update (a GPU driver swap resets CUDA mid-Whisper), and updates paused for the 35 days Windows allows
    (renew by running this again; install by hand between events: Settings > Windows Update);
  - the hidden reboot tasks (Task Scheduler \Microsoft\Windows\UpdateOrchestrator\Reboot*) disabled where Windows
    lets an admin do it - the ones it protects are named in the output;
  - Automatic Maintenance off (it wakes the PC at night and can finish an update with a restart);
  - Microsoft Store apps not updated by themselves.
Before any change the registry keys are exported and the power plan saved to local\windows-settings-backup\
(-Undo puts them back).
#>
param([switch]$Undo, [switch]$Check)
$ErrorActionPreference = "Continue"
$here = Split-Path -Parent $MyInvocation.MyCommand.Path
$bak = Join-Path $here "local\windows-settings-backup"
$WU = "HKLM:\SOFTWARE\Policies\Microsoft\Windows\WindowsUpdate"
$AU = "$WU\AU"
$UX = "HKLM:\SOFTWARE\Microsoft\WindowsUpdate\UX\Settings"
$MT = "HKLM:\SOFTWARE\Microsoft\Windows NT\CurrentVersion\Schedule\Maintenance"
$ST = "HKLM:\SOFTWARE\Policies\Microsoft\WindowsStore"
$keys = @{ "wu-policy" = "HKLM\SOFTWARE\Policies\Microsoft\Windows\WindowsUpdate";
           "wu-ux" = "HKLM\SOFTWARE\Microsoft\WindowsUpdate\UX\Settings";
           "maintenance" = "HKLM\SOFTWARE\Microsoft\Windows NT\CurrentVersion\Schedule\Maintenance";
           "store" = "HKLM\SOFTWARE\Policies\Microsoft\WindowsStore" }
$rebootTasks = @("Reboot", "Reboot_AC", "Reboot_Battery", "Schedule Wake To Work", "Schedule Maintenance Work")

function Get-Val($path, $name) {
  try { (Get-ItemProperty -Path $path -Name $name -ErrorAction Stop).$name } catch { "(not set)" }
}
function Show {
  $sb = (powercfg /q SCHEME_CURRENT SUB_SLEEP STANDBYIDLE) -match "Current (AC|DC) Power Setting Index"
  Write-Output ("sleep after (AC / battery, seconds): " + (($sb | ForEach-Object { [Convert]::ToInt32(($_ -split ": ")[1], 16) }) -join " / "))
  Write-Output ("no restart while signed in:  " + (Get-Val $AU "NoAutoRebootWithLoggedOnUsers") + "  (1 = on)")
  Write-Output ("update downloads:            " + (Get-Val $AU "AUOptions") + "  (2 = only when you say)")
  Write-Output ("as soon as available:        " + (Get-Val $UX "IsExpedited") + "  (0 = off)")
  Write-Output ("driver updates via WU:       " + (Get-Val $WU "ExcludeWUDriversInQualityUpdate") + "  (1 = excluded)")
  Write-Output ("updates paused until:        " + (Get-Val $UX "PauseUpdatesExpiryTime"))
  Write-Output ("automatic maintenance off:   " + (Get-Val $MT "MaintenanceDisabled") + "  (1 = off)")
  Write-Output ("Store auto-updates:          " + (Get-Val $ST "AutoDownload") + "  (2 = off)")
  foreach ($t in $rebootTasks) {
    $task = Get-ScheduledTask -TaskPath "\Microsoft\Windows\UpdateOrchestrator\" -TaskName $t -ErrorAction SilentlyContinue
    if ($task) { Write-Output ("task UpdateOrchestrator\" + $t + ": " + $task.State) }
  }
}

if ($Check) { Show; exit 0 }
$admin = ([Security.Principal.WindowsPrincipal][Security.Principal.WindowsIdentity]::GetCurrent()).IsInRole(
  [Security.Principal.WindowsBuiltInRole]::Administrator)
if (-not $admin) { Write-Output "run it in an admin PowerShell (right-click PowerShell > Run as administrator)"; exit 1 }

Write-Output "before:"; Show

if ($Undo) {
  foreach ($k in $keys.Keys) {
    $f = Join-Path $bak "$k.reg"
    $live = $keys[$k]
    reg delete $live /f 2>$null | Out-Null
    if ((Test-Path $f) -and ((Get-Item $f).Length -gt 0)) { reg import $f 2>$null | Out-Null }
  }
  $plan = Join-Path $bak "power-plan.pow"
  if (Test-Path $plan) {
    $out = powercfg /import $plan
    $guid = ([regex]::Match(($out -join " "), "[0-9a-fA-F-]{36}")).Value
    if ($guid) { powercfg /setactive $guid }
  }
  foreach ($t in $rebootTasks) {
    Enable-ScheduledTask -TaskPath "\Microsoft\Windows\UpdateOrchestrator\" -TaskName $t -ErrorAction SilentlyContinue | Out-Null
  }
  Write-Output "after:"; Show
  exit 0
}

# back up first (once: a second run keeps the first, true "before" state)
if (-not (Test-Path $bak)) {
  New-Item -ItemType Directory -Force -Path $bak | Out-Null
  foreach ($k in $keys.Keys) {
    $f = Join-Path $bak "$k.reg"
    reg export $keys[$k] $f /y 2>$null | Out-Null
    if (-not (Test-Path $f)) { New-Item -ItemType File -Path $f | Out-Null }   # the key didn't exist: undo deletes it
  }
  $active = ([regex]::Match((powercfg /getactivescheme), "[0-9a-fA-F-]{36}")).Value
  powercfg /export (Join-Path $bak "power-plan.pow") $active | Out-Null
  Write-Output "backup: $bak"
}

# power
foreach ($s in @("standby-timeout-ac", "standby-timeout-dc", "hibernate-timeout-ac", "hibernate-timeout-dc",
                 "disk-timeout-ac", "disk-timeout-dc")) { powercfg /change $s 0 }

# Windows Update
foreach ($p in @($WU, $AU, $UX, $MT, $ST)) { if (-not (Test-Path $p)) { New-Item -Path $p -Force | Out-Null } }
Set-ItemProperty -Path $AU -Name NoAutoRebootWithLoggedOnUsers -Type DWord -Value 1
Set-ItemProperty -Path $AU -Name AUOptions -Type DWord -Value 2
Set-ItemProperty -Path $AU -Name NoAutoUpdate -Type DWord -Value 0
Set-ItemProperty -Path $AU -Name AlwaysAutoRebootAtScheduledTime -Type DWord -Value 0
Set-ItemProperty -Path $WU -Name ExcludeWUDriversInQualityUpdate -Type DWord -Value 1
Set-ItemProperty -Path $WU -Name SetAutoRestartNotificationDisable -Type DWord -Value 0
Set-ItemProperty -Path $UX -Name IsExpedited -Type DWord -Value 0
Set-ItemProperty -Path $UX -Name RestartNotificationsAllowed2 -Type DWord -Value 1
$start = (Get-Date).ToUniversalTime().ToString("yyyy-MM-ddTHH:mm:ssZ")
$end = (Get-Date).AddDays(35).ToUniversalTime().ToString("yyyy-MM-ddTHH:mm:ssZ")
foreach ($n in @("PauseFeatureUpdatesStartTime", "PauseQualityUpdatesStartTime", "PauseUpdatesStartTime")) {
  Set-ItemProperty -Path $UX -Name $n -Type String -Value $start }
foreach ($n in @("PauseFeatureUpdatesEndTime", "PauseQualityUpdatesEndTime", "PauseUpdatesExpiryTime")) {
  Set-ItemProperty -Path $UX -Name $n -Type String -Value $end }

# the hidden reboot tasks
foreach ($t in $rebootTasks) {
  $task = Get-ScheduledTask -TaskPath "\Microsoft\Windows\UpdateOrchestrator\" -TaskName $t -ErrorAction SilentlyContinue
  if (-not $task) { continue }
  try { Disable-ScheduledTask -InputObject $task -ErrorAction Stop | Out-Null }
  catch { Write-Output ("task UpdateOrchestrator\" + $t + ": Windows protects it (left on) - the no-restart and pause settings cover it") }
}

# automatic maintenance, Store
Set-ItemProperty -Path $MT -Name MaintenanceDisabled -Type DWord -Value 1
Set-ItemProperty -Path $MT -Name WakeUp -Type DWord -Value 0
Set-ItemProperty -Path $ST -Name AutoDownload -Type DWord -Value 2

Write-Output "after:"; Show
Write-Output "updates are paused until $end - run this again before then (the factory's doctor says when)."
