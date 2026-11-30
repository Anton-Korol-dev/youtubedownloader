import datetime
import json
import os
import re
import shutil
import sys
import threading
import tkinter as tk
from tkinter import filedialog, messagebox, ttk
from urllib.error import HTTPError, URLError

from updater import (
    UpdateInfo,
    check_for_update,
    download_installer,
    launch_silent_installer,
)
from version import APP_VERSION

try:
    from ensure_dependencies import ensure_dependencies, prepare_runtime_paths
except Exception as e:
    ensure_dependencies = None
    prepare_runtime_paths = None
    print(f"[DEPENDENCIES] Could not import ensure_dependencies helper: {e}")

ANSI_ESCAPE_RE = re.compile(r"\x1B(?:[@-Z\\-_]|\[[0-?]*[ -/]*[@-~])")

yt_dlp = None
AI_SUMMARY_AVAILABLE = False
AI_WHISPER_AVAILABLE = False

YouTubeTranscriptApi = None
NlpBase = None
SimpleTokenizer = None
TopNRankAbstractor = None
whisper = None

QUALITY_OPTIONS = [
    "Best (Video+Audio)",
    "Best (MP4 + MP3)",
    "1080p",
    "720p",
    "480p",
    "Audio Only (MP3)",
]

DUPLICATE_OPTIONS = [
    "Skip (Пропустити)",
    "Overwrite (Замінити)",
    "Rename (Перейменувати)",
]


class _DownloadCancelled(Exception):
    """Internal signal to abort an in-progress yt-dlp download."""


def resource_path(relative_path: str) -> str:
    base_path = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
    return os.path.join(base_path, relative_path)


def get_settings_path() -> str:
    """Use a writable settings path (AppData when frozen or when app dir is read-only)."""
    if getattr(sys, "frozen", False):
        appdata = os.getenv("APPDATA") or os.path.expanduser("~")
        cfg_dir = os.path.join(appdata, "YouTubeLoaderPro")
        os.makedirs(cfg_dir, exist_ok=True)
        return os.path.join(cfg_dir, "settings.json")
    return os.path.join(os.path.dirname(os.path.abspath(__file__)), "settings.json")


def _load_optional_modules() -> None:
    global yt_dlp, AI_SUMMARY_AVAILABLE, AI_WHISPER_AVAILABLE
    global YouTubeTranscriptApi, NlpBase, SimpleTokenizer, TopNRankAbstractor, whisper

    if prepare_runtime_paths is not None:
        prepare_runtime_paths()

    if yt_dlp is None:
        try:
            import yt_dlp as _yt_dlp

            yt_dlp = _yt_dlp
        except ImportError:
            yt_dlp = None

    if not AI_SUMMARY_AVAILABLE:
        try:
            from youtube_transcript_api import YouTubeTranscriptApi as _YTA
            from pysummarization.nlp_base import NlpBase as _NlpBase
            from pysummarization.tokenizabledoc.simple_tokenizer import (
                SimpleTokenizer as _SimpleTokenizer,
            )
            from pysummarization.abstractabledoc.top_n_rank_abstractor import (
                TopNRankAbstractor as _TopNRankAbstractor,
            )

            YouTubeTranscriptApi = _YTA
            NlpBase = _NlpBase
            SimpleTokenizer = _SimpleTokenizer
            TopNRankAbstractor = _TopNRankAbstractor
            AI_SUMMARY_AVAILABLE = True
        except Exception:
            AI_SUMMARY_AVAILABLE = False

    if not AI_WHISPER_AVAILABLE:
        try:
            import whisper as _whisper

            whisper = _whisper
            AI_WHISPER_AVAILABLE = True
        except Exception:
            AI_WHISPER_AVAILABLE = False


def ensure_runtime_dependencies() -> bool:
    if prepare_runtime_paths is not None:
        prepare_runtime_paths()

    _load_optional_modules()
    if yt_dlp is not None:
        return True

    if ensure_dependencies is None:
        print("[DEPENDENCIES] yt_dlp is missing and installer helper is unavailable.")
        return False

    print("[DEPENDENCIES] yt_dlp is missing. Installing requirements...")
    try:
        if not ensure_dependencies(force_install=False):
            return False
        _load_optional_modules()
        return yt_dlp is not None
    except Exception as e:
        print(f"[DEPENDENCIES] Auto-install failed: {e}")
        return False


def detect_js_runtimes() -> dict[str, dict[str, str]]:
    """Locate bundled or system JS runtimes required by yt-dlp for YouTube EJS."""
    runtimes: dict[str, dict[str, str]] = {}

    bundled_deno = resource_path("deno.exe")
    if os.path.isfile(bundled_deno):
        runtimes["deno"] = {"path": bundled_deno}
    else:
        sys_deno = shutil.which("deno")
        if sys_deno:
            runtimes["deno"] = {"path": sys_deno}

    sys_node = shutil.which("node")
    if sys_node:
        runtimes["node"] = {"path": sys_node}

    return runtimes


def build_format_selector(quality: str) -> str:
    """Map UI quality label to a yt-dlp format string."""
    if "Audio Only" in quality:
        return "bestaudio/best"
    if "1080p" in quality:
        return "bestvideo[height<=1080]+bestaudio/best[height<=1080]"
    if "720p" in quality:
        return "bestvideo[height<=720]+bestaudio/best[height<=720]"
    if "480p" in quality:
        return "bestvideo[height<=480]+bestaudio/best[height<=480]"
    return "bestvideo+bestaudio/best"


