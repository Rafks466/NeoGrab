# Builds dist\NeoGrab.exe with FFmpeg bundled inside. Run from the project folder:
#   powershell -ExecutionPolicy Bypass -File .\build_local.ps1
$ErrorActionPreference = "Stop"
$ProgressPreference = "SilentlyContinue"   # makes Invoke-WebRequest much faster
Set-Location $PSScriptRoot

Write-Host "== 1/4 Clean virtual environment ==" -ForegroundColor Cyan
if (-not (Test-Path ".venv")) { python -m venv .venv }
$py = ".\.venv\Scripts\python.exe"
& $py -m pip install --upgrade pip
& $py -m pip install -r requirements.txt pyinstaller

Write-Host "== 2/4 FFmpeg ==" -ForegroundColor Cyan
if (-not (Test-Path "bin\ffmpeg.exe") -or -not (Test-Path "bin\ffprobe.exe")) {
    New-Item -ItemType Directory -Force -Path "bin" | Out-Null
    $url = "https://github.com/yt-dlp/FFmpeg-Builds/releases/download/latest/ffmpeg-master-latest-win64-gpl.zip"
    Write-Host "Downloading FFmpeg (about 150 MB)..."
    Invoke-WebRequest -Uri $url -OutFile "ffmpeg.zip"
    Expand-Archive -Path "ffmpeg.zip" -DestinationPath "ffmpeg_tmp" -Force
    $d = Get-ChildItem "ffmpeg_tmp" -Directory | Select-Object -First 1
    Copy-Item "$($d.FullName)\bin\ffmpeg.exe"  "bin\"
    Copy-Item "$($d.FullName)\bin\ffprobe.exe" "bin\"
    Copy-Item "$($d.FullName)\LICENSE.txt"     "bin\FFMPEG-LICENSE.txt"
    Remove-Item "ffmpeg.zip" -Force
    Remove-Item "ffmpeg_tmp" -Recurse -Force
} else {
    Write-Host "FFmpeg already in bin\, skipping download."
}

Write-Host "== 3/4 Building exe ==" -ForegroundColor Cyan
& $py -m PyInstaller --onefile --windowed --noupx --clean `
    --collect-all customtkinter `
    --add-data "bin\ffmpeg.exe;." `
    --add-data "bin\ffprobe.exe;." `
    --add-data "bin\FFMPEG-LICENSE.txt;." `
    --name NeoGrab app.py

Write-Host "== 4/4 Done ==" -ForegroundColor Green
$f = Get-Item "dist\NeoGrab.exe"
"{0}  ({1:N1} MB)" -f $f.FullName, ($f.Length / 1MB)
Write-Host "If the size is about 120-150 MB, FFmpeg is bundled."
