# Daily trending blog post: pull, write one post with tools\auto_post.py, then publish with publish.ps1.
# Run by the Windows scheduled task "BruziVerse Auto Post" (set up with tools\auto_post_setup.ps1).
#   .\auto-post.ps1 -Publish tools\drafts\<file>.md   puts a draft on the website (the Blog Maker app does this)
#   .\auto-post.ps1 -Send                             sends what is on this PC but not on the website yet
# Turn off: "enabled": false in tools\auto_post_config.json, or run tools\auto_post_off.ps1.
param([string]$Publish = "", [switch]$Send)
$ErrorActionPreference = "Continue"
Set-Location $PSScriptRoot
$env:Path = "C:\Program Files\Git\cmd;C:\Program Files\GitHub CLI;$env:USERPROFILE\.local\bin;$env:APPDATA\npm;" + $env:Path
$env:PYTHONUTF8 = "1"
# The Blog Maker app brings its own Python with everything the scripts need; the venv is the way without the app.
$engine = $env:BBM_ENGINE
if (-not $engine) { $engine = Get-Content "..\apps\BruziVerse-Blog-Maker\data\engine.txt" -Encoding UTF8 -ErrorAction SilentlyContinue }
$venv = "..\AI-Diet-Video\.venv\Scripts\python.exe"
$py = $venv; if ($engine -and (Test-Path $engine)) { $py = $engine }
$log = "tools\auto_post_last_run.txt"
"=== Auto post run $(Get-Date -Format 'yyyy-MM-dd HH:mm')" | Out-File $log -Encoding utf8

git pull --no-rebase --no-edit --autostash -q 2>&1 | Out-File $log -Append -Encoding utf8  # merge: a rebase conflicts in docs/ when local commits are unpushed
if (Test-Path .git\MERGE_HEAD) {
    git merge --abort
    $msg = "No post today: the new changes on GitHub conflict with the ones on this PC. Nothing was changed."
    $msg | Out-File $log -Append -Encoding utf8
    Write-Host $msg
    exit 1
}
if ($Send) {
    .\publish.ps1 "Update site"
    git push -q origin main     # also sends commits whose push failed on another day
    if ($LASTEXITCODE -ne 0) { Write-Host "Push FAILED - the site was not updated."; exit 1 }
    Write-Host "Published: everything on this PC is on the website"
    exit 0
}
$more = @(); if ($Publish) { $more = @("--publish", $Publish) }
$out = & $py tools\auto_post.py $more 2>&1
$code = $LASTEXITCODE
$out | Out-File $log -Append -Encoding utf8
$out | ForEach-Object { Write-Host $_ }

$new = $out | Where-Object { "$_" -like "NEW_POST|*" } | Select-Object -Last 1
if ($code -eq 0 -and $new) {
    $title = ("$new" -split "\|", 3)[2]
    $kind = "Daily trending post"; if ($Publish) { $kind = "New post" }
    $pub = & .\publish.ps1 "${kind}: $title" 2>&1
    $pub | Out-File $log -Append -Encoding utf8
    $pub | ForEach-Object { Write-Host $_ }
    if ($Publish) {     # the site could not be built: the post goes back to the drafts
        $end = @("--settle", $Publish); if (-not ("$pub" -like "*BUILD FAILED*")) { $end += "--worked" }
        & $py tools\auto_post.py $end
    }
} elseif ($code -ne 0) {
    $msg = "No post today. The reason is above and in content\auto_post_log.json."
    $msg | Out-File $log -Append -Encoding utf8
    Write-Host $msg
}