def sanitize_filename(name: str) -> str:
    cleaned = "".join(c for c in name if c.isalnum() or c in (" ", "-", "_", ".")).strip(" .")
    return cleaned or "video"


def resolve_unique_base_path(directory: str, base_name: str, expected_ext: str) -> str:
    """Return a unique base path (without extension) if base_name.expected_ext already exists."""
    ext = expected_ext.lstrip(".")
    candidate = os.path.join(directory, base_name)
    if not os.path.exists(f"{candidate}.{ext}"):
        return candidate
    counter = 1
    while os.path.exists(f"{candidate} ({counter}).{ext}"):
        counter += 1
    return f"{candidate} ({counter})"


def format_timestamp(seconds: float) -> str:
    """Convert seconds to valid SRT timestamp HH:MM:SS,mmm without ,1000 overflow."""
    total_ms = max(0, int(round(seconds * 1000)))
    total_seconds, milliseconds = divmod(total_ms, 1000)
    hours, rem = divmod(total_seconds, 3600)
    minutes, secs = divmod(rem, 60)
    return f"{hours:02d}:{minutes:02d}:{secs:02d},{milliseconds:03d}"


def extract_transcript_text(api_cls, video_id: str, languages=("uk", "en")) -> tuple[str, str]:
    """Fetch transcript text supporting both youtube-transcript-api v1.x and v0.x."""
    if hasattr(api_cls, "list_transcripts"):
        transcript_list = api_cls.list_transcripts(video_id)
    else:
        transcript_list = api_cls().list(video_id)

    transcript = None
    try:
        transcript = transcript_list.find_transcript(list(languages))
    except Exception:
        try:
            transcript = transcript_list.find_generated_transcript(list(languages))
        except Exception:
            for item in transcript_list:
                transcript = item
                break

    if transcript is None:
        raise RuntimeError("No transcripts available for this video.")

    fetched = transcript.fetch()
    parts = []
    for entry in fetched:
        if isinstance(entry, dict):
            text = entry.get("text", "")
        else:
            text = getattr(entry, "text", "")
        if text:
            parts.append(text.strip())

    language_label = getattr(transcript, "language", "unknown")
    return " ".join(parts), language_label


class MyLogger:
    def __init__(self, app_ref):
        self.app = app_ref

    def debug(self, msg):
        if not msg.startswith("[debug] "):
            self.app.log(f"[CORE] {msg}")

    def info(self, msg):
        if "already exists" in msg:
            self.app.log(f"[SKIP] File exists: {msg}")
        else:
            self.app.log(f"[INFO] {msg}")

    def warning(self, msg):
        self.app.log(f"[WARN] {msg}")

    def error(self, msg):
        self.app.log(f"[ERROR] {msg}")


