import os
import shutil
import subprocess
import sys
import threading
import urllib.request
import webbrowser
import zipfile
from tkinter import filedialog, messagebox

import customtkinter as ctk
import yt_dlp
from yt_dlp.utils import DownloadCancelled

# ── Neon/glass palette ──────────────────────────────────────
BG = "#0a0f1a"
PANEL = "#111827"
PANEL_2 = "#0d1526"
NEON = "#00f5d4"
TEXT = "#e6f1ff"
MUTED = "#8aa0b3"
DANGER = "#ff4d6d"
SUCCESS = "#2ecc71"
WARN = "#f39c12"

FFMPEG_URLS = [
    "https://github.com/yt-dlp/FFmpeg-Builds/releases/download/latest/ffmpeg-master-latest-win64-gpl.zip",
    "https://www.gyan.dev/ffmpeg/builds/ffmpeg-release-essentials.zip",
]
HEIGHTS = {"1080p": 1080, "720p": 720, "480p": 480, "360p": 360}


# ── Helpers ─────────────────────────────────────────────────
def fmt_bytes(n):
    if not n:
        return "0 B"
    units = ["B", "KB", "MB", "GB", "TB"]
    i, x = 0, float(n)
    while x >= 1024 and i < len(units) - 1:
        x /= 1024
        i += 1
    return f"{x:.1f} {units[i]}"


def fmt_speed(n):
    if not n:
        return "0 B/s"
    units = ["B/s", "KB/s", "MB/s", "GB/s"]
    i, x = 0, float(n)
    while x >= 1024 and i < len(units) - 1:
        x /= 1024
        i += 1
    return f"{x:.1f} {units[i]}"


def fmt_eta(eta):
    if eta is None:
        return "--"
    eta = int(eta)
    m, s = divmod(eta, 60)
    h, m = divmod(m, 60)
    if h:
        return f"{h}h {m:02d}m {s:02d}s"
    return f"{m}m {s:02d}s"


def app_dir():
    """Folder of the .exe when frozen, otherwise of this script."""
    if getattr(sys, "frozen", False):
        return os.path.dirname(sys.executable)
    return os.path.dirname(os.path.abspath(__file__))


def data_dir():
    """Per-user writable folder where the app keeps a downloaded FFmpeg."""
    base = os.environ.get("LOCALAPPDATA") or os.path.join(os.path.expanduser("~"), ".local", "share")
    return os.path.join(base, "NeoGrab")


def find_ffmpeg():
    """Order: bundled inside the exe, next to the app, NeoGrab's data folder, then PATH."""
    folders = [getattr(sys, "_MEIPASS", None), app_dir(), data_dir()]
    for folder in filter(None, folders):
        for name in ("ffmpeg.exe", "ffmpeg"):
            p = os.path.join(folder, name)
            if os.path.isfile(p):
                return p
    return shutil.which("ffmpeg")


def download_ffmpeg(progress_cb):
    """Download a Windows FFmpeg zip and extract ffmpeg.exe + ffprobe.exe. Returns path to ffmpeg.exe."""
    os.makedirs(data_dir(), exist_ok=True)
    zip_path = os.path.join(data_dir(), "ffmpeg.zip")
    last_err = None
    for url in FFMPEG_URLS:
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "NeoGrab"})
            with urllib.request.urlopen(req, timeout=30) as r, open(zip_path, "wb") as f:
                total = int(r.headers.get("Content-Length") or 0)
                done = 0
                while True:
                    chunk = r.read(256 * 1024)
                    if not chunk:
                        break
                    f.write(chunk)
                    done += len(chunk)
                    progress_cb(done, total)
            with zipfile.ZipFile(zip_path) as z:
                for member in z.namelist():
                    base = os.path.basename(member)
                    if base in ("ffmpeg.exe", "ffprobe.exe") and "/bin/" in member:
                        with z.open(member) as src, open(os.path.join(data_dir(), base), "wb") as dst:
                            shutil.copyfileobj(src, dst)
            os.remove(zip_path)
            exe = os.path.join(data_dir(), "ffmpeg.exe")
            if os.path.isfile(exe):
                return exe
            last_err = "ffmpeg.exe not found in archive"
        except Exception as e:
            last_err = str(e)
    raise RuntimeError(last_err or "download failed")


