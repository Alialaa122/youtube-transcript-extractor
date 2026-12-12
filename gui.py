"""Desktop GUI for the YouTube transcript extractor.

The window is a thin front end: it builds the same command-line arguments the
CLI uses and runs `extract.main()` in a background thread, streaming its output
to the log box. Extraction behaviour and output files are unchanged.
"""

from __future__ import annotations

import sys

if sys.platform == "win32":
    try:  # crisp text and correct screen metrics; must run before Tk starts
        import ctypes

        ctypes.windll.shcore.SetProcessDpiAwareness(2)
    except (AttributeError, OSError):
        pass

import io
import os
import queue
import re
import subprocess
import threading
import traceback
from pathlib import Path

try:
    import tkinter as tk
    from tkinter import filedialog, messagebox
except ImportError:  # pragma: no cover - Linux without python3-tk
    print(
        "Tkinter is required for the desktop app.\n"
        "On Debian/Ubuntu run: sudo apt install python3-tk",
        file=sys.stderr,
    )
    raise SystemExit(1)

try:
    import customtkinter as ctk
    from PIL import Image, ImageTk

    import extract
except ModuleNotFoundError as exc:
    _message = (
        f"A required package is missing: {exc.name}\n\n"
        "Install everything with:\n"
        "    python -m pip install -r requirements.txt\n\n"
        "or run install.bat (Windows) / ./install.sh (macOS and Linux) first."
    )
    print(_message, file=sys.stderr)
    try:
        _root = tk.Tk()
        _root.withdraw()
        messagebox.showerror("Cannot start the app", _message, parent=_root)
        _root.destroy()
    except Exception:  # noqa: BLE001 - no display available
        pass
    raise SystemExit(1) from exc

# ------------------------------------------------------------------ setup --

if getattr(sys, "frozen", False):  # PyInstaller build
    APP_DIR = Path(sys.executable).resolve().parent
    RESOURCE_DIR = Path(getattr(sys, "_MEIPASS", APP_DIR))
else:
    APP_DIR = Path(__file__).resolve().parent
    RESOURCE_DIR = APP_DIR

DEFAULT_OUTPUT = APP_DIR / "transcripts"
ICON_PNG = RESOURCE_DIR / "assets" / "icon.png"
APP_USER_MODEL_ID = "YouTubeTranscriptExtractor.Desktop"

# ---------------------------------------------------------------- palette --

BG = "#eef2f7"
CARD = "#ffffff"
BORDER = "#d7e0ea"
TEXT = "#0f172a"
MUTED = "#64748b"
SUBTLE = "#475569"
ACCENT = "#2563eb"
ACCENT_HOVER = "#1d4ed8"
HEADER_BG = "#0f172a"
HEADER_SUB = "#94a3b8"
LOG_BG = "#0b1220"
LOG_BORDER = "#1e293b"
LOG_TEXT = "#cbd5e1"
FIELD_BG = "#f8fafc"


def ui_family() -> str:
    if sys.platform == "win32":
        return "Segoe UI"
    if sys.platform == "darwin":
        return "SF Pro Text"
    return "DejaVu Sans"


def mono_family() -> str:
    if sys.platform == "win32":
        return "Consolas"
    if sys.platform == "darwin":
        return "Menlo"
    return "DejaVu Sans Mono"


def load_icon(size: int = 256) -> Image.Image | None:
    """Load the shipped icon asset, or return None if it is unavailable."""
    try:
        with Image.open(ICON_PNG) as source:
            return source.convert("RGBA").resize((size, size), Image.LANCZOS)
    except (OSError, ValueError):
        return None


def build_argv(
    *,
    urls,
    output,
    fmt,
    language,
    gap,
    proxy="",
    no_timestamps=False,
    overwrite=False,
    list_languages=False,
):
    """Translate GUI fields into the exact argv the CLI accepts."""
    argv = [
        "-o",
        str(Path(output).expanduser()),
        "-f",
        fmt,
        "-l",
        language or "en",
        "--gap",
        str(gap),
    ]
    if proxy:
        argv += ["--proxy", proxy]
    if no_timestamps:
        argv.append("--no-timestamps")
    if overwrite:
        argv.append("--overwrite")
    if list_languages:
        argv.append("--list-languages")
    return argv + list(urls)


