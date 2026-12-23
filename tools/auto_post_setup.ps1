# One-time setup: makes Windows run auto-post.ps1 every morning.
# Usage (PowerShell, in the site folder):  .\tools\auto_post_setup.ps1          (6:30 AM)
#                                         .\tools\auto_post_setup.ps1 -At 05:45
param([string]$At = "06:30")
$site = Split-Path $PSScriptRoot -Parent
$script = Join-Path $site "auto-post.ps1"
$action = New-ScheduledTaskAction -Execute "powershell.exe" `
    -Argument "-NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -File `"$script`"" -WorkingDirectory $site
$trigger = New-ScheduledTaskTrigger -Daily -At $At
# StartWhenAvailable: if the PC was off or asleep at that time, it runs as soon as it is back on.
$settings = New-ScheduledTaskSettingsSet -StartWhenAvailable -WakeToRun -ExecutionTimeLimit (New-TimeSpan -Hours 1) `
    -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries
$principal = New-ScheduledTaskPrincipal -UserId "$env:USERDOMAIN\$env:USERNAME" -LogonType Interactive
Register-ScheduledTask -TaskName "BruziVerse Auto Post" -Action $action -Trigger $trigger -Settings $settings `
    -Principal $principal -Description "Writes and publishes one trending blog post on bruziverse.com" -Force | Out-Null
Write-Host "Done. 'BruziVerse Auto Post' will run every day at $At (or as soon as the PC is on after that)."
Write-Host "Turn it off any time with .\tools\auto_post_off.ps1"
