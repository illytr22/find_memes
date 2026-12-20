param(
    [string]$Time = "09:00",
    [string]$TaskName = "FindMemesDailyPush"
)

$ErrorActionPreference = "Stop"
$ScriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$PythonExe = (Get-Command python).Source
$ScriptPath = Join-Path $ScriptDir "find_memes.py"

$Action = New-ScheduledTaskAction -Execute $PythonExe -Argument "`"$ScriptPath`"" -WorkingDirectory $ScriptDir
$Trigger = New-ScheduledTaskTrigger -Daily -At $Time
$Settings = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -StartWhenAvailable

Register-ScheduledTask -TaskName $TaskName -Action $Action -Trigger $Trigger -Settings $Settings -Description "Daily meme collector pushing to GitHub Issues" -Force | Out-Null
Write-Host "[OK] 已注册 Windows 定时任务 '$TaskName'，每天 $Time 自动运行。"
Write-Host "如需删除，可运行: Unregister-ScheduledTask -TaskName '$TaskName' -Confirm:`$false"
