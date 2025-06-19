from tkinter import ttk, filedialog, messagebox
import tkinter as tk
import threading
import os
import subprocess
import sys
import json

class YouTubeDownloader:
    def __init__(self, root):
        self.root = root
        self.root.title("YouTube Video Downloader")
        self.root.geometry("700x520")
        self.root.resizable(True, True)

        self.current_language = tk.StringVar(value="uk")
        self.download_path = tk.StringVar(value=os.path.expanduser("~/Downloads"))
        self.url_var = tk.StringVar()
        self.quality_var = tk.StringVar(value="best")
        self.format_var = tk.StringVar(value="mp4")
        self.filename_var = tk.StringVar()
        self.always_remember_path = tk.BooleanVar(value=False)
        self.settings_file = "settings.json"

        self.load_languages()
        self.load_settings()
        self.create_widgets()
        self.check_dependencies()
        self.update_language()

        self.root.protocol("WM_DELETE_WINDOW", self.on_exit)

    def load_languages(self):
        self.languages = {
            "uk": {
                "title": "Завантажувач відео з YouTube",
                "url_label": "URL відео:",
                "path_label": "Шлях збереження:",
                "browse": "Огляд",
                "quality_label": "Якість:",
                "format_label": "Формат:",
                "language_label": "Мова:",
                "download": "Завантажити",
                "log_label": "Лог",
                "filename_label": "Ім’я файлу:",
                "remember_path": "Запам’ятати шлях",
                "warning": "Попередження",
                "enter_url": "Введіть URL відео",
                "error": "Помилка",
                "success": "Успіх",
                "download_complete": "Відео успішно завантажено!",
                "download_error": "Сталася помилка під час завантаження",
                "ytdlp_found": "✓ yt-dlp знайдено",
                "ytdlp_not_found": "⚠ yt-dlp не знайдено. Встановлюється...",
                "ytdlp_installed": "✓ yt-dlp успішно встановлено",
                "ytdlp_install_error": "✗ Помилка встановлення yt-dlp",
                "ytdlp_manual_install": "Не вдалося встановити yt-dlp. Встановіть його вручну: pip install yt-dlp",
                "starting_download": "Початок завантаження:",
                "download_success": "✓ Завантаження завершено успішно!",
                "download_failed": "✗ Помилка завантаження"
            },
            "en": {
                "title": "YouTube Video Downloader",
                "url_label": "Video URL:",
                "path_label": "Save path:",
                "browse": "Browse",
                "quality_label": "Quality:",
                "format_label": "Format:",
                "language_label": "Language:",
                "download": "Download",
                "log_label": "Log",
                "filename_label": "Filename:",
                "remember_path": "Remember path",
                "warning": "Warning",
                "enter_url": "Enter video URL",
                "error": "Error",
                "success": "Success",
                "download_complete": "Video downloaded successfully!",
                "download_error": "An error occurred during download",
                "ytdlp_found": "✓ yt-dlp found",
                "ytdlp_not_found": "⚠ yt-dlp not found. Installing...",
                "ytdlp_installed": "✓ yt-dlp successfully installed",
                "ytdlp_install_error": "✗ yt-dlp installation error",
                "ytdlp_manual_install": "Failed to install yt-dlp. Install it manually: pip install yt-dlp",
                "starting_download": "Starting download:",
                "download_success": "✓ Download completed successfully!",
                "download_failed": "✗ Download error"
            },
            "ru": {
                "title": "Загрузчик видео с YouTube",
                "url_label": "URL видео:",
                "path_label": "Путь сохранения:",
                "browse": "Обзор",
                "quality_label": "Качество:",
                "format_label": "Формат:",
                "language_label": "Язык:",
                "download": "Скачать",
                "log_label": "Лог",
                "filename_label": "Имя файла:",
                "remember_path": "Запомнить путь",
                "warning": "Предупреждение",
                "enter_url": "Введите URL видео",
                "error": "Ошибка",
                "success": "Успех",
                "download_complete": "Видео успешно скачано!",
                "download_error": "Ошибка при скачивании",
                "ytdlp_found": "✓ yt-dlp найден",
                "ytdlp_not_found": "⚠ yt-dlp не найден. Устанавливается...",
                "ytdlp_installed": "✓ yt-dlp успешно установлен",
                "ytdlp_install_error": "✗ Ошибка установки yt-dlp",
                "ytdlp_manual_install": "Установите yt-dlp вручную: pip install yt-dlp",
                "starting_download": "Начинаю скачивание:",
                "download_success": "✓ Скачивание завершено успешно!",
                "download_failed": "✗ Ошибка при скачивании"
            }
        }

    def get_text(self, key):
        return self.languages[self.current_language.get()].get(key, key)

    def load_settings(self):
        if os.path.exists(self.settings_file):
            try:
                with open(self.settings_file, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                    self.download_path.set(data.get("download_path", self.download_path.get()))
                    self.always_remember_path.set(data.get("remember_path", False))
                    self.current_language.set(data.get("language", self.current_language.get()))
            except Exception:
                pass

    def save_settings(self):
        try:
            data = {
                "download_path": self.download_path.get() if self.always_remember_path.get() else "",
                "remember_path": self.always_remember_path.get(),
                "language": self.current_language.get()
            }
            with open(self.settings_file, 'w', encoding='utf-8') as f:
                json.dump(data, f, ensure_ascii=False, indent=4)
        except Exception:
            pass

    def on_exit(self):
        self.save_settings()
        self.root.destroy()

    def create_widgets(self):
        main_frame = ttk.Frame(self.root, padding="10")
        main_frame.grid(row=0, column=0, sticky=(tk.W, tk.E, tk.N, tk.S))

        # Добавлено: обработка всех горячих клавиш Windows для всех раскладок
        def handle_hotkeys_generic(event):
            ctrl = (event.state & 0x4) != 0
            shift = (event.state & 0x1) != 0
            alt = (event.state & 0x8) != 0
            widget = event.widget

            # Ctrl + V
            if ctrl and event.keycode == 86:
                try:
                    widget.delete(0, tk.END)
                    widget.insert(0, widget.master.clipboard_get())
                except tk.TclError:
                    pass
                return "break"

            # Ctrl + C
            elif ctrl and event.keycode == 67:
                try:
                    selection = widget.selection_get()
                    widget.master.clipboard_clear()
                    widget.master.clipboard_append(selection)
                except tk.TclError:
                    pass
                return "break"

            # Ctrl + X
            elif ctrl and event.keycode == 88:
                try:
                    selection = widget.selection_get()
                    widget.master.clipboard_clear()
                    widget.master.clipboard_append(selection)
                    start = widget.index(tk.SEL_FIRST)
                    end = widget.index(tk.SEL_LAST)
                    widget.delete(start, end)
                except tk.TclError:
                    pass
                return "break"

            # Ctrl + A
            elif ctrl and event.keycode == 65:
                widget.select_range(0, tk.END)
                return "break"

            # Shift + Insert
            elif shift and event.keycode == 82:
                try:
                    widget.delete(0, tk.END)
                    widget.insert(0, widget.master.clipboard_get())
                except tk.TclError:
                    pass
                return "break"

            return



        self.root.columnconfigure(0, weight=1)
        self.root.rowconfigure(0, weight=1)
        main_frame.columnconfigure(1, weight=1)

        self.language_label = ttk.Label(main_frame)
        self.language_label.grid(row=0, column=0, sticky=tk.W, pady=5)

        language_combo = ttk.Combobox(main_frame, textvariable=self.current_language,
                                      values=["uk", "en", "ru"], state="readonly", width=10)
        language_combo.grid(row=0, column=1, sticky=tk.W, pady=5, padx=(10, 0))
        language_combo.bind('<<ComboboxSelected>>', self.on_language_change)

        self.url_label = ttk.Label(main_frame)
        self.url_label.grid(row=1, column=0, sticky=tk.W, pady=5)

        self.url_entry = ttk.Entry(main_frame, textvariable=self.url_var, width=50)
        self.url_entry.grid(row=1, column=1, columnspan=2, sticky=(tk.W, tk.E), pady=5, padx=(10, 0))
        self.url_entry.bind("<FocusOut>", self.fetch_video_title)
        self.url_entry.bind("<KeyRelease>", self.on_url_change)  # Добавлено: обновлять имя при изменении
        # Добавлено: обработка вставки для всех раскладок
        self.url_entry.bind("<KeyPress>", handle_hotkeys_generic)

        self.path_label = ttk.Label(main_frame)
        self.path_label.grid(row=2, column=0, sticky=tk.W, pady=5)

        self.path_entry = ttk.Entry(main_frame, textvariable=self.download_path, width=40)
        self.path_entry.grid(row=2, column=1, sticky=(tk.W, tk.E), pady=5, padx=(10, 0))

        self.browse_btn = ttk.Button(main_frame, command=self.browse_folder)
        self.browse_btn.grid(row=2, column=2, pady=5, padx=(5, 0))

        self.remember_checkbox = ttk.Checkbutton(main_frame, variable=self.always_remember_path)
        self.remember_checkbox.grid(row=2, column=3, padx=(10, 0))

        self.quality_label = ttk.Label(main_frame)
        self.quality_label.grid(row=3, column=0, sticky=tk.W, pady=5)

        self.quality_combo = ttk.Combobox(main_frame, textvariable=self.quality_var,
                                          values=["best", "worst", "1080p", "720p", "480p", "360p", "240p"])
        self.quality_combo.grid(row=3, column=1, sticky=tk.W, pady=5, padx=(10, 0))

        self.format_label = ttk.Label(main_frame)
        self.format_label.grid(row=4, column=0, sticky=tk.W, pady=5)

        self.format_combo = ttk.Combobox(main_frame, textvariable=self.format_var,
                                         values=["mp4", "webm", "mkv", "mp3", "m4a"])
        self.format_combo.grid(row=4, column=1, sticky=tk.W, pady=5, padx=(10, 0))

        self.filename_label = ttk.Label(main_frame)
        self.filename_label.grid(row=5, column=0, sticky=tk.W, pady=5)

        self.filename_entry = ttk.Entry(main_frame, textvariable=self.filename_var, width=40)
        self.filename_entry.grid(row=5, column=1, columnspan=2, sticky=(tk.W, tk.E), padx=(10, 0))
        self.filename_entry.bind("<KeyPress>", handle_hotkeys_generic)  # Добавлено: обработка горячих клавиш

        self.download_btn = ttk.Button(main_frame, command=self.start_download)
        self.download_btn.grid(row=6, column=0, columnspan=3, pady=20)

        self.progress = ttk.Progressbar(main_frame, mode='indeterminate')
        self.progress.grid(row=7, column=0, columnspan=3, sticky=(tk.W, tk.E), pady=10)

        self.log_frame = ttk.LabelFrame(main_frame, padding="5")
        self.log_frame.grid(row=8, column=0, columnspan=4, sticky=(tk.W, tk.E, tk.N, tk.S), pady=10)
        self.log_frame.columnconfigure(0, weight=1)
        self.log_frame.rowconfigure(0, weight=1)
        main_frame.rowconfigure(8, weight=1)

        self.log_text = tk.Text(self.log_frame, height=8, wrap=tk.WORD)
        scrollbar = ttk.Scrollbar(self.log_frame, orient=tk.VERTICAL, command=self.log_text.yview)
        self.log_text.configure(yscrollcommand=scrollbar.set)
        self.log_text.grid(row=0, column=0, sticky=(tk.W, tk.E, tk.N, tk.S))
        scrollbar.grid(row=0, column=1, sticky=(tk.N, tk.S))

    # Обработчик изменения языка
    def on_language_change(self, event=None):
        self.update_language()

    def update_language(self):
        self.root.title(self.get_text("title"))
        self.language_label.config(text=self.get_text("language_label"))
        self.url_label.config(text=self.get_text("url_label"))
        self.path_label.config(text=self.get_text("path_label"))
        self.browse_btn.config(text=self.get_text("browse"))
        self.quality_label.config(text=self.get_text("quality_label"))
        self.format_label.config(text=self.get_text("format_label"))
        self.download_btn.config(text=self.get_text("download"))
        self.filename_label.config(text=self.get_text("filename_label"))
        self.remember_checkbox.config(text=self.get_text("remember_path"))
        self.log_frame.config(text=self.get_text("log_label"))

    def browse_folder(self):
        folder = filedialog.askdirectory(initialdir=self.download_path.get())
        if folder:
            self.download_path.set(folder)

    def paste_clipboard(self, event):
        try:
            self.url_entry.insert(tk.INSERT, self.root.clipboard_get())
            self.fetch_video_title()  # Добавлено: сразу подтягивать имя видео
        except tk.TclError:
            pass
        return "break"

    def on_url_change(self, event=None):
        # Подтягивать имя видео при изменении URL (например, после вставки)
        url = self.url_var.get().strip()
        if url:
            self.fetch_video_title()
        else:
            self.filename_var.set("")  # Очищаем имя файла, если URL пустой

    def fetch_video_title(self, event=None):
        url = self.url_var.get().strip()
        if not url:
            return

        def worker():
            try:
                result = subprocess.run(["yt-dlp", "--dump-json", url], capture_output=True, text=True, check=True)
                video_info = json.loads(result.stdout)
                title = video_info.get("title", "video")
                self.filename_var.set(title)
            except Exception as e:
                self.log_message(f"⚠ {e}")
        threading.Thread(target=worker, daemon=True).start()

    def log_message(self, message):
        self.log_text.insert(tk.END, message + "\n")
        self.log_text.see(tk.END)
        self.root.update_idletasks()

    def check_dependencies(self):
        try:
            subprocess.run(["yt-dlp", "--version"], capture_output=True, check=True)
            self.log_message(self.get_text("ytdlp_found"))
        except:
            self.log_message(self.get_text("ytdlp_not_found"))
            self.install_ytdlp()

    def install_ytdlp(self):
        try:
            subprocess.run([sys.executable, "-m", "pip", "install", "yt-dlp"],
                           capture_output=True, check=True)
            self.log_message(self.get_text("ytdlp_installed"))
        except Exception as e:
            self.log_message(f"{self.get_text('ytdlp_install_error')}: {e}")
            messagebox.showerror(self.get_text("error"), self.get_text("ytdlp_manual_install"))

    def start_download(self):
        if not self.url_var.get().strip():
            messagebox.showwarning(self.get_text("warning"), self.get_text("enter_url"))
            return

        self.download_btn.config(state="disabled")
        self.progress.start()

        threading.Thread(target=self.download_video, daemon=True).start()

    def download_video(self):
        try:
            url = self.url_var.get().strip()
            output_path = self.download_path.get()
            quality = self.quality_var.get()
            format_type = self.format_var.get()
            filename = self.filename_var.get().strip() or "%(title)s"

            self.log_message(f"{self.get_text('starting_download')} {url}")

            cmd = ["yt-dlp"]

            # Указываем путь к ffmpeg
            ffmpeg_path = os.path.join(os.path.dirname(sys.argv[0]), "ffmpeg.exe")
            cmd.extend(["--ffmpeg-location", ffmpeg_path])

            # Имя файла
            output_template = os.path.join(output_path, filename + ".%(ext)s")
            cmd.extend(["-o", output_template])

            # Формат и качество
            if quality == "best":
                format_selector = "bestvideo+bestaudio/best"
            elif quality == "worst":
                format_selector = "worstvideo+worstaudio/worst"
            else:
                # Пример: "1080p" -> 1080
                height = ''.join(filter(str.isdigit, quality))
                format_selector = f"bestvideo[height<={height}]+bestaudio/best[height<={height}]"

            cmd.extend(["-f", format_selector])

            # Общие ключи
            cmd.extend([
                "--user-agent", "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
                "--geo-bypass",
                "--no-keep-video",
                "--remux-video", "mp4"
            ])

            cmd.append(url)

            process = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                    bufsize=1, encoding='utf-8')

            for line in process.stdout:
                self.log_message(line.strip())

            process.wait()

            if process.returncode == 0:
                self.log_message(self.get_text("download_success"))
                messagebox.showinfo(self.get_text("success"), self.get_text("download_complete"))
            else:
                self.log_message(self.get_text("download_failed"))
                messagebox.showerror(self.get_text("error"), self.get_text("download_error"))
        except Exception as e:
            self.log_message(f"{self.get_text('error')}: {str(e)}")
            messagebox.showerror(self.get_text("error"), str(e))
        finally:
            self.root.after(0, self.reset_ui)


    def reset_ui(self):
        self.progress.stop()
        self.download_btn.config(state="normal")

# Запуск
root = tk.Tk()
app = YouTubeDownloader(root)
root.mainloop()
