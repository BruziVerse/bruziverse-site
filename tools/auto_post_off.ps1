# Stops the daily auto post (the scheduled task stays, just disabled). Turn back on with auto_post_on.ps1.
Disable-ScheduledTask -TaskName "BruziVerse Auto Post" | Out-Null
Write-Host "Daily auto post is OFF."
