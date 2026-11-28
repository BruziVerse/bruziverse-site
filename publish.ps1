# Rebuild the BruziVerse website and publish it to bruziverse.com (GitHub Pages serves the docs/ folder of main).
# Usage (PowerShell, in this folder):  .\publish.ps1 "what changed"
param([string]$Message = "Update site")
$ErrorActionPreference = "Continue"  # git prints harmless warnings on stderr; PowerShell 5.1 would treat them as fatal
Set-Location $PSScriptRoot
$env:Path = "C:\Program Files\Git\cmd;C:\Program Files\GitHub CLI;" + $env:Path
& ..\AI-Diet-Video\.venv\Scripts\python.exe build.py
if ($LASTEXITCODE -ne 0 -or -not (Test-Path docs\index.html)) { Write-Host "BUILD FAILED - nothing published."; exit 1 }
git add -A
git diff --cached --quiet
if ($LASTEXITCODE -eq 0) { Write-Host "Nothing changed."; exit 0 }
git commit -q -m $Message
git push -q origin main
if ($LASTEXITCODE -ne 0) { Write-Host "Push FAILED - the site was not updated."; exit 1 }
Write-Host "Published: https://bruziverse.com (live in about 1 minute)"
