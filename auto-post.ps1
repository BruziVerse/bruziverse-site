# Daily trending blog post: pull, write one post with tools\auto_post.py, then publish with publish.ps1.
# Run by the Windows scheduled task "BruziVerse Auto Post" (set up with tools\auto_post_setup.ps1).
# Turn off: "enabled": false in tools\auto_post_config.json, or run tools\auto_post_off.ps1.
$ErrorActionPreference = "Continue"
Set-Location $PSScriptRoot
$env:Path = "C:\Program Files\Git\cmd;C:\Program Files\GitHub CLI;$env:USERPROFILE\.local\bin;$env:APPDATA\npm;" + $env:Path
$env:PYTHONUTF8 = "1"
$log = "tools\auto_post_last_run.txt"
"=== Auto post run $(Get-Date -Format 'yyyy-MM-dd HH:mm')" | Out-File $log -Encoding utf8

git pull --rebase --autostash -q 2>&1 | Out-File $log -Append -Encoding utf8
$out = & ..\AI-Diet-Video\.venv\Scripts\python.exe tools\auto_post.py 2>&1
$code = $LASTEXITCODE
$out | Out-File $log -Append -Encoding utf8
$out | ForEach-Object { Write-Host $_ }

$new = $out | Where-Object { "$_" -like "NEW_POST|*" } | Select-Object -Last 1
if ($code -eq 0 -and $new) {
    $title = ("$new" -split "\|", 3)[2]
    $pub = & .\publish.ps1 "Daily trending post: $title" 2>&1
    $pub | Out-File $log -Append -Encoding utf8
    $pub | ForEach-Object { Write-Host $_ }
} elseif ($code -ne 0) {
    $msg = "No post today. The reason is above and in content\auto_post_log.json."
    $msg | Out-File $log -Append -Encoding utf8
    Write-Host $msg
}
