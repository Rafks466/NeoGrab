# NeoGrab (YouTube Fast Downloader)

A lightweight desktop YouTube downloader built with Python, CustomTkinter and `yt-dlp`.

## Features
- **Multi-file queue**: add several links, each downloads in its own row.
- **Multi-connection downloads**: 1/2/4/8/16 concurrent fragments (speeds up segmented/DASH streams).
- **Quality selection**: Best, 1080p, 720p, 480p, 360p, or Audio (MP3).
- **Live progress**: downloaded size, speed and ETA.
- **Pause / Resume / Cancel / Retry** per task (partial `.part` files are resumed).
- **FFmpeg detection**: looks next to the app first, then in `PATH`.
- **Custom save folder**.

> Single videos only: if you paste a playlist/watch-list link, only the one video is downloaded.

## Requirements (running from source)
- Python 3.10+ (python.org installer recommended)
- FFmpeg (strongly recommended: needed for HD merging and MP3)

Install FFmpeg on Windows: `winget install ffmpeg`, or `choco install ffmpeg -y`, or `scoop install ffmpeg`,
or download from <https://www.gyan.dev/ffmpeg/builds/> and put `ffmpeg.exe` next to `app.py`/`NeoGrab.exe`.
Linux/macOS: `sudo apt install ffmpeg` / `brew install ffmpeg`.

Without FFmpeg you get single-file downloads (often max 720p) and no MP3 conversion.

## Run from source
```powershell
git clone https://github.com/<your-username>/NeoGrab.git
cd NeoGrab
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
python app.py
```

## Build the Windows EXE
Use a **clean virtual environment** (otherwise PyInstaller bundles every package you have installed and the exe gets huge):

```powershell
pip install pyinstaller
pyinstaller --onefile --windowed --noupx --collect-all customtkinter --name NeoGrab app.py
```
Output: `dist\NeoGrab.exe`

Or let GitHub build it: **Actions → Build Windows EXE → Run workflow**, or push a tag like `v1.0.0` to also create a Release with the exe attached.

### Notes
- YouTube changes often. The exe contains a frozen copy of `yt-dlp`; if downloads start failing, rebuild with the latest `yt-dlp`.
- Unsigned exes may trigger Windows SmartScreen: **More info → Run anyway**.

## Disclaimer
Only download content you own or have permission to download. Respect YouTube's Terms of Service and local laws. The author is not responsible for how this tool is used.
