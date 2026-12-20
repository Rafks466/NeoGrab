# NeoGrab (YouTube Fast Downloader)

A lightweight desktop YouTube downloader built with Python, CustomTkinter and `yt-dlp`.
<img width="1920" height="1080" alt="image" src="https://github.com/user-attachments/assets/8fac63a0-63ad-419e-8012-705f2c1411a6" />

## Features
- **Multi-file queue**: add several links, each downloads in its own row.
- **Multi-connection downloads**: 1/2/4/8/16 concurrent fragments (speeds up segmented/DASH streams).
- **Quality selection**: Best, 1080p, 720p, 480p, 360p, or Audio (MP3).
- **Live progress**: downloaded size, speed and ETA.
- **Pause / Resume / Cancel / Retry** per task (partial `.part` files are resumed).
- **FFmpeg included**: the Windows exe bundles FFmpeg. From source, the app finds FFmpeg next to the app or in `PATH`, or offers to download it.
- **Custom save folder**.

> Single videos only: if you paste a playlist/watch-list link, only the one video is downloaded.
<img width="960" height="540" alt="image" src="https://github.com/user-attachments/assets/ff0b4425-55a6-4d2d-86b6-b92dbb273837" />

## Requirements (running from source)
- Python 3.10+ (python.org installer recommended)
- FFmpeg (strongly recommended: needed for HD merging and MP3)

Install FFmpeg on Windows: `winget install ffmpeg`, or `choco install ffmpeg -y`, or `scoop install ffmpeg`,
or download from <https://www.gyan.dev/ffmpeg/builds/> and put `ffmpeg.exe` next to `app.py`/`NeoGrab.exe`.
Linux/macOS: `sudo apt install ffmpeg` / `brew install ffmpeg`.

If you skip it, you get single-file downloads (often max 720p) and no MP3 conversion.

## Run from source
```powershell
git clone https://github.com/<your-username>/NeoGrab.git
cd NeoGrab
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
python app.py
```

## Build the Windows EXE (FFmpeg bundled inside)
The released exe contains FFmpeg, so users need to install nothing.

**Easiest: GitHub Actions.** Push a tag like `v1.0.2` (or run *Actions → Build Windows EXE*). The workflow downloads FFmpeg, bundles it, and attaches `NeoGrab.exe` to the Release.

**Locally** (use a clean venv):
1. Download `ffmpeg-master-latest-win64-gpl.zip` from <https://github.com/yt-dlp/FFmpeg-Builds/releases> and copy `ffmpeg.exe`, `ffprobe.exe` (from its `bin` folder) and `LICENSE.txt` (renamed `FFMPEG-LICENSE.txt`) into a `bin\` folder next to `app.py`.
2. Run:
```powershell
pip install pyinstaller
pyinstaller --onefile --windowed --noupx --collect-all customtkinter --add-data "bin\ffmpeg.exe;." --add-data "bin\ffprobe.exe;." --add-data "bin\FFMPEG-LICENSE.txt;." --name NeoGrab app.py
```
Output: `dist\NeoGrab.exe` (about 120-150 MB; the first start takes a few seconds while it unpacks).

### Notes
- YouTube changes often. The exe contains a frozen copy of `yt-dlp`; if downloads start failing, rebuild with the latest `yt-dlp`.
- Unsigned exes may trigger Windows SmartScreen: **More info → Run anyway**.

## Disclaimer
Only download content you own or have permission to download. Respect YouTube's Terms of Service and local laws. The author is not responsible for how this tool is used.
