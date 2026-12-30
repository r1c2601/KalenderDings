from __future__ import annotations

import tkinter as tk
import webbrowser
from pathlib import Path

from PIL import Image, ImageTk

from kalenderdings.core.paths import resource_path
from kalenderdings.gui.theme import PALETTE


def find_asset(filename: str) -> Path | None:
    for candidate in (
        resource_path(f"assets/{filename}"),
        resource_path(filename),
        Path.cwd() / filename,
    ):
        if candidate.exists():
            return candidate
    return None


def apply_window_icon(window: tk.Misc) -> None:
    """Setzt kalenderdings.ico (Titelleiste/Taskleiste) und optional PNG-Fallback."""
    ico = find_asset("kalenderdings.ico")
    if ico is not None:
        try:
            window.iconbitmap(default=str(ico))  # type: ignore[attr-defined]
        except Exception:
            pass
    png = find_asset("kalenderdings_button.png") or find_asset("kalenderpiep.png")
    if png is not None:
        try:
            im = Image.open(png).convert("RGBA")
            im.thumbnail((64, 64), Image.Resampling.LANCZOS)
            photo = ImageTk.PhotoImage(im)
            window._window_icon_ref = photo  # type: ignore[attr-defined]
            window.iconphoto(True, photo)  # type: ignore[attr-defined]
        except Exception:
            pass


def show_splash_screen(
    parent: tk.Tk,
    version: str,
    duration_ms: int = 3000,
    repo_url: str = "https://github.com/",
) -> None:
    """Zeigt beim Start ein 3-Sekunden-Splash-Popup mit dem transparenten Vögelchen-Maskottchen."""
    parent.withdraw()
    splash = tk.Toplevel(parent)
    splash.overrideredirect(True)
    splash.attributes("-topmost", True)
    splash.configure(bg=PALETTE["bg_card"], highlightthickness=2, highlightbackground=PALETTE["teal"])

    w, h = 420, 410
    sw = splash.winfo_screenwidth()
    sh = splash.winfo_screenheight()
    splash.geometry(f"{w}x{h}+{(sw - w) // 2}+{(sh - h) // 2}")

    box = tk.Frame(splash, bg=PALETTE["bg_card"], padx=22, pady=18)
    box.pack(fill=tk.BOTH, expand=True)

    tk.Label(
        box,
        text=f"KalenderDings  v{version}",
        font=("Segoe UI", 16, "bold"),
        fg=PALETTE["teal_bright"],
        bg=PALETTE["bg_card"],
    ).pack(pady=(0, 8))

    mascot_path = find_asset("kalenderpiep.png") or find_asset("kalenderdings_button.png")
    splash._mascot_img = None  # type: ignore[attr-defined]
    if mascot_path is not None:
        try:
            im = Image.open(mascot_path).convert("RGBA")
            im.thumbnail((220, 220), Image.Resampling.LANCZOS)
            splash._mascot_img = ImageTk.PhotoImage(im)  # type: ignore[attr-defined]
            tk.Label(box, image=splash._mascot_img, bg=PALETTE["bg_card"]).pack(pady=(4, 10))
        except Exception:
            pass

    tk.Label(
        box,
        text="A4–A0 Kalendergenerator & Photoshop-Style Studio",
        font=("Segoe UI", 9),
        fg=PALETTE["fg_secondary"],
        bg=PALETTE["bg_card"],
    ).pack(pady=(0, 8))

    link = tk.Label(
        box,
        text="→ Zu den *Dings-Repositories auf GitHub",
        font=("Segoe UI", 9, "underline"),
        fg=PALETTE["coral_hover"],
        bg=PALETTE["bg_card"],
        cursor="hand2",
    )
    link.pack(pady=(0, 6))
    link.bind("<Button-1>", lambda _e: webbrowser.open(repo_url))

    tk.Label(
        box,
        text="Klicken zum Überspringen • Startet automatisch…",
        font=("Segoe UI", 8),
        fg=PALETTE["fg_muted"],
        bg=PALETTE["bg_card"],
    ).pack(side=tk.BOTTOM)

    def close_splash(_e=None) -> None:
        if splash.winfo_exists():
            splash.destroy()
        parent.deiconify()
        apply_window_icon(parent)
        parent.lift()
        parent.focus_force()

    splash.bind("<Button-1>", close_splash)
    splash.after(duration_ms, close_splash)