class QueueWriter(io.TextIOBase):
    """Collect printed lines from the worker thread into a queue."""

    def __init__(self, sink: queue.Queue):
        super().__init__()
        self._sink = sink
        self._buffer = ""

    def writable(self) -> bool:
        return True

    def write(self, text) -> int:
        if not isinstance(text, str):
            text = str(text)
        self._buffer += text
        while "\n" in self._buffer:
            line, self._buffer = self._buffer.split("\n", 1)
            self._sink.put(("line", line))
        return len(text)

    def flush(self) -> None:
        if self._buffer:
            self._sink.put(("line", self._buffer))
            self._buffer = ""


class App(ctk.CTk):
    STATUS_COLORS = {"working": ACCENT, "success": "#15803d", "error": "#b91c1c"}

    def __init__(self):
        ctk.set_appearance_mode("light")
        super().__init__(fg_color=BG)
        self.title("YouTube Transcript Extractor")
        self.minsize(820, 640)

        self._queue: queue.Queue = queue.Queue()
        self._busy = False

        self.out_var = tk.StringVar(value=str(DEFAULT_OUTPUT))
        self.format_var = tk.StringVar(value="both")
        self.lang_var = tk.StringVar(value="en")
        self.gap_var = tk.StringVar(value="2.0")
        self.proxy_var = tk.StringVar(value="")
        self.no_ts_var = tk.BooleanVar(value=False)
        self.overwrite_var = tk.BooleanVar(value=False)
        self.status_var = tk.StringVar(value="Ready")

        self._icon = load_icon(256)
        self._icon_photo = (
            ImageTk.PhotoImage(self._icon) if self._icon is not None else None
        )
        if self._icon_photo is not None:
            try:
                self.iconphoto(True, self._icon_photo)
            except tk.TclError:
                pass

        self._make_fonts()
        self._build_ui()
        self._place_window()
        self.bind("<Control-Return>", lambda _event: self._on_extract())

    # --------------------------------------------------------------- setup --

    def _make_fonts(self) -> None:
        family = ui_family()
        mono = mono_family()
        self.f_title = ctk.CTkFont(family=family, size=19, weight="bold")
        self.f_subtitle = ctk.CTkFont(family=family, size=11)
        self.f_section = ctk.CTkFont(family=family, size=10, weight="bold")
        self.f_body = ctk.CTkFont(family=family, size=11)
        self.f_small = ctk.CTkFont(family=family, size=10)
        self.f_button = ctk.CTkFont(family=family, size=12, weight="bold")
        self.f_button_alt = ctk.CTkFont(family=family, size=11)
        self.f_mono = ctk.CTkFont(family=mono, size=12)
        self.f_log = ctk.CTkFont(family=mono, size=11)

    def _place_window(self) -> None:
        """Size the window to its content and centre it, capped to the screen."""
        self.update_idletasks()
        scale = self._get_window_scaling()
        screen_width = self.winfo_screenwidth() / scale
        screen_height = self.winfo_screenheight() / scale
        width = max(920, self.winfo_reqwidth() / scale)
        height = max(760, self.winfo_reqheight() / scale)
        width = min(width, screen_width - 40)
        height = min(height, screen_height - 80)
        x = max(0, (screen_width - width) // 2)
        y = max(0, (screen_height - height) // 2 - 20)
        self.geometry(f"{int(width)}x{int(height)}+{int(x)}+{int(y)}")

    def _build_ui(self) -> None:
        self.columnconfigure(0, weight=1)
        self.rowconfigure(1, weight=1)

        header = ctk.CTkFrame(self, fg_color=HEADER_BG, corner_radius=0)
        header.grid(row=0, column=0, sticky="ew")

        inner = ctk.CTkFrame(header, fg_color="transparent")
        inner.pack(fill="x", padx=24, pady=12)

        if self._icon is not None:
            logo = ctk.CTkLabel(
                inner,
                text="",
                image=ctk.CTkImage(self._icon, size=(38, 38)),
            )
            logo.pack(side="left")

        titles = ctk.CTkFrame(inner, fg_color="transparent")
        titles.pack(side="left", padx=(14 if self._icon is not None else 0, 0))
        ctk.CTkLabel(
            titles,
            text="YouTube Transcript Extractor",
            font=self.f_title,
            text_color="#ffffff",
        ).pack(anchor="w")
        ctk.CTkLabel(
            titles,
            text="Download captions as Markdown and plain text",
            font=self.f_subtitle,
            text_color=HEADER_SUB,
        ).pack(anchor="w", pady=(2, 0))

        ctk.CTkFrame(header, fg_color=ACCENT, height=3, corner_radius=0).pack(
            fill="x"
        )

        body = ctk.CTkFrame(self, fg_color="transparent")
        body.grid(row=1, column=0, sticky="nsew", padx=16, pady=(12, 10))
        body.columnconfigure(0, weight=1)
        body.rowconfigure(3, weight=1)

        self._build_videos_card(body)
        self._build_options_card(body)
        self._build_actions(body)
        self._build_log_card(body)
        self._build_footer(body)

    def _card(self, parent) -> ctk.CTkFrame:
        return ctk.CTkFrame(
            parent,
            fg_color=CARD,
            corner_radius=14,
            border_width=1,
            border_color=BORDER,
        )

    def _build_videos_card(self, parent) -> None:
        card = self._card(parent)
        card.grid(row=0, column=0, sticky="ew")
        card.columnconfigure(0, weight=1)

        head = ctk.CTkFrame(card, fg_color="transparent")
        head.grid(row=0, column=0, sticky="ew", padx=16, pady=(11, 0))
        head.columnconfigure(0, weight=1)
        ctk.CTkLabel(
            head, text="VIDEOS", font=self.f_section, text_color=MUTED
        ).grid(row=0, column=0, sticky="w")
        ctk.CTkLabel(
            head,
            text="one URL per line, or separated by commas",
            font=self.f_small,
            text_color=MUTED,
        ).grid(row=0, column=1, sticky="e")

        self.urls_text = ctk.CTkTextbox(
            card,
            height=74,
            corner_radius=10,
            border_width=1,
            border_color=BORDER,
            fg_color=FIELD_BG,
            text_color=TEXT,
            font=self.f_mono,
            wrap="word",
        )
        self.urls_text.grid(row=1, column=0, sticky="ew", padx=16, pady=(7, 0))

        ctk.CTkLabel(
            card,
            text="Accepts watch, youtu.be, shorts, embed, live links, or bare video IDs.",
            font=self.f_small,
            text_color=MUTED,
        ).grid(row=2, column=0, sticky="w", padx=16, pady=(6, 10))

    def _build_options_card(self, parent) -> None:
        card = self._card(parent)
        card.grid(row=1, column=0, sticky="ew", pady=(9, 0))
        card.columnconfigure(0, weight=0)
        card.columnconfigure(1, weight=1)
        card.columnconfigure(2, weight=0)
        card.columnconfigure(3, weight=1)

        ctk.CTkLabel(
            card, text="OPTIONS", font=self.f_section, text_color=MUTED
        ).grid(row=0, column=0, columnspan=4, sticky="w", padx=16, pady=(11, 0))

        label = dict(font=self.f_body, text_color=TEXT, anchor="w")
        entry = dict(
            height=32,
            corner_radius=9,
            border_width=1,
            border_color=BORDER,
            fg_color=FIELD_BG,
            text_color=TEXT,
            font=self.f_body,
        )

        ctk.CTkLabel(card, text="Output folder", **label).grid(
            row=1, column=0, sticky="w", padx=(16, 0), pady=(9, 0)
        )
        ctk.CTkEntry(card, textvariable=self.out_var, **entry).grid(
            row=1, column=1, columnspan=2, sticky="ew", padx=(10, 10), pady=(9, 0)
        )
        ctk.CTkButton(
            card,
            text="Browse…",
            width=88,
            height=32,
            corner_radius=9,
            fg_color=CARD,
            hover_color="#f1f5f9",
            border_width=1,
            border_color=BORDER,
            text_color=TEXT,
            font=self.f_button_alt,
            command=self._browse_output,
        ).grid(row=1, column=3, sticky="e", padx=(0, 16), pady=(9, 0))

        ctk.CTkLabel(card, text="Format", **label).grid(
            row=2, column=0, sticky="w", padx=(16, 0), pady=(8, 0)
        )
        ctk.CTkOptionMenu(
            card,
            values=["both", "md", "txt"],
            variable=self.format_var,
            width=120,
            height=32,
            corner_radius=9,
            fg_color=FIELD_BG,
            button_color=ACCENT,
            button_hover_color=ACCENT_HOVER,
            text_color=TEXT,
            font=self.f_body,
            dropdown_fg_color=CARD,
            dropdown_hover_color="#e2e8f0",
            dropdown_text_color=TEXT,
            dropdown_font=self.f_body,
            dynamic_resizing=False,
        ).grid(row=2, column=1, sticky="w", padx=(10, 10), pady=(8, 0))

        ctk.CTkLabel(card, text="Language codes", **label).grid(
            row=2, column=2, sticky="w", pady=(8, 0)
        )
        ctk.CTkEntry(card, textvariable=self.lang_var, **entry).grid(
            row=2, column=3, sticky="ew", padx=(10, 16), pady=(8, 0)
        )

        ctk.CTkLabel(card, text="Paragraph gap (seconds)", **label).grid(
            row=3, column=0, sticky="w", padx=(16, 0), pady=(8, 0)
        )
        ctk.CTkEntry(card, textvariable=self.gap_var, width=110, **entry).grid(
            row=3, column=1, sticky="w", padx=(10, 10), pady=(8, 0)
        )

        ctk.CTkLabel(card, text="Proxy (optional)", **label).grid(
            row=3, column=2, sticky="w", pady=(8, 0)
        )
        ctk.CTkEntry(card, textvariable=self.proxy_var, **entry).grid(
            row=3, column=3, sticky="ew", padx=(10, 16), pady=(8, 0)
        )

        checks = ctk.CTkFrame(card, fg_color="transparent")
        checks.grid(row=4, column=0, columnspan=4, sticky="w", padx=16, pady=(10, 12))
        ctk.CTkCheckBox(
            checks,
            text="Skip timestamps",
            variable=self.no_ts_var,
            font=self.f_body,
            text_color=TEXT,
            fg_color=ACCENT,
            hover_color=ACCENT_HOVER,
            border_color="#c3cfdd",
            corner_radius=5,
            checkbox_width=20,
            checkbox_height=20,
        ).pack(side="left")
        ctk.CTkCheckBox(
            checks,
            text="Overwrite existing files",
            variable=self.overwrite_var,
            font=self.f_body,
            text_color=TEXT,
            fg_color=ACCENT,
            hover_color=ACCENT_HOVER,
            border_color="#c3cfdd",
            corner_radius=5,
            checkbox_width=20,
            checkbox_height=20,
        ).pack(side="left", padx=(22, 0))

    def _build_actions(self, parent) -> None:
        actions = ctk.CTkFrame(parent, fg_color="transparent")
        actions.grid(row=2, column=0, sticky="ew", pady=(9, 0))

        self.extract_btn = ctk.CTkButton(
            actions,
            text="Extract transcripts",
            height=38,
            corner_radius=10,
            fg_color=ACCENT,
            hover_color=ACCENT_HOVER,
            font=self.f_button,
            command=self._on_extract,
        )
        self.extract_btn.pack(side="left")

        self.list_btn = ctk.CTkButton(
            actions,
            text="List languages",
            height=38,
            corner_radius=10,
            fg_color=CARD,
            hover_color="#f1f5f9",
            border_width=1,
            border_color=BORDER,
            text_color=TEXT,
            font=self.f_button_alt,
            command=self._on_list_languages,
        )
        self.list_btn.pack(side="left", padx=(8, 0))

        ctk.CTkButton(
            actions,
            text="Open output folder",
            height=38,
            corner_radius=10,
            fg_color=CARD,
            hover_color="#f1f5f9",
            border_width=1,
            border_color=BORDER,
            text_color=TEXT,
            font=self.f_button_alt,
            command=self._open_output,
        ).pack(side="left", padx=(8, 0))

        ctk.CTkLabel(
            actions, text="Ctrl+Enter to extract", font=self.f_small, text_color=SUBTLE
        ).pack(side="right")

    def _build_log_card(self, parent) -> None:
        card = ctk.CTkFrame(
            parent,
            fg_color=LOG_BG,
            corner_radius=14,
            border_width=1,
            border_color=LOG_BORDER,
        )
        card.grid(row=3, column=0, sticky="nsew", pady=(9, 0))
        card.columnconfigure(0, weight=1)
        card.rowconfigure(1, weight=1)

        head = ctk.CTkFrame(card, fg_color="transparent")
        head.grid(row=0, column=0, sticky="ew", padx=16, pady=(7, 0))
        head.columnconfigure(0, weight=1)
        ctk.CTkLabel(
            head, text="LOG", font=self.f_section, text_color="#94a3b8"
        ).grid(row=0, column=0, sticky="w")
        ctk.CTkButton(
            head,
            text="Clear log",
            width=72,
            height=26,
            corner_radius=7,
            fg_color="transparent",
            hover_color="#1e293b",
            text_color="#94a3b8",
            font=self.f_small,
            command=self._clear_log,
        ).grid(row=0, column=1, sticky="e")

        self.log = ctk.CTkTextbox(
            card,
            height=86,
            corner_radius=10,
            border_width=0,
            fg_color=LOG_BG,
            text_color=LOG_TEXT,
            font=self.f_log,
            scrollbar_button_color=LOG_BORDER,
            scrollbar_button_hover_color="#334155",
            wrap="word",
        )
        self.log.grid(row=1, column=0, sticky="nsew", padx=12, pady=(3, 10))
        self.log.tag_config("error", foreground="#f87171")
        self.log.tag_config("saved", foreground="#4ade80")
        self.log.tag_config("note", foreground="#fbbf24")
        self.log.tag_config("job", foreground="#60a5fa")
        self.log.tag_config("command", foreground="#7c8ba1")

        self._append(
            "Ready. Paste YouTube URLs above, then press Extract transcripts "
            "(Ctrl+Enter).\n",
            "command",
        )

    def _build_footer(self, parent) -> None:
        footer = ctk.CTkFrame(parent, fg_color="transparent")
        footer.grid(row=4, column=0, sticky="ew", pady=(8, 0))
        footer.columnconfigure(0, weight=1)

        self.status_label = ctk.CTkLabel(
            footer,
            textvariable=self.status_var,
            font=self.f_small,
            text_color=SUBTLE,
        )
        self.status_label.grid(row=0, column=0, sticky="w")
        ctk.CTkLabel(
            footer,
            text="captions only · no API key",
            font=self.f_small,
            text_color=SUBTLE,
        ).grid(row=0, column=1, sticky="e")

    # -------------------------------------------------------------- actions --

    def _urls(self) -> list[str]:
        raw = self.urls_text.get("1.0", "end")
        return [part for part in re.split(r"[\s,]+", raw.strip()) if part]

    def _collect_argv(self, list_only: bool = False):
        urls = self._urls()
        if not urls:
            messagebox.showwarning(
                "No URLs",
                "Paste at least one YouTube URL or video ID.",
                parent=self,
            )
            return None

        gap = self.gap_var.get().strip()
        try:
            float(gap)
        except ValueError:
            messagebox.showwarning(
                "Invalid gap",
                "Paragraph gap must be a number of seconds.",
                parent=self,
            )
            return None

        output = self.out_var.get().strip() or str(DEFAULT_OUTPUT)
        return build_argv(
            urls=urls,
            output=output,
            fmt=self.format_var.get(),
            language=self.lang_var.get().strip(),
            gap=gap,
            proxy=self.proxy_var.get().strip(),
            no_timestamps=self.no_ts_var.get(),
            overwrite=self.overwrite_var.get(),
            list_languages=list_only,
        )

    def _on_extract(self) -> None:
        argv = self._collect_argv()
        if argv is not None:
            self._start_job(argv)

    def _on_list_languages(self) -> None:
        argv = self._collect_argv(list_only=True)
        if argv is not None:
            self._start_job(argv)

    def _start_job(self, argv: list[str]) -> None:
        if self._busy:
            return
        self._set_busy(True)
        self._set_status("Working…", "working")
        self._append("> extract.py " + " ".join(argv) + "\n", "command")
        threading.Thread(target=self._run_cli, args=(argv,), daemon=True).start()
        self.after(100, self._drain)

    def _run_cli(self, argv: list[str]) -> None:
        writer = QueueWriter(self._queue)
        old_stdout, old_stderr = sys.stdout, sys.stderr
        try:
            sys.stdout = writer
            sys.stderr = writer
            code = extract.main(argv)
        except SystemExit as exc:
            code = exc.code if isinstance(exc.code, int) else 1
        except Exception:  # noqa: BLE001 - surfaced in the log
            writer.write(traceback.format_exc())
            code = 1
        finally:
            writer.flush()
            sys.stdout, sys.stderr = old_stdout, old_stderr
            self._queue.put(("done", int(code or 0)))

    def _drain(self) -> None:
        finished = None
        while True:
            try:
                kind, payload = self._queue.get_nowait()
            except queue.Empty:
                break
            if kind == "line":
                self._append(payload + "\n", self._tag_for(payload))
            elif kind == "done":
                finished = payload

        if finished is not None:
            self._set_busy(False)
            if finished == 0:
                self._set_status("Finished successfully", "success")
            else:
                self._set_status(
                    f"Finished with errors (exit code {finished})", "error"
                )
            return

        if self._busy:
            self.after(100, self._drain)

    def _set_busy(self, busy: bool) -> None:
        self._busy = busy
        state = "disabled" if busy else "normal"
        self.extract_btn.configure(state=state)
        self.list_btn.configure(state=state)
        self.configure(cursor="watch" if busy else "")

    def _set_status(self, text: str, kind: str | None = None) -> None:
        self.status_var.set(text)
        self.status_label.configure(
            text_color=self.STATUS_COLORS.get(kind, SUBTLE)
        )

    def _browse_output(self) -> None:
        current = Path(self.out_var.get().strip() or DEFAULT_OUTPUT).expanduser()
        chosen = filedialog.askdirectory(
            title="Choose output folder",
            initialdir=str(current if current.exists() else APP_DIR),
            parent=self,
        )
        if chosen:
            self.out_var.set(chosen)

    def _open_output(self) -> None:
        path = Path(self.out_var.get().strip() or str(DEFAULT_OUTPUT)).expanduser()
        path.mkdir(parents=True, exist_ok=True)
        try:
            if sys.platform == "win32":
                os.startfile(path)
            elif sys.platform == "darwin":
                subprocess.Popen(["open", str(path)])
            else:
                subprocess.Popen(["xdg-open", str(path)])
        except OSError as exc:
            messagebox.showerror("Cannot open folder", str(exc), parent=self)

    def _clear_log(self) -> None:
        self.log.configure(state="normal")
        self.log.delete("1.0", "end")
        self.log.configure(state="disabled")

    # ---------------------------------------------------------------- helpers --

    def _append(self, text: str, tag: str | None = None) -> None:
        self.log.configure(state="normal")
        self.log.insert("end", text, tag or ())
        self.log.see("end")
        self.log.configure(state="disabled")

    @staticmethod
    def _tag_for(line: str) -> str | None:
        stripped = line.strip()
        if stripped.startswith("error:"):
            return "error"
        if stripped.startswith("saved:"):
            return "saved"
        if stripped.startswith("note:"):
            return "note"
        if stripped.startswith("["):
            return "job"
        return None


def main() -> None:
    if sys.platform == "win32":
        try:
            import ctypes

            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(
                APP_USER_MODEL_ID
            )
        except (AttributeError, OSError):
            pass
    App().mainloop()


if __name__ == "__main__":
    main()
