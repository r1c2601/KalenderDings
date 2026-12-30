from __future__ import annotations

import tkinter as tk
from collections.abc import Callable
from tkinter import ttk

from kalenderdings.gui.theme import PALETTE


class _ToolTip:
    def __init__(self, widget: tk.Widget, text: str) -> None:
        self.widget = widget
        self.text = text
        self._tip: tk.Toplevel | None = None
        widget.bind("<Enter>", self._show, add="+")
        widget.bind("<Leave>", self._hide, add="+")

    def _show(self, _e=None) -> None:
        if self._tip is not None:
            return
        x = self.widget.winfo_rootx() + self.widget.winfo_width() + 6
        y = self.widget.winfo_rooty() + 4
        self._tip = tk.Toplevel(self.widget)
        self._tip.overrideredirect(True)
        self._tip.attributes("-topmost", True)
        self._tip.geometry(f"+{x}+{y}")
        tk.Label(
            self._tip,
            text=self.text,
            bg="#1e293b",
            fg="#f0f6fc",
            relief=tk.SOLID,
            borderwidth=1,
            padx=8,
            pady=4,
            font=("Segoe UI", 8),
        ).pack()

    def _hide(self, _e=None) -> None:
        if self._tip is not None:
            self._tip.destroy()
            self._tip = None


class PSToolbar(tk.Frame):
    """Kompakte vertikale Photoshop-Toolbar links (66px) mit kleineren, beschrifteten Tasten & Farbfeldern."""

    TOOLS: list[tuple[str, str, str, str]] = [
        ("select", "↖", "Schieben", "Verschieben / Auswählen (V) • Strg = Fein • Alt = kein Snap • Klick ins Leere = Abwählen"),
        ("select_rect", "▭", "Rechteck", "Rechteck-Auswahl (M) • Entf = Ausblenden • Nur Ausw. = Freistellen"),
        ("select_ellipse", "◯", "Ellipse", "Ellipsen-Auswahl (U) • Entf = Ausblenden • Nur Ausw. = Freistellen"),
        ("select_lasso", "〰", "Lasso", "Freihand-Lasso-Auswahl (L)"),
        ("add_photo", "🖼", "Foto", "Fotos platzieren / hinzufügen (O)"),
        ("add_empty", "⬜", "Leere", "Leere / Rahmen-Ebene hinzufügen (N)"),
        ("brush", "🖌", "Pinsel", "Pinsel – Malen oder Maske ein-/ausblenden (B)"),
        ("eraser", "🧽", "Radier", "Radiergummi – Zerstörungsfrei auf Maske ausblenden (E)"),
        ("clone", "🩹", "Stempel", "Kopierstempel (S) • Alt+Klick = Quelle setzen • Ziehen = Stempeln"),
        ("crop", "✂", "Schnitt", "Foto zuschneiden (C)"),
        ("wand", "🪄", "Stab", "Zauberstab-Freistellen – Klick ins Bild (W)"),
        ("auto_cutout", "✨", "Auto", "Auto-Freistellen (A)"),
        ("text", "T", "Text", "Text-Ebene hinzufügen (T)"),
        ("pipette_bg", "🧪", "Pipette", "Pipette – Farbe aufnehmen (I)"),
        ("reset_cutout", "↺", "Reset", "Aktive Ebene auf Original zurücksetzen"),
    ]

    def __init__(
        self,
        parent: tk.Misc,
        on_tool_action: Callable[[str], None],
        on_pick_fg_color: Callable[[], None],
        on_pick_bg_color: Callable[[], None],
    ) -> None:
        super().__init__(
            parent,
            width=66,
            bg=PALETTE["bg_sidebar"],
            highlightbackground=PALETTE["border"],
            highlightthickness=1,
        )
        self.pack_propagate(False)
        self.on_tool_action = on_tool_action
        self.buttons: dict[str, tk.Button] = {}
        self.active_tool = "select"

        tk.Label(self, text="•••", bg=PALETTE["bg_sidebar"], fg=PALETTE["fg_muted"], font=("Segoe UI", 6)).pack(
            pady=(3, 2)
        )

        for key, icon, short_lbl, tip in self.TOOLS:
            btn = tk.Button(
                self,
                text=f"{icon}\n{short_lbl}",
                font=("Segoe UI", 8),
                bg=PALETTE["bg_sidebar"],
                fg=PALETTE["fg_primary"],
                activebackground=PALETTE["bg_hover"],
                activeforeground=PALETTE["teal_bright"],
                relief=tk.FLAT,
                bd=0,
                pady=1,
                cursor="hand2",
                command=lambda k=key: self.on_tool_action(k),
            )
            btn.pack(pady=1, padx=4, fill=tk.X)
            _ToolTip(btn, tip)
            self.buttons[key] = btn

        spacer = tk.Frame(self, bg=PALETTE["bg_sidebar"])
        spacer.pack(fill=tk.BOTH, expand=True)

        ttk.Separator(self, orient=tk.HORIZONTAL).pack(fill=tk.X, padx=6, pady=5)

        swatch_box = tk.Frame(self, bg=PALETTE["bg_sidebar"], width=44, height=44)
        swatch_box.pack(pady=(2, 8))
        swatch_box.pack_propagate(False)

        self.bg_swatch = tk.Canvas(
            swatch_box,
            width=22,
            height=22,
            bg="#161e2a",
            highlightthickness=1,
            highlightbackground="#94a3b8",
            cursor="hand2",
        )
        self.bg_swatch.place(x=18, y=18)
        self.bg_swatch.bind("<Button-1>", lambda _e: on_pick_bg_color())
        _ToolTip(self.bg_swatch, "Hintergrundfarbe wählen")

        self.fg_swatch = tk.Canvas(
            swatch_box,
            width=22,
            height=22,
            bg="#ffffff",
            highlightthickness=1,
            highlightbackground="#00d2b4",
            cursor="hand2",
        )
        self.fg_swatch.place(x=4, y=4)
        self.fg_swatch.bind("<Button-1>", lambda _e: on_pick_fg_color())
        _ToolTip(self.fg_swatch, "Rahmen- / Textfarbe der aktiven Ebene wählen")

        self.set_active_tool("select")

    def set_active_tool(self, tool_key: str) -> None:
        self.active_tool = tool_key
        for k, btn in self.buttons.items():
            if k == tool_key:
                btn.configure(bg="#143336", fg=PALETTE["teal_bright"])
            else:
                btn.configure(bg=PALETTE["bg_sidebar"], fg=PALETTE["fg_primary"])

    def update_swatches(self, fg_color: str, bg_color: str) -> None:
        try:
            self.fg_swatch.configure(bg=fg_color)
        except tk.TclError:
            pass
        try:
            self.bg_swatch.configure(bg=bg_color)
        except tk.TclError:
            pass
