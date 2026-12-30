from __future__ import annotations

import threading
import tkinter as tk
import uuid
from collections.abc import Callable
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

from PIL import Image, ImageTk

from kalenderdings.core.renderer.video_frame import (
    extract_video_frame,
    find_ffmpeg_binary,
    probe_video_duration_sec,
)
from kalenderdings.gui.theme import PALETTE, apply_ultrachic_theme


class VideoFrameDialog(tk.Toplevel):
    """Öffnet ein Video, spult bildgenau über ffmpeg und übernimmt den gewählten Frame als Studio-Ebene."""

    def __init__(
        self,
        parent: tk.Misc,
        images_dir: Path,
        on_pick_frame: Callable[[Path, str], None],
    ) -> None:
        super().__init__(parent)
        self.title("🎬 Frame aus Video ziehen")
        self.geometry("760x580")
        self.minsize(640, 480)
        self.transient(parent)
        self.grab_set()
        apply_ultrachic_theme(self)

        self.images_dir = images_dir
        self.on_pick_frame = on_pick_frame
        self.ffmpeg_bin = find_ffmpeg_binary()
        self.video_path: Path | None = None
        self.duration_sec: float = 60.0
        self._preview_photo: ImageTk.PhotoImage | None = None
        self._last_preview_path: Path | None = None
        self._busy = False

        self.var_file = tk.StringVar(value="Noch kein Video gewählt…")
        self.var_time = tk.DoubleVar(value=0.0)
        self.var_time_lbl = tk.StringVar(value="00:00.00 / 00:00.00")
        self.var_status = tk.StringVar(
            value="ffmpeg gefunden – Video wählen." if self.ffmpeg_bin else "Hinweis: ffmpeg nicht im System-PATH gefunden."
        )

        self._build_ui()

    def _build_ui(self) -> None:
        top = ttk.Frame(self, padding=(12, 10, 12, 6))
        top.pack(fill=tk.X)
        ttk.Button(top, text="📂 Video öffnen…", style="Accent.TButton", command=self._choose_video).pack(
            side=tk.LEFT, padx=(0, 8)
        )
        ttk.Label(top, textvariable=self.var_file, foreground=PALETTE["fg_secondary"]).pack(
            side=tk.LEFT, fill=tk.X, expand=True
        )

        self.canvas = tk.Canvas(self, bg="#0b0f15", highlightthickness=1, highlightbackground=PALETTE["border"])
        self.canvas.pack(fill=tk.BOTH, expand=True, padx=12, pady=6)
        self.canvas.create_text(
            360, 190,
            text="Klicke oben auf '📂 Video öffnen…' (MP4, MOV, MKV, AVI, WebM).\n"
                 "Danach mit Schieberegler oder Schritt-Buttons den perfekten Moment wählen.",
            fill=PALETTE["fg_muted"], justify=tk.CENTER, font=("Segoe UI", 10),
        )

        ctrl = ttk.Frame(self, padding=(12, 4))
        ctrl.pack(fill=tk.X)
        self.scale_time = ttk.Scale(
            ctrl, from_=0.0, to=60.0, variable=self.var_time, command=self._on_slider_move
        )
        self.scale_time.pack(fill=tk.X, pady=(0, 6))
        self.scale_time.bind("<ButtonRelease-1>", lambda _e: self._load_preview())

        btn_row = ttk.Frame(ctrl)
        btn_row.pack(fill=tk.X)
        for lbl, delta in (("⏮ −5s", -5.0), ("◀ −1s", -1.0), ("◂ −1 Fr", -0.04), ("+1 Fr ▸", 0.04), ("+1s ▶", 1.0), ("+5s ⏭", 5.0)):
            ttk.Button(btn_row, text=lbl, style="Mini.TButton", command=lambda d=delta: self._step_time(d)).pack(
                side=tk.LEFT, padx=2
            )
        ttk.Label(btn_row, textvariable=self.var_time_lbl, foreground=PALETTE["teal_bright"]).pack(side=tk.RIGHT)

        bot = ttk.Frame(self, padding=(12, 8, 12, 12))
        bot.pack(fill=tk.X)
        ttk.Label(bot, textvariable=self.var_status, foreground=PALETTE["fg_secondary"]).pack(side=tk.LEFT)
        ttk.Button(bot, text="Schließen", command=self.destroy).pack(side=tk.RIGHT, padx=(6, 0))
        self.btn_take = ttk.Button(
            bot, text="✓ Frame als Ebene übernehmen", style="Coral.TButton", command=self._take_frame
        )
        self.btn_take.pack(side=tk.RIGHT)

    def _fmt_sec(self, sec: float) -> str:
        s = max(0.0, float(sec))
        m = int(s // 60)
        rem = s - m * 60
        return f"{m:02d}:{rem:05.2f}"

    def _choose_video(self) -> None:
        p = filedialog.askopenfilename(
            title="Video auswählen",
            filetypes=[("Videos", "*.mp4 *.mov *.mkv *.avi *.webm *.m4v"), ("Alle Dateien", "*.*")],
            parent=self,
        )
        if not p:
            return
        self.video_path = Path(p)
        self.var_file.set(self.video_path.name)
        self.duration_sec = probe_video_duration_sec(self.video_path, self.ffmpeg_bin)
        self.scale_time.configure(to=max(0.5, self.duration_sec))
        self.var_time.set(min(1.0, self.duration_sec * 0.1))
        self._update_time_label()
        self._load_preview()

    def _on_slider_move(self, _val: str) -> None:
        self._update_time_label()

    def _update_time_label(self) -> None:
        self.var_time_lbl.set(f"{self._fmt_sec(self.var_time.get())} / {self._fmt_sec(self.duration_sec)}")

    def _step_time(self, delta: float) -> None:
        if not self.video_path:
            return
        nxt = max(0.0, min(self.duration_sec, float(self.var_time.get()) + delta))
        self.var_time.set(nxt)
        self._update_time_label()
        self._load_preview()

    def _load_preview(self) -> None:
        if not self.video_path or self._busy:
            return
        self._busy = True
        ts = float(self.var_time.get())
        self.var_status.set(f"Lade Vorschau bei {self._fmt_sec(ts)}…")
        prev_out = self.images_dir / "video_preview_tmp.png"

        def worker() -> None:
            try:
                extract_video_frame(self.video_path, ts, prev_out, ffmpeg_bin=self.ffmpeg_bin, max_width=720)  # type: ignore[arg-type]
                self.after(0, lambda: self._show_preview(prev_out, None))
            except Exception as exc:
                err = str(exc)
                self.after(0, lambda: self._show_preview(None, err))

        threading.Thread(target=worker, daemon=True).start()

    def _show_preview(self, img_path: Path | None, error: str | None) -> None:
        self._busy = False
        if error:
            self.var_status.set("Fehler bei Vorschau.")
            messagebox.showwarning("Video-Frame", error, parent=self)
            return
        if img_path and img_path.exists():
            self._last_preview_path = img_path
            cw = max(self.canvas.winfo_width(), 640)
            ch = max(self.canvas.winfo_height(), 360)
            with Image.open(img_path) as im:
                disp = im.convert("RGB")
                disp.thumbnail((cw - 16, ch - 16), Image.Resampling.LANCZOS)
            self._preview_photo = ImageTk.PhotoImage(disp)
            self.canvas.delete("all")
            self.canvas.create_image(cw // 2, ch // 2, image=self._preview_photo)
            self.var_status.set(f"Bereit – Frame bei {self._fmt_sec(self.var_time.get())}")

    def _take_frame(self) -> None:
        if not self.video_path:
            messagebox.showinfo("Kein Video", "Bitte zuerst ein Video öffnen.", parent=self)
            return
        ts = float(self.var_time.get())
        out_path = self.images_dir / f"video_frame_{uuid.uuid4().hex[:8]}.png"
        self.btn_take.configure(state=tk.DISABLED)
        self.var_status.set("Extrahiere Frame in voller Auflösung…")

        def worker() -> None:
            try:
                extract_video_frame(self.video_path, ts, out_path, ffmpeg_bin=self.ffmpeg_bin, max_width=None)  # type: ignore[arg-type]
                self.after(0, lambda: self._finish_take(out_path, None))
            except Exception as exc:
                err = str(exc)
                self.after(0, lambda: self._finish_take(None, err))

        threading.Thread(target=worker, daemon=True).start()

    def _finish_take(self, out_path: Path | None, error: str | None) -> None:
        self.btn_take.configure(state=tk.NORMAL)
        if error:
            self.var_status.set("Extraktion fehlgeschlagen.")
            messagebox.showerror("Video-Frame Fehler", error, parent=self)
            return
        if out_path and out_path.exists():
            label = f"Frame {self._fmt_sec(self.var_time.get())}"
            self.on_pick_frame(out_path, label)
            self.destroy()