def reveal_in_file_manager(path, fallback_dir):
    try:
        if sys.platform.startswith("win"):
            if path and os.path.exists(path):
                subprocess.run(["explorer", "/select,", os.path.normpath(path)])
            else:
                os.startfile(fallback_dir)
        elif sys.platform == "darwin":
            subprocess.run(["open", "-R", path] if path and os.path.exists(path) else ["open", fallback_dir])
        else:
            subprocess.run(["xdg-open", os.path.dirname(path) if path and os.path.exists(path) else fallback_dir])
    except Exception:
        webbrowser.open(fallback_dir)


class QuietLogger:
    """yt-dlp writes to sys.stderr, which is None in a --windowed exe. This avoids crashes."""
    def debug(self, msg): pass
    def info(self, msg): pass
    def warning(self, msg): pass
    def error(self, msg): pass


# ── One download row ────────────────────────────────────────
class TaskItem(ctk.CTkFrame):
    def __init__(self, master, title, url, quality, conns, save_dir, ffmpeg_path, on_change, **kwargs):
        super().__init__(master, fg_color=PANEL_2, corner_radius=12, **kwargs)
        self.grid_columnconfigure(0, weight=1)

        self.url = url
        self.title_text = title
        self.quality = quality
        self.conns = conns
        self.save_dir = save_dir
        self.ffmpeg_path = ffmpeg_path
        self.on_change = on_change

        self.is_paused = False
        self.is_canceled = False
        self.is_finished = False
        self.file_path = None
        self.thread = None

        ctk.CTkLabel(self, text=title, font=ctk.CTkFont(size=13, weight="bold"), text_color=TEXT,
                     anchor="w", wraplength=400, justify="left").grid(row=0, column=0, padx=15, pady=(12, 2), sticky="ew")

        self.info_label = ctk.CTkLabel(self, text="Starting...", font=ctk.CTkFont(size=11),
                                       text_color=MUTED, anchor="w", wraplength=420, justify="left")
        self.info_label.grid(row=1, column=0, padx=15, pady=(0, 5), sticky="ew")

        self.progress_bar = ctk.CTkProgressBar(self, height=8, corner_radius=4, progress_color=NEON, fg_color=PANEL)
        self.progress_bar.grid(row=2, column=0, padx=15, pady=(0, 12), sticky="ew")
        self.progress_bar.set(0)

        self.controls = ctk.CTkFrame(self, fg_color="transparent")
        self.controls.grid(row=0, column=1, rowspan=3, padx=15, pady=10, sticky="e")

        self.pause_btn = ctk.CTkButton(self.controls, text="Pause", width=70, height=26, font=ctk.CTkFont(size=11),
                                       fg_color="#3a4d6b", text_color=TEXT, command=self.toggle_pause)
        self.pause_btn.pack(side="left", padx=5)

        self.cancel_btn = ctk.CTkButton(self.controls, text="Cancel", width=60, height=26, font=ctk.CTkFont(size=11),
                                        fg_color=DANGER, text_color=TEXT, command=self.cancel_task)
        self.cancel_btn.pack(side="left", padx=5)

        self.open_btn = ctk.CTkButton(self.controls, text="📂", width=36, height=26, font=ctk.CTkFont(size=14),
                                      fg_color=NEON, text_color="#041014", command=self.open_folder)

    # ── controls ──
    def start(self):
        if self.is_canceled or self.is_finished:
            return
        self.is_paused = False
        self.pause_btn.configure(text="Pause", fg_color="#3a4d6b", state="normal")
        self.thread = threading.Thread(target=self._run_download, daemon=True)
        self.thread.start()
        self.on_change()

    def toggle_pause(self):
        if self.is_finished or self.is_canceled:
            return
        if not self.is_paused:
            # yt-dlp can't pause, so we stop at the next progress tick; the .part file is kept and resumed later
            self.is_paused = True
            self.pause_btn.configure(text="Pausing...", state="disabled")
            self.on_change()
        # Resume is only enabled once the old thread has exited (see _on_paused_ui)

    def cancel_task(self):
        self.is_canceled = True
        self.info_label.configure(text="Canceled", text_color=DANGER)
        self.progress_bar.configure(progress_color=DANGER)
        self.pause_btn.pack_forget()
        self.cancel_btn.pack_forget()
        self.on_change()

    def open_folder(self):
        reveal_in_file_manager(self.file_path, self.save_dir)

    # ── hooks ──
    def _progress_hook(self, d):
        if self.is_canceled or self.is_paused:
            raise DownloadCancelled()

        if d["status"] == "downloading":
            total = d.get("total_bytes") or d.get("total_bytes_estimate") or 0
            downloaded = d.get("downloaded_bytes") or 0
            speed = d.get("speed")
            eta = d.get("eta")
            if total > 0:
                pct = min(downloaded / total, 1.0)
                info = f"{fmt_bytes(downloaded)} / {fmt_bytes(total)}  |  {fmt_speed(speed)}  |  ETA: {fmt_eta(eta)}"
                self.after(0, lambda p=pct, i=info: (self.progress_bar.set(p),
                                                     self.info_label.configure(text=i, text_color=MUTED)))

    def _run_download(self):
        q = self.quality
        audio = "Audio" in q
        has_ff = bool(self.ffmpeg_path)
        h = HEIGHTS.get(q)

        if audio:
            fmt = "bestaudio/best"
        elif has_ff:
            fmt = f"bestvideo[height<={h}]+bestaudio/best[height<={h}]/best" if h else "bestvideo+bestaudio/best"
        else:  # no ffmpeg → can't merge, so ask for a single pre-merged file
            fmt = f"best[height<={h}]/best" if h else "best"

        opts = {
            "format": fmt,
            "outtmpl": os.path.join(self.save_dir, "%(title)s.%(ext)s"),
            "concurrent_fragment_downloads": self.conns,
            "progress_hooks": [self._progress_hook],
            "noplaylist": True,
            "retries": 10,
            "fragment_retries": 10,
            "continuedl": True,
            "quiet": True,
            "no_warnings": True,
            "logger": QuietLogger(),
        }
        if has_ff:
            opts["ffmpeg_location"] = os.path.dirname(self.ffmpeg_path)
            if audio:
                opts["postprocessors"] = [{"key": "FFmpegExtractAudio", "preferredcodec": "mp3", "preferredquality": "192"}]
            else:
                opts["merge_output_format"] = "mp4"

        try:
            with yt_dlp.YoutubeDL(opts) as ydl:
                info = ydl.extract_info(self.url, download=True)
            rd = (info or {}).get("requested_downloads") or []
            if rd:
                self.file_path = rd[0].get("filepath")
            if not self.is_canceled:
                self.is_finished = True
                self.after(0, self._on_finish_ui)
        except DownloadCancelled:
            if self.is_paused and not self.is_canceled:
                self.after(0, self._on_paused_ui)
        except Exception as e:
            msg = str(e)  # keep a copy: `e` is deleted when the except block ends
            self.after(0, lambda: self._on_error_ui(msg))

    # ── UI updates (main thread) ──
    def _on_paused_ui(self):
        self.info_label.configure(text="Paused", text_color=WARN)
        self.pause_btn.configure(text="Resume", fg_color=SUCCESS, state="normal", command=self._resume)
        self.on_change()

    def _resume(self):
        self.pause_btn.configure(command=self.toggle_pause)
        self.start()

    def _on_error_ui(self, msg):
        self.info_label.configure(text=f"Error: {msg}", text_color=DANGER)
        self.progress_bar.configure(progress_color=DANGER)
        self.pause_btn.configure(text="Retry", fg_color="#3a4d6b", state="normal", command=self._retry)
        self.on_change()

    def _retry(self):
        self.pause_btn.configure(command=self.toggle_pause)
        self.progress_bar.configure(progress_color=NEON)
        self.start()

    def _on_finish_ui(self):
        self.progress_bar.set(1)
        self.info_label.configure(text="Completed", text_color=SUCCESS)
        self.pause_btn.pack_forget()
        self.cancel_btn.pack_forget()
        self.open_btn.pack(side="left", padx=5)
        self.on_change()