class YouTubeDownloaderApp:
    def __init__(self, root: tk.Tk):
        self.root = root
        self.root.title("YouTube Downloader Ultimate Batch")
        self.root.geometry("700x760")
        self.root.minsize(640, 640)

        try:
            icon_file = resource_path("icon.ico")
            if os.path.exists(icon_file):
                self.root.iconbitmap(icon_file)
        except Exception:
            pass

        try:
            import imageio_ffmpeg

            self.ffmpeg_dir = os.path.dirname(imageio_ffmpeg.get_ffmpeg_exe())
        except Exception:
            self.ffmpeg_dir = resource_path(".")

        self.current_lang = "uk"
        self.is_downloading = False
        self.is_updating = False
        self.stop_signal = False
        self._whisper_model = None
        self.settings_file = get_settings_path()
        self.pending_update: UpdateInfo | None = None
        self.ready_installer_path = None
        self._update_state = "idle"
        self._update_pct = 0.0

        self.save_path_var = tk.StringVar()
        self.remember_path_var = tk.BooleanVar()
        self.rename_var = tk.StringVar()
        self.progress_var = tk.DoubleVar()
        self.percent_text_var = tk.StringVar(value="0%")
        self.batch_status_var = tk.StringVar(value="")

        self.ai_summary_var = tk.BooleanVar()
        self.ai_subs_var = tk.BooleanVar()

        self.texts = {
            "uk": {
                "title": f"YouTube Downloader Batch v{APP_VERSION}",
                "url_lbl": "Список посилань (кожне з нового рядка):",
                "paste_btn": "Вставити з буфера",
                "path_lbl": "Папка збереження:",
                "browse_btn": "Обрати",
                "remember_chk": "Запам'ятати шлях",
                "ai_chk": "AI-саммарі (короткий зміст)",
                "whisper_chk": "Транскрипція (Whisper AI) - Повільно!",
                "quality_lbl": "Якість:",
                "duplicate_lbl": "Якщо файл існує:",
                "rename_lbl": "Перейменувати (тільки для 1 відео):",
                "download_btn": "ЗАВАНТАЖИТИ ВСЕ",
                "exit_btn": "ВИХІД",
                "status_lbl": "Лог подій:",
                "success": "Чергу завершено!",
                "stopped": "Завантаження зупинено.",
                "downloading": "Обробка...",
                "lang_btn": "English",
                "update_btn": "Оновлення",
                "update_checking": "Перевірка оновлень...",
                "update_none": f"У вас встановлена остання версія (v{APP_VERSION}).",
                "update_err": "Не вдалося перевірити оновлення: {err}",
                "update_downloading": "⬇️ Завантаження оновлення v{ver}... {pct:.0f}%",
                "update_ready_lbl": "✨ Оновлення v{ver} готове до встановлення",
                "update_restart_btn": "🔄 Перезавантажити та оновити",
                "update_installing": "Запуск тихого оновлення...",
                "confirm_restart_update": "Завантаження відео ще триває. Перервати та встановити оновлення v{ver}?",
                "confirm_exit": "Процес триває. Перервати?",
                "app_start": "Готовий до роботи. Вставте посилання.",
                "batch_info": "Завантаження {current} з {total}...",
                "warn_rename": "Увага: 'Нова назва' ігнорується для списку відео.",
                "err_no_ytdlp": "Модуль yt-dlp не встановлено. Запустіть install_runtime_deps.bat.",
            },
            "en": {
                "title": f"YouTube Downloader Batch v{APP_VERSION}",
                "url_lbl": "Link List (one per line):",
                "paste_btn": "Paste Clipboard",
                "path_lbl": "Save Folder:",
                "browse_btn": "Browse",
                "remember_chk": "Remember path",
                "ai_chk": "Generate AI Summary",
                "whisper_chk": "Transcription (Whisper AI) - Slow!",
                "quality_lbl": "Quality:",
                "duplicate_lbl": "If file exists:",
                "rename_lbl": "Rename (single video only):",
                "download_btn": "DOWNLOAD ALL",
                "exit_btn": "EXIT",
                "status_lbl": "Event Log:",
                "success": "Queue finished!",
                "stopped": "Download stopped.",
                "downloading": "Processing...",
                "lang_btn": "Українська",
                "update_btn": "Updates",
                "update_checking": "Checking for updates...",
                "update_none": f"You are up to date (v{APP_VERSION}).",
                "update_err": "Could not check for updates: {err}",
                "update_downloading": "⬇️ Downloading update v{ver}... {pct:.0f}%",
                "update_ready_lbl": "✨ Update v{ver} is ready to install",
                "update_restart_btn": "🔄 Restart to Update",
                "update_installing": "Launching silent update...",
                "confirm_restart_update": "A video download is in progress. Abort and install v{ver}?",
                "confirm_exit": "Process running. Abort?",
                "app_start": "Ready. Paste links below.",
                "batch_info": "Downloading {current} of {total}...",
                "warn_rename": "Warning: 'Rename' ignored for multiple videos.",
                "err_no_ytdlp": "yt-dlp is not installed. Run install_runtime_deps.bat.",
            },
        }

        self.create_widgets()
        self.load_settings()
        self.update_ui_text()
        self.root.protocol("WM_DELETE_WINDOW", self.confirm_exit)

        self.log(self.texts[self.current_lang]["app_start"])
        self.log(f"[SYSTEM] Version: v{APP_VERSION}")
        self.log(f"[SYSTEM] yt-dlp: {'OK' if yt_dlp is not None else 'Not Found'}")
        js_rt = detect_js_runtimes()
        self.log(
            f"[SYSTEM] JS Runtime: {', '.join(js_rt.keys()) if js_rt else 'Not Found'}"
        )
        self.log(f"[SYSTEM] Summary AI: {'OK' if AI_SUMMARY_AVAILABLE else 'Not Found'}")
        self.log(f"[SYSTEM] Whisper AI: {'OK' if AI_WHISPER_AVAILABLE else 'Not Found'}")
        self.root.after(1500, lambda: self.check_updates_async(silent=True))

    def _ui_call(self, func, *args, **kwargs) -> None:
        try:
            self.root.after(0, lambda: self._safe_run(func, *args, **kwargs))
        except tk.TclError:
            pass

    @staticmethod
    def _safe_run(func, *args, **kwargs) -> None:
        try:
            func(*args, **kwargs)
        except tk.TclError:
            pass

    def create_widgets(self) -> None:
        self.top_frame = tk.Frame(self.root)
        self.top_frame.pack(fill="x", pady=5)
        self.lang_button = tk.Button(
            self.top_frame,
            text=self.texts[self.current_lang]["lang_btn"],
            command=self.toggle_language,
        )
        self.lang_button.pack(side="right", padx=(4, 10))
        self.update_button = tk.Button(
            self.top_frame,
            text=self.texts[self.current_lang]["update_btn"],
            command=lambda: self.check_updates_async(silent=False),
        )
        self.update_button.pack(side="right", padx=4)
        self.header_lbl = tk.Label(
            self.top_frame,
            text=self.texts[self.current_lang]["title"],
            font=("Arial", 16, "bold"),
            fg="#333",
        )
        self.header_lbl.pack(side="left", padx=20)

        # Non-intrusive update banner (hidden until an update is downloading/ready)
        self.update_banner = tk.Frame(
            self.root, bg="#e8f5e9", highlightbackground="#43a047", highlightthickness=1
        )
        self.update_banner_lbl = tk.Label(
            self.update_banner,
            text="",
            bg="#e8f5e9",
            fg="#1b5e20",
            font=("Arial", 9, "bold"),
        )
        self.update_banner_lbl.pack(side="left", padx=10, pady=5)
        self.restart_update_btn = tk.Button(
            self.update_banner,
            text="",
            bg="#2e7d32",
            fg="white",
            activebackground="#1b5e20",
            activeforeground="white",
            font=("Arial", 9, "bold"),
            relief="flat",
            padx=10,
            pady=2,
            command=self.restart_to_apply_update,
        )

        self.url_lbl = tk.Label(self.root, text=self.texts[self.current_lang]["url_lbl"])
        self.url_lbl.pack(anchor="w", padx=20)

        url_frame = tk.Frame(self.root)
        url_frame.pack(fill="both", padx=20, pady=4, expand=False)

        scroll = tk.Scrollbar(url_frame)
        scroll.pack(side="right", fill="y")
        self.url_text = tk.Text(url_frame, height=5, width=50, font=("Consolas", 10))
        self.url_text.pack(side="left", fill="both", expand=True)
        scroll.config(command=self.url_text.yview)
        self.url_text.config(yscrollcommand=scroll.set)

        self.paste_btn = tk.Button(
            self.root,
            text=self.texts[self.current_lang]["paste_btn"],
            command=self.paste_clipboard,
        )
        self.paste_btn.pack(anchor="e", padx=20)

        settings_frame = tk.Frame(self.root)
        settings_frame.pack(fill="x", padx=20, pady=6)

        self.qual_lbl = tk.Label(settings_frame, text=self.texts[self.current_lang]["quality_lbl"])
        self.qual_lbl.grid(row=0, column=0, sticky="w")
        self.quality_combo = ttk.Combobox(
            settings_frame,
            values=QUALITY_OPTIONS,
            state="readonly",
            width=25,
        )
        self.quality_combo.current(0)
        self.quality_combo.grid(row=1, column=0, sticky="w", padx=(0, 10))

        self.dup_lbl = tk.Label(settings_frame, text=self.texts[self.current_lang]["duplicate_lbl"])
        self.dup_lbl.grid(row=0, column=1, sticky="w")
        self.dup_combo = ttk.Combobox(
            settings_frame,
            values=DUPLICATE_OPTIONS,
            state="readonly",
            width=25,
        )
        self.dup_combo.current(0)
        self.dup_combo.grid(row=1, column=1, sticky="w")

        self.ren_lbl = tk.Label(self.root, text=self.texts[self.current_lang]["rename_lbl"])
        self.ren_lbl.pack(anchor="w", padx=20, pady=(6, 0))
        tk.Entry(self.root, textvariable=self.rename_var).pack(fill="x", padx=20, pady=3)

        self.path_lbl = tk.Label(self.root, text=self.texts[self.current_lang]["path_lbl"])
        self.path_lbl.pack(anchor="w", padx=20)
        fr_path = tk.Frame(self.root)
        fr_path.pack(fill="x", padx=20)
        tk.Entry(fr_path, textvariable=self.save_path_var).pack(side="left", fill="x", expand=True)
        self.br_btn = tk.Button(
            fr_path,
            text=self.texts[self.current_lang]["browse_btn"],
            command=self.browse_folder,
        )
        self.br_btn.pack(side="right", padx=5)

        self.chk_btn = tk.Checkbutton(
            self.root,
            text=self.texts[self.current_lang]["remember_chk"],
            variable=self.remember_path_var,
        )
        self.chk_btn.pack(anchor="w", padx=20)

        self.ai_chk_btn = tk.Checkbutton(
            self.root,
            text=self.texts[self.current_lang]["ai_chk"],
            variable=self.ai_summary_var,
            fg="blue",
        )
        self.ai_chk_btn.pack(anchor="w", padx=20)
        if not AI_SUMMARY_AVAILABLE:
            self.ai_chk_btn.config(state="disabled")

        self.whisper_chk_btn = tk.Checkbutton(
            self.root,
            text=self.texts[self.current_lang]["whisper_chk"],
            variable=self.ai_subs_var,
            fg="purple",
            font=("Arial", 9, "bold"),
        )
        self.whisper_chk_btn.pack(anchor="w", padx=20)
        if not AI_WHISPER_AVAILABLE:
            self.whisper_chk_btn.config(state="disabled")

        tk.Label(
            self.root,
            textvariable=self.batch_status_var,
            font=("Arial", 10, "bold"),
            fg="#e67e22",
        ).pack(pady=(8, 0))
        tk.Label(self.root, textvariable=self.percent_text_var, font=("Arial", 9)).pack()
        self.progress_bar = ttk.Progressbar(
            self.root,
            orient="horizontal",
            length=100,
            mode="determinate",
            variable=self.progress_var,
        )
        self.progress_bar.pack(fill="x", padx=20, pady=4)

        self.dl_btn = tk.Button(
            self.root,
            text=self.texts[self.current_lang]["download_btn"],
            bg="#4CAF50",
            fg="white",
            font=("Arial", 12, "bold"),
            command=self.start_download_thread,
        )
        self.dl_btn.pack(pady=6, ipadx=30, ipady=4)

        self.st_lbl = tk.Label(self.root, text=self.texts[self.current_lang]["status_lbl"])
        self.st_lbl.pack(anchor="w", padx=20)

        self.log_text = tk.Text(
            self.root,
            height=8,
            state="disabled",
            bg="#f0f0f0",
            font=("Consolas", 8),
        )
        self.log_text.pack(fill="both", padx=20, pady=4, expand=True)

        self.exit_btn = tk.Button(
            self.root,
            text=self.texts[self.current_lang]["exit_btn"],
            bg="#f44336",
            fg="white",
            font=("Arial", 10, "bold"),
            command=self.confirm_exit,
        )
        self.exit_btn.pack(pady=8, ipadx=20)

    def paste_clipboard(self) -> None:
        try:
            self.url_text.insert(tk.END, self.root.clipboard_get() + "\n")
        except tk.TclError:
            pass

    def confirm_exit(self) -> None:
        if self.is_downloading:
            if messagebox.askyesno("Warning", self.texts[self.current_lang]["confirm_exit"]):
                self.stop_signal = True
                self.root.destroy()
        else:
            self.root.destroy()

    def toggle_language(self) -> None:
        self.current_lang = "en" if self.current_lang == "uk" else "uk"
        self.update_ui_text()
        if self.remember_path_var.get():
            self.save_settings()

    def update_ui_text(self) -> None:
        t = self.texts[self.current_lang]
        self.root.title(t["title"])
        self.header_lbl.config(text=t["title"])
        self.url_lbl.config(text=t["url_lbl"])
        self.paste_btn.config(text=t["paste_btn"])
        self.path_lbl.config(text=t["path_lbl"])
        self.br_btn.config(text=t["browse_btn"])
        self.chk_btn.config(text=t["remember_chk"])
        self.qual_lbl.config(text=t["quality_lbl"])
        self.dup_lbl.config(text=t["duplicate_lbl"])
        self.ren_lbl.config(text=t["rename_lbl"])
        self.dl_btn.config(text=t["download_btn"])
        self.st_lbl.config(text=t["status_lbl"])
        self.lang_button.config(text=t["lang_btn"])
        self.update_button.config(text=t["update_btn"])
        self.exit_btn.config(text=t["exit_btn"])
        self.ai_chk_btn.config(text=t["ai_chk"])
        self.whisper_chk_btn.config(text=t["whisper_chk"])
        self._refresh_update_banner()

    def browse_folder(self) -> None:
        d = filedialog.askdirectory()
        if d:
            self.save_path_var.set(d)

    def _refresh_update_banner(self) -> None:
        t = self.texts[self.current_lang]
        if self._update_state == "downloading" and self.pending_update is not None:
            self.update_banner.config(bg="#e3f2fd", highlightbackground="#1e88e5")
            self.update_banner_lbl.config(
                bg="#e3f2fd",
                fg="#0d47a1",
                text=t["update_downloading"].format(
                    ver=self.pending_update.version,
                    pct=self._update_pct,
                ),
            )
            self.restart_update_btn.pack_forget()
            if not self.update_banner.winfo_ismapped():
                self.update_banner.pack(
                    after=self.top_frame, fill="x", padx=20, pady=(0, 6)
                )
        elif self._update_state == "ready" and self.pending_update is not None:
            self.update_banner.config(bg="#e8f5e9", highlightbackground="#43a047")
            self.update_banner_lbl.config(
                bg="#e8f5e9",
                fg="#1b5e20",
                text=t["update_ready_lbl"].format(ver=self.pending_update.version),
            )
            self.restart_update_btn.config(text=t["update_restart_btn"], state="normal")
            if not self.restart_update_btn.winfo_ismapped():
                self.restart_update_btn.pack(side="right", padx=8, pady=4)
            if not self.update_banner.winfo_ismapped():
                self.update_banner.pack(
                    after=self.top_frame, fill="x", padx=20, pady=(0, 6)
                )
        else:
            self.update_banner.pack_forget()

    def check_updates_async(self, *, silent: bool = False) -> None:
        if self._update_state == "ready" and self.ready_installer_path is not None:
            if not silent:
                self.restart_to_apply_update()
            return
        if self.is_updating or self._update_state in ("checking", "downloading"):
            return
        self._update_state = "checking"
        if not silent:
            self.log(f"[UPDATE] {self.texts[self.current_lang]['update_checking']}")
        threading.Thread(
            target=self._check_updates_worker,
            kwargs={"silent": silent},
            daemon=True,
        ).start()

    def _check_updates_worker(self, *, silent: bool) -> None:
        try:
            update = check_for_update()
        except HTTPError as exc:
            self._update_state = "idle"
            if not silent:
                msg = self.texts[self.current_lang]["update_err"].format(
                    err=f"HTTP {exc.code}"
                )
                self.log(f"[UPDATE] {msg}")
                self._ui_call(messagebox.showwarning, "Updates", msg)
            return
        except (URLError, TimeoutError, OSError, ValueError) as exc:
            self._update_state = "idle"
            if not silent:
                msg = self.texts[self.current_lang]["update_err"].format(err=exc)
                self.log(f"[UPDATE] {msg}")
                self._ui_call(messagebox.showwarning, "Updates", msg)
            return

        if update is None:
            self._update_state = "idle"
            if not silent:
                msg = self.texts[self.current_lang]["update_none"]
                self.log(f"[UPDATE] {msg}")
                self._ui_call(messagebox.showinfo, "Updates", msg)
            return

        self.pending_update = update
        self._update_state = "downloading"
        self._update_pct = 0.0
        self.log(f"[UPDATE] New version available: v{update.version}. Downloading in background...")
        self._ui_call(self._refresh_update_banner)
        self._download_update_in_background(update, silent=silent)

    def _download_update_in_background(
        self, update: UpdateInfo, *, silent: bool
    ) -> None:
        def on_progress(downloaded: int, total: int) -> None:
            if total > 0:
                pct = min(100.0, downloaded * 100.0 / total)
                if pct - self._update_pct >= 2.0 or pct >= 100.0:
                    self._update_pct = pct
                    self._ui_call(self._refresh_update_banner)

        try:
            installer_path = download_installer(update, progress_callback=on_progress)
            self.ready_installer_path = installer_path
            self._update_state = "ready"
            self._update_pct = 100.0
            self.log(
                f"[UPDATE] v{update.version} ready! Click 'Restart to Update' to install."
            )
            self._ui_call(self._refresh_update_banner)
        except Exception as exc:
            self._update_state = "idle"
            self._ui_call(self._refresh_update_banner)
            err_msg = self.texts[self.current_lang]["update_err"].format(err=exc)
            self.log(f"[UPDATE ERROR] {err_msg}")
            if not silent:
                self._ui_call(messagebox.showerror, "Update Error", err_msg)

    def restart_to_apply_update(self) -> None:
        if self.ready_installer_path is None or self.pending_update is None:
            return
        t = self.texts[self.current_lang]
        if self.is_downloading:
            confirm = t["confirm_restart_update"].format(ver=self.pending_update.version)
            if not messagebox.askyesno("Update", confirm):
                return
            self.stop_signal = True

        self.is_updating = True
        self.restart_update_btn.config(state="disabled")
        self.log(f"[UPDATE] {t['update_installing']}")
        try:
            launch_silent_installer(self.ready_installer_path)
            self.root.destroy()
        except Exception as exc:
            self.is_updating = False
            self.restart_update_btn.config(state="normal")
            err_msg = t["update_err"].format(err=exc)
            self.log(f"[UPDATE ERROR] {err_msg}")
            messagebox.showerror("Update Error", err_msg)

    def log(self, msg: str) -> None:
        timestamp = datetime.datetime.now().strftime("%H:%M:%S")
        self._ui_call(self._write_log, f"[{timestamp}] {msg}")

    def _write_log(self, msg: str) -> None:
        self.log_text.config(state="normal")
        self.log_text.insert(tk.END, msg + "\n")
        self.log_text.see(tk.END)
        self.log_text.config(state="disabled")

    def start_download_thread(self) -> None:
        if self.is_downloading:
            return

        t = self.texts[self.current_lang]
        if yt_dlp is None:
            messagebox.showerror("Error", t["err_no_ytdlp"])
            self.log(f"[ERROR] {t['err_no_ytdlp']}")
            return

        raw_text = self.url_text.get("1.0", tk.END)
        urls = [u.strip() for u in raw_text.splitlines() if u.strip()]
        path = self.save_path_var.get().strip()

        if not urls:
            self.log("[ERROR] No URLs provided!")
            return
        if not path:
            self.log("[ERROR] Path is empty!")
            return

        os.makedirs(path, exist_ok=True)
        if self.remember_path_var.get():
            self.save_settings()

        job = {
            "urls": urls,
            "path": path,
            "custom_name": self.rename_var.get().strip(),
            "quality": self.quality_combo.get(),
            "dup_mode": self.dup_combo.get(),
            "ai_summary": self.ai_summary_var.get(),
            "ai_subs": self.ai_subs_var.get(),
            "texts": dict(t),
        }

        self.is_downloading = True
        self.stop_signal = False
        self.dl_btn.config(state="disabled", bg="#cccccc")

        threading.Thread(target=self.batch_process, args=(job,), daemon=True).start()

    def batch_process(self, job: dict) -> None:
        urls = job["urls"]
        path = job["path"]
        custom_name = job["custom_name"]
        t = job["texts"]
        total_files = len(urls)

        try:
            if custom_name and total_files > 1:
                self.log(f"[WARN] {t['warn_rename']}")
                custom_name = ""

            self.log("=========================================")
            self.log(f"[BATCH START] Found {total_files} links.")

            for i, url in enumerate(urls):
                if self.stop_signal:
                    self.log("[STOP] Batch processing stopped by user.")
                    break

                current_num = i + 1
                msg = t["batch_info"].format(current=current_num, total=total_files)
                self._ui_call(self.batch_status_var.set, msg)
                self.log(f"--- Processing {current_num}/{total_files}: {url} ---")

                self.download_single(url, path, custom_name, job)

            if self.stop_signal:
                self._ui_call(self.batch_status_var.set, t["stopped"])
            else:
                self._ui_call(self.batch_status_var.set, t["success"])
                self._ui_call(self.percent_text_var.set, "100%")
                self._ui_call(self.progress_var.set, 100)
                self._ui_call(messagebox.showinfo, "Done", t["success"])
        finally:
            self.is_downloading = False
            self._ui_call(self.dl_btn.config, state="normal", bg="#4CAF50")

    def _build_yt_opts(
        self,
        outtmpl: str,
        dup_mode: str,
        my_logger: MyLogger,
        *,
        fmt: str,
        audio_only: bool = False,
    ) -> dict:
        opts = {
            "outtmpl": outtmpl,
            "ffmpeg_location": self.ffmpeg_dir,
            "progress_hooks": [self.progress_hook],
            "logger": my_logger,
            "noplaylist": True,
            "format": fmt,
            "remote_components": {"ejs:github"},
        }
        js_runtimes = detect_js_runtimes()
        if js_runtimes:
            opts["js_runtimes"] = js_runtimes
        if audio_only:
            opts["postprocessors"] = [
                {"key": "FFmpegExtractAudio", "preferredcodec": "mp3"}
            ]
        else:
            opts["merge_output_format"] = "mp4"

        if "Skip" in dup_mode:
            opts["no_overwrites"] = True
        elif "Overwrite" in dup_mode:
            opts["force_overwrites"] = True
        elif "Rename" in dup_mode:
            opts["no_overwrites"] = True
        return opts

    def _resolve_outtmpl(
        self,
        url: str,
        path: str,
        custom_name: str,
        dup_mode: str,
        expected_ext: str,
        my_logger: MyLogger,
    ) -> str:
        if "Rename" not in dup_mode:
            if custom_name:
                return os.path.join(path, f"{sanitize_filename(custom_name)}.%(ext)s")
            return os.path.join(path, "%(title)s.%(ext)s")

        base_name = sanitize_filename(custom_name) if custom_name else None
        if not base_name:
            try:
                with yt_dlp.YoutubeDL({"quiet": True, "noplaylist": True, "logger": my_logger}) as ydl:
                    meta = ydl.extract_info(url, download=False)
                    base_name = sanitize_filename(meta.get("title", "video"))
            except Exception:
                base_name = "video"

        unique_base = resolve_unique_base_path(path, base_name, expected_ext)
        return f"{unique_base}.%(ext)s"

    def _run_download(self, url: str, opts: dict) -> tuple[bool, str, str, str]:
        video_id = ""
        video_title = ""
        final_path = ""
        with yt_dlp.YoutubeDL(opts) as ydl:
            info = ydl.extract_info(url, download=True)
            video_id = info.get("id") or ""
            video_title = info.get("title") or "video"
            if "requested_downloads" in info and info["requested_downloads"]:
                final_path = info["requested_downloads"][0].get("filepath", "")
            else:
                final_path = ydl.prepare_filename(info)
        return os.path.exists(final_path), video_id, video_title, final_path

    def download_single(self, url: str, path: str, custom_name: str, job: dict) -> None:
        self._ui_call(self.progress_var.set, 0)
        self._ui_call(self.percent_text_var.set, "0%")

        my_logger = MyLogger(self)
        dup_mode = job["dup_mode"]
        quality = job["quality"]

        download_success = False
        video_id = ""
        video_title = ""
        final_path = ""

        if "MP4 + MP3" in quality:
            self.log("[INFO] Dual mode: downloading both MP3 and MP4")
            try:
                audio_tmpl = self._resolve_outtmpl(url, path, custom_name, dup_mode, "mp3", my_logger)
                opts_audio = self._build_yt_opts(
                    audio_tmpl, dup_mode, my_logger, fmt="bestaudio/best", audio_only=True
                )
                self.log("[AUDIO] Downloading audio as MP3...")
                _, video_id, video_title, _ = self._run_download(url, opts_audio)
                self.log("[AUDIO] MP3 download complete")
            except _DownloadCancelled:
                self.log("[STOP] Audio download cancelled.")
                return
            except Exception as e:
                self.log(f"[ERROR] MP3 download failed: {e}")

            try:
                video_tmpl = self._resolve_outtmpl(url, path, custom_name, dup_mode, "mp4", my_logger)
                opts_video = self._build_yt_opts(
                    video_tmpl, dup_mode, my_logger, fmt="bestvideo+bestaudio/best", audio_only=False
                )
                self.log("[VIDEO] Downloading video as MP4...")
                download_success, vid_id, vid_title, final_path = self._run_download(url, opts_video)
                video_id = video_id or vid_id
                video_title = video_title or vid_title
                self.log("[VIDEO] MP4 download complete")
            except _DownloadCancelled:
                self.log("[STOP] Video download cancelled.")
                return
            except Exception as e:
                self.log(f"[ERROR] MP4 download failed: {e}")
                return
        else:
            audio_only = "Audio Only" in quality
            expected_ext = "mp3" if audio_only else "mp4"
            outtmpl = self._resolve_outtmpl(url, path, custom_name, dup_mode, expected_ext, my_logger)
            opts = self._build_yt_opts(
                outtmpl,
                dup_mode,
                my_logger,
                fmt=build_format_selector(quality),
                audio_only=audio_only,
            )
            try:
                download_success, video_id, video_title, final_path = self._run_download(url, opts)
            except _DownloadCancelled:
                self.log("[STOP] Download cancelled.")
                return
            except Exception as e:
                self.log(f"[ERROR] {e}")
                return

        if download_success:
            if job["ai_summary"] and AI_SUMMARY_AVAILABLE and video_id:
                self.generate_ai_summary(video_id, path, custom_name or video_title)

            if job["ai_subs"] and AI_WHISPER_AVAILABLE and final_path:
                txt_path = os.path.splitext(final_path)[0] + "_AI.txt"
                if os.path.exists(txt_path) and "Skip" in dup_mode:
                    self.log("[SKIP] Whisper transcription already exists.")
                else:
                    self.log(f"[WHISPER] Processing: {os.path.basename(final_path)}")
                    self.generate_whisper_subtitles(final_path)

    def generate_whisper_subtitles(self, audio_path: str) -> None:
        try:
            if self._whisper_model is None:
                self._whisper_model = whisper.load_model("base")
            result = self._whisper_model.transcribe(audio_path)

            base_name = os.path.splitext(audio_path)[0]
            srt_path = f"{base_name}_AI.srt"
            with open(srt_path, "w", encoding="utf-8") as f:
                for i, segment in enumerate(result["segments"]):
                    start = format_timestamp(segment["start"])
                    end = format_timestamp(segment["end"])
                    text = segment["text"].strip()
                    f.write(f"{i + 1}\n{start} --> {end}\n{text}\n\n")

            txt_path = f"{base_name}_AI.txt"
            with open(txt_path, "w", encoding="utf-8") as f:
                for segment in result["segments"]:
                    f.write(segment["text"].strip() + "\n")

            self.log("[WHISPER] Saved .srt and .txt files.")
        except Exception as e:
            self.log(f"[WHISPER ERROR] {e}")

    def generate_ai_summary(self, video_id: str, save_path: str, file_name: str) -> None:
        try:
            full_text, lang_label = extract_transcript_text(YouTubeTranscriptApi, video_id)
            if not full_text.strip():
                self.log("[SUMMARY] Empty transcript; skipped.")
                return

            auto_abstractor = TopNRankAbstractor()
            nlp_base = NlpBase()
            nlp_base.delimiter_list = [".", "?", "!"]
            tokenizable_doc = SimpleTokenizer().tokenize(full_text)
            result_dict = auto_abstractor.summarize(full_text, tokenizable_doc, nlp_base)

            summary_points = [
                f"- {s.strip()}" for s in result_dict.get("summarize_result", []) if s.strip()
            ]
            safe_filename = sanitize_filename(file_name)
            summary_file = os.path.join(save_path, f"{safe_filename}_summary.txt")

            with open(summary_file, "w", encoding="utf-8") as f:
                f.write(f"AI SUMMARY ({lang_label}):\n\n" + "\n".join(summary_points))
            self.log(f"[SUMMARY] Saved: {os.path.basename(summary_file)}")
        except Exception as e:
            self.log(f"[SUMMARY ERROR] {e}")

    def progress_hook(self, d: dict) -> None:
        if self.stop_signal:
            raise _DownloadCancelled()
        if d.get("status") == "downloading":
            try:
                p_str = d.get("_percent_str", "0%").replace("%", "")
                p_str = ANSI_ESCAPE_RE.sub("", p_str).strip()
                pct = float(p_str)
                self._ui_call(self.progress_var.set, pct)
                self._ui_call(self.percent_text_var.set, f"{pct:.1f}%")
            except Exception:
                pass

    def save_settings(self) -> None:
        try:
            with open(self.settings_file, "w", encoding="utf-8") as f:
                json.dump(
                    {
                        "path": self.save_path_var.get(),
                        "rem": bool(self.remember_path_var.get()),
                        "lang": self.current_lang,
                    },
                    f,
                    ensure_ascii=False,
                    indent=2,
                )
        except OSError as e:
            self.log(f"[WARN] Could not save settings: {e}")

    def load_settings(self) -> None:
        if os.path.exists(self.settings_file):
            try:
                with open(self.settings_file, "r", encoding="utf-8") as f:
                    d = json.load(f)
                    lang = d.get("lang", "uk")
                    if lang in self.texts:
                        self.current_lang = lang
                    if d.get("rem"):
                        self.save_path_var.set(d.get("path", ""))
                        self.remember_path_var.set(True)
            except Exception:
                pass


def is_restricted_region(
    *,
    geo_id: int | None = None,
    lcid: int | None = None,
) -> bool:
    """Return True if the Windows system region/locale is Russia (GeoID 203 or ru-RU 0x0419)."""
    if geo_id is None and lcid is None:
        if os.name != "nt":
            return False
        try:
            import ctypes

            k32 = ctypes.windll.kernel32
            geo_id = int(k32.GetUserGeoID(16))
            lcid = int(k32.GetUserDefaultLCID()) & 0xFFFF
        except Exception:
            return False

    return (geo_id == 203) or ((lcid is not None) and ((lcid & 0xFFFF) == 0x0419))


def main() -> None:
    if is_restricted_region():
        root = tk.Tk()
        root.withdraw()
        messagebox.showerror("Error", "This software is not available in your region.")
        root.destroy()
        sys.exit(1)

    os.environ["PATH"] = resource_path(".") + os.pathsep + os.environ.get("PATH", "")
    try:
        if not ensure_runtime_dependencies():
            print("[DEPENDENCIES] Warning: yt_dlp may be unavailable.")
    except Exception as e:
        print(f"[DEPENDENCIES] Pre-check failed: {e}")

    root = tk.Tk()
    YouTubeDownloaderApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
