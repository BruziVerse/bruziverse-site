# Turns the daily auto post back on.
Enable-ScheduledTask -TaskName "BruziVerse Auto Post" | Out-Null
Write-Host "Daily auto post is ON."