# ── Main window ─────────────────────────────────────────────
class DownloaderApp(ctk.CTk):
    def __init__(self):
        super().__init__()
        ctk.set_appearance_mode("dark")
        ctk.set_default_color_theme("blue")

        self.title("NeoGrab - YouTube Fast Downloader")
        self.geometry("1000x800")
        self.minsize(800, 700)
        self.configure(fg_color=BG)

        self.save_dir = os.path.join(os.path.expanduser("~"), "Downloads")
        self.ffmpeg_path = find_ffmpeg()
        self.tasks = []

        self._build_ui()
        self.after(1000, self._check_ffmpeg_prompt)

    def _build_ui(self):
        self.sidebar = ctk.CTkFrame(self, width=200, fg_color=PANEL, corner_radius=0)
        self.sidebar.pack(side="left", fill="y")
        self.sidebar.pack_propagate(False)

        ctk.CTkLabel(self.sidebar, text="NEOGRAB", font=ctk.CTkFont(size=24, weight="bold"), text_color=NEON).pack(pady=(30, 5))
        ctk.CTkLabel(self.sidebar, text="v2.0", font=ctk.CTkFont(size=12), text_color=MUTED).pack(pady=(0, 30))

        ok = bool(self.ffmpeg_path)
        self.ffmpeg_badge = ctk.CTkLabel(self.sidebar, text="FFmpeg: Ready" if ok else "FFmpeg: Missing",
                                         text_color=NEON if ok else DANGER, font=ctk.CTkFont(size=11, weight="bold"))
        self.ffmpeg_badge.pack(pady=10)
        if not ok:
            self.ffmpeg_badge.configure(cursor="hand2")
            self.ffmpeg_badge.bind("<Button-1>", lambda e: None if self.ffmpeg_path else self._install_ffmpeg())

        self.active_label = ctk.CTkLabel(self.sidebar, text="Active Tasks: 0", font=ctk.CTkFont(size=13), text_color=TEXT)
        self.active_label.pack(pady=20)

        self.folder_label = ctk.CTkLabel(self.sidebar, text=f"Save to:\n{self.save_dir}", font=ctk.CTkFont(size=10),
                                         text_color=MUTED, wraplength=170, justify="center")
        self.folder_label.pack(pady=10, padx=10)

        self.main_content = ctk.CTkFrame(self, fg_color="transparent")
        self.main_content.pack(side="right", fill="both", expand=True)

        self.scroll_frame = ctk.CTkScrollableFrame(self.main_content, fg_color=BG, corner_radius=0)
        self.scroll_frame.pack(fill="both", expand=True)
        self.scroll_frame.grid_columnconfigure(0, weight=1)

        input_card = ctk.CTkFrame(self.scroll_frame, fg_color=PANEL, corner_radius=16, border_width=1, border_color="#1f2d45")
        input_card.grid(row=0, column=0, padx=30, pady=(30, 15), sticky="ew")
        input_card.grid_columnconfigure(0, weight=1)

        ctk.CTkLabel(input_card, text="ADD NEW DOWNLOAD", font=ctk.CTkFont(size=11, weight="bold"),
                     text_color=NEON).grid(row=0, column=0, padx=20, pady=(20, 5), sticky="w")

        url_row = ctk.CTkFrame(input_card, fg_color="transparent")
        url_row.grid(row=1, column=0, padx=20, pady=(0, 15), sticky="ew")
        url_row.grid_columnconfigure(0, weight=1)

        self.url_entry = ctk.CTkEntry(url_row, placeholder_text="Paste YouTube link here...", height=42,
                                      fg_color=PANEL_2, border_color="#24324d", text_color=TEXT)
        self.url_entry.grid(row=0, column=0, padx=(0, 10), sticky="ew")
        self.url_entry.bind("<Return>", lambda e: self._handle_add_task())

        self.add_btn = ctk.CTkButton(url_row, text="+ Add Task", width=120, height=42, fg_color=NEON,
                                     text_color="#041014", font=ctk.CTkFont(weight="bold"), command=self._handle_add_task)
        self.add_btn.grid(row=0, column=1)

        opts_row = ctk.CTkFrame(input_card, fg_color="transparent")
        opts_row.grid(row=2, column=0, padx=20, pady=(0, 20), sticky="ew")
        opts_row.grid_columnconfigure((0, 1, 2), weight=1)

        self.quality_menu = ctk.CTkOptionMenu(opts_row, values=["Best", "1080p", "720p", "480p", "360p", "Audio (MP3)"],
                                              fg_color=PANEL_2, button_color="#1a2a44")
        self.quality_menu.grid(row=0, column=0, sticky="ew", padx=(0, 10))

        self.conn_menu = ctk.CTkOptionMenu(opts_row, values=["1", "2", "4", "8", "16"], fg_color=PANEL_2, button_color="#1a2a44")
        self.conn_menu.set("8")
        self.conn_menu.grid(row=0, column=1, sticky="ew", padx=5)

        ctk.CTkButton(opts_row, text="Set Save Folder", fg_color="transparent", border_width=1, border_color="#3a4d6b",
                      command=self._choose_folder).grid(row=0, column=2, sticky="ew", padx=(10, 0))

        ctk.CTkLabel(self.scroll_frame, text="TASK QUEUE", font=ctk.CTkFont(size=11, weight="bold"),
                     text_color=MUTED).grid(row=1, column=0, padx=35, pady=(20, 5), sticky="w")

        self.tasks_list = ctk.CTkFrame(self.scroll_frame, fg_color="transparent")
        self.tasks_list.grid(row=2, column=0, padx=30, pady=(0, 30), sticky="ew")
        self.tasks_list.grid_columnconfigure(0, weight=1)

    def _choose_folder(self):
        p = filedialog.askdirectory(initialdir=self.save_dir)
        if p:
            self.save_dir = p
            self.folder_label.configure(text=f"Save to:\n{p}")

    def _handle_add_task(self):
        url = self.url_entry.get().strip()
        if not url:
            return
        # read widgets here on the main thread, not inside the worker thread
        quality = self.quality_menu.get()
        conns = int(self.conn_menu.get())
        self.add_btn.configure(state="disabled", text="Fetching...")
        threading.Thread(target=self._fetch_and_create_task, args=(url, quality, conns), daemon=True).start()

    def _fetch_and_create_task(self, url, quality, conns):
        try:
            with yt_dlp.YoutubeDL({"quiet": True, "no_warnings": True, "noplaylist": True, "logger": QuietLogger()}) as ydl:
                info = ydl.extract_info(url, download=False)
            title = (info or {}).get("title") or "Unknown Video"
            self.after(0, lambda: self._create_task_item(title, url, quality, conns))
        except Exception as e:
            msg = str(e)  # `e` would be gone by the time the lambda runs
            self.after(0, lambda: messagebox.showerror("Fetch Error", msg))
        finally:
            self.after(0, lambda: self.add_btn.configure(state="normal", text="+ Add Task"))

    def _create_task_item(self, title, url, quality, conns):
        self.url_entry.delete(0, "end")
        task = TaskItem(self.tasks_list, title, url, quality, conns, self.save_dir, self.ffmpeg_path, self._update_task_count)
        task.grid(row=len(self.tasks), column=0, pady=8, sticky="ew")
        self.tasks.append(task)
        task.start()

    def _update_task_count(self):
        active = sum(1 for t in self.tasks if not (t.is_finished or t.is_canceled or t.is_paused))
        self.active_label.configure(text=f"Active Tasks: {active}")

    def _check_ffmpeg_prompt(self):
        if self.ffmpeg_path:
            return
        if not sys.platform.startswith("win"):
            messagebox.showinfo("FFmpeg not found", "Please install FFmpeg (e.g. 'sudo apt install ffmpeg' or 'brew install ffmpeg') and restart.")
            return
        if messagebox.askyesno(
            "FFmpeg needed",
            "FFmpeg is needed for HD video (merging) and MP3.\n\n"
            "Download and set it up automatically now? (~100 MB, one time)\n\n"
            "Choose No to continue with limited quality and no MP3."):
            self._install_ffmpeg()

    def _install_ffmpeg(self):
        self.ffmpeg_badge.configure(text="FFmpeg: Downloading...", text_color=WARN)

        def progress(done, total):
            txt = f"FFmpeg: {done * 100 // total}%" if total else f"FFmpeg: {fmt_bytes(done)}"
            self.after(0, lambda: self.ffmpeg_badge.configure(text=txt, text_color=WARN))

        def work():
            try:
                path = download_ffmpeg(progress)
                self.ffmpeg_path = path
                self.after(0, lambda: self.ffmpeg_badge.configure(text="FFmpeg: Ready", text_color=NEON))
            except Exception as e:
                msg = str(e)
                self.after(0, lambda: (self.ffmpeg_badge.configure(text="FFmpeg: Missing", text_color=DANGER),
                                       messagebox.showerror("FFmpeg download failed", msg)))
        threading.Thread(target=work, daemon=True).start()


if __name__ == "__main__":
    DownloaderApp().mainloop()
