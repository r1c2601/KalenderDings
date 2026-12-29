from __future__ import annotations

import tkinter as tk
from collections.abc import Callable
from pathlib import Path
from tkinter import ttk

from PIL import Image, ImageTk

from kalenderdings.core.renderer.layer_engine import CROP_RATIOS
from kalenderdings.gui.theme import PALETTE, apply_ultrachic_theme


class CropDialog(tk.Toplevel):
    """Interaktives Zuschneiden mit Aufzieh-Rahmen & Seitenverhältnis-Presets."""

    def __init__(
        self,
        parent: tk.Misc,
        image_path: Path,
        current_box: tuple[float, float, float, float],
        on_apply: Callable[[tuple[float, float, float, float]], None],
    ) -> None:
        super().__init__(parent)
        self.title("Foto zuschneiden")
        self.geometry("760x580")
        self.transient(parent)
        self.grab_set()
        apply_ultrachic_theme(self)

        self.on_apply = on_apply
        self.box = list(current_box)
        self._drag_start: tuple[float, float] | None = None

        with Image.open(image_path) as im:
            self.orig = im.convert("RGB")
        self._disp_im = self.orig.copy()
        self._disp_im.thumbnail((680, 440))
        self._photo = ImageTk.PhotoImage(self._disp_im)
        self.img_w, self.img_h = self._disp_im.size

        top = ttk.Frame(self, padding=(12, 8))
        top.pack(fill=tk.X)
        ttk.Label(top, text="Seitenverhältnis:").pack(side=tk.LEFT)
        self.var_ratio = tk.StringVar(value="Frei")
        cmb = ttk.Combobox(
            top, textvariable=self.var_ratio, values=list(CROP_RATIOS.keys()), state="readonly", width=16
        )
        cmb.pack(side=tk.LEFT, padx=8)
        cmb.bind("<<ComboboxSelected>>", self._apply_ratio_preset)
        ttk.Button(top, text="Zurücksetzen (Vollbild)", command=self._reset).pack(side=tk.LEFT, padx=4)

        self.canvas = tk.Canvas(
            self,
            width=self.img_w,
            height=self.img_h,
            bg="#0b0f15",
            highlightthickness=1,
            highlightbackground=PALETTE["border"],
        )
        self.canvas.pack(expand=True, pady=8)
        self.canvas.bind("<ButtonPress-1>", self._on_press)
        self.canvas.bind("<B1-Motion>", self._on_drag)

        bot = ttk.Frame(self, padding=(12, 8))
        bot.pack(fill=tk.X)
        ttk.Label(
            bot, text="Mit gedrückter Maustaste Ausschnitt aufziehen.", foreground=PALETTE["fg_secondary"]
        ).pack(side=tk.LEFT)
        ttk.Button(bot, text="Abbrechen", command=self.destroy).pack(side=tk.RIGHT, padx=(6, 0))
        ttk.Button(bot, text="Zuschnitt übernehmen", style="Accent.TButton", command=self._confirm).pack(
            side=tk.RIGHT
        )

        self._redraw()

    def _apply_ratio_preset(self, _e=None) -> None:
        ratio = CROP_RATIOS.get(self.var_ratio.get())
        if ratio is None:
            return
        img_ratio = self.orig.width / max(float(self.orig.height), 1.0)
        if img_ratio > ratio:
            new_w = ratio / img_ratio
            pad = (1.0 - new_w) / 2.0
            self.box = [pad, 0.0, 1.0 - pad, 1.0]
        else:
            new_h = img_ratio / ratio
            pad = (1.0 - new_h) / 2.0
            self.box = [0.0, pad, 1.0, 1.0 - pad]
        self._redraw()

    def _reset(self) -> None:
        self.box = [0.0, 0.0, 1.0, 1.0]
        self.var_ratio.set("Frei")
        self._redraw()

    def _on_press(self, event: tk.Event) -> None:
        self._drag_start = (
            max(0.0, min(1.0, event.x / max(self.img_w, 1))),
            max(0.0, min(1.0, event.y / max(self.img_h, 1))),
        )

    def _on_drag(self, event: tk.Event) -> None:
        if not self._drag_start:
            return
        x0, y0 = self._drag_start
        x1 = max(0.0, min(1.0, event.x / max(self.img_w, 1)))
        y1 = max(0.0, min(1.0, event.y / max(self.img_h, 1)))
        l, r = sorted((x0, x1))
        t, b = sorted((y0, y1))
        if r - l >= 0.05 and b - t >= 0.05:
            self.box = [l, t, r, b]
            self._redraw()

    def _redraw(self) -> None:
        self.canvas.delete("all")
        self.canvas.create_image(0, 0, anchor=tk.NW, image=self._photo)
        l, t, r, b = self.box
        self.canvas.create_rectangle(
            l * self.img_w,
            t * self.img_h,
            r * self.img_w,
            b * self.img_h,
            outline=PALETTE["teal_bright"],
            width=2,
            dash=(5, 3),
        )

    def _confirm(self) -> None:
        self.on_apply((self.box[0], self.box[1], self.box[2], self.box[3]))
        self.destroy()
