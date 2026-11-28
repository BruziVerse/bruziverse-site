# Rebuild the BruziVerse website and publish it to bruziverse.com (GitHub Pages, branch gh-pages = the site/ folder).
# Usage (PowerShell, in this folder):  .\publish.ps1 "what changed"
param([string]$Message = "Update site")
$ErrorActionPreference = "Continue"  # git prints harmless warnings on stderr; PowerShell 5.1 would treat them as fatal
Set-Location $PSScriptRoot
$env:Path = "C:\Program Files\Git\cmd;C:\Program Files\GitHub CLI;" + $env:Path
& ..\AI-Diet-Video\.venv\Scripts\python.exe build.py
git add -A
git diff --cached --quiet
if ($LASTEXITCODE -eq 0) { Write-Host "Nothing changed."; exit 0 }
git commit -q -m $Message
git push -q origin main
git branch -D gh-pages 2>$null | Out-Null
git subtree split --prefix site -b gh-pages | Out-Null
git push -q -f origin gh-pages
Write-Host "Published: https://bruziverse.com (live in about 1 minute)"
