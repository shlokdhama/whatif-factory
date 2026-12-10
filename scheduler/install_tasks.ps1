<#
  Registers the three whatif-factory jobs in Windows Task Scheduler (folder \WhatIf\):
    WhatIf-Analytics  daily 05:30          python -m pipeline.analytics
    WhatIf-Build      daily 06:00          python -m pipeline.run        (research -> Telegram approval)
    WhatIf-Post       every 30 min 06:00-23:30   python -m pipeline.post  (buttons + posting after 19:00)

  All tasks: start ASAP after a missed start, wake the computer, run only while you are logged on
  (the claude CLI login is per-user), use the repo's .venv Python, log to runs\logs\.
  Times are the computer's local time: keep Windows set to India Standard Time.

  Run from the repo root in PowerShell:   powershell -ExecutionPolicy Bypass -File scheduler\install_tasks.ps1
#>
$ErrorActionPreference = "Stop"
$Repo = Split-Path -Parent $PSScriptRoot
$Python = Join-Path $Repo ".venv\Scripts\python.exe"
if (-not (Test-Path $Python)) { throw "venv not found at $Python. Run SETUP.md step 2 first." }
$Logs = Join-Path $Repo "runs\logs"
New-Item -ItemType Directory -Force $Logs | Out-Null

$tz = (Get-TimeZone).Id
if ($tz -ne "India Standard Time") { Write-Warning "Windows time zone is '$tz', not India Standard Time. Task times are local time." }

$claude = (Get-Command claude -ErrorAction SilentlyContinue).Source
if (-not $claude) { Write-Warning "claude CLI not found on PATH for this user. The build task will fall back to the API." }
else { Write-Host "claude CLI: $claude" }

$Principal = New-ScheduledTaskPrincipal -UserId "$env:USERDOMAIN\$env:USERNAME" -LogonType Interactive -RunLevel Limited

function New-WhatIfAction([string]$Module, [string]$LogName) {
    $log = Join-Path $Logs $LogName
    $cmd = "/c `"`"$Python`" -m $Module >> `"$log`" 2>&1`""
    New-ScheduledTaskAction -Execute "cmd.exe" -Argument $cmd -WorkingDirectory $Repo
}

function New-WhatIfSettings([int]$Hours) {
    New-ScheduledTaskSettingsSet -StartWhenAvailable -WakeToRun -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries `
        -ExecutionTimeLimit (New-TimeSpan -Hours $Hours) -MultipleInstances IgnoreNew -RestartCount 0
}

# Analytics 05:30
$t1 = New-ScheduledTaskTrigger -Daily -At "05:30"
Register-ScheduledTask -TaskPath "\WhatIf\" -TaskName "WhatIf-Analytics" -Action (New-WhatIfAction "pipeline.analytics" "task-analytics.log") `
    -Trigger $t1 -Settings (New-WhatIfSettings 1) -Principal $Principal -Description "whatif-factory: measure posts >= 72h old and learn" -Force | Out-Null

# Build 06:00
$t2 = New-ScheduledTaskTrigger -Daily -At "06:00"
Register-ScheduledTask -TaskPath "\WhatIf\" -TaskName "WhatIf-Build" -Action (New-WhatIfAction "pipeline.run" "task-build.log") `
    -Trigger $t2 -Settings (New-WhatIfSettings 4) -Principal $Principal -Description "whatif-factory: research -> script -> render -> Telegram approval" -Force | Out-Null

# Post every 30 min from 06:00 to 23:30
$t3 = New-ScheduledTaskTrigger -Daily -At "06:00"
$rep = New-ScheduledTaskTrigger -Once -At "06:00" -RepetitionInterval (New-TimeSpan -Minutes 30) -RepetitionDuration (New-TimeSpan -Hours 17 -Minutes 31)
$t3.Repetition = $rep.Repetition
Register-ScheduledTask -TaskPath "\WhatIf\" -TaskName "WhatIf-Post" -Action (New-WhatIfAction "pipeline.post" "task-post.log") `
    -Trigger $t3 -Settings (New-WhatIfSettings 1) -Principal $Principal -Description "whatif-factory: Telegram buttons + post approved video after posting time" -Force | Out-Null

Get-ScheduledTask -TaskPath "\WhatIf\" | Select-Object TaskName, State | Format-Table
Write-Host "Installed. Wake timers must be allowed: Control Panel > Power Options > Change plan settings > Advanced > Sleep > Allow wake timers = Enable."
Write-Host "Test now with:  Start-ScheduledTask -TaskPath '\WhatIf\' -TaskName 'WhatIf-Post'"
