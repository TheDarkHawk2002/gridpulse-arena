# Richtet eine Windows-Aufgabe ein, die GridPulse 1x taeglich um 08:00 Uhr kurz ausfuehrt und sofort wieder beendet.
$TaskName = "GridPulseDailyEval"
$ScriptPath = Join-Path $PSScriptRoot "run_daily_job.ps1"

$Action = New-ScheduledTaskAction -Execute "powershell.exe" -Argument "-NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -File `"$ScriptPath`""
$Trigger = New-ScheduledTaskTrigger -Daily -At 08:00AM
$Settings = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -StartWhenAvailable

Register-ScheduledTask -TaskName $TaskName -Action $Action -Trigger $Trigger -Settings $Settings -Force
Write-Output "Windows-Aufgabe '$TaskName' eingerichtet (taeglich 08:00 Uhr, danach 0% Hintergrundlast)."
