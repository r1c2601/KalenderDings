from __future__ import annotations

import tkinter as tk
from collections.abc import Callable
from tkinter import ttk

from kalenderdings.gui.theme import PALETTE


class _ToolTip:
    """Kleiner Photoshop-Hover-Tooltip rechts neben dem Werkzeug-Icon."""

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
        lbl = tk.Label(
            self._tip,
            text=self.text,
            bg="#1e293b",
            fg="#f0f6fc",
            relief=tk.SOLID,
            borderwidth=1,
            padx=8,
            pady=4,
            font=("Segoe UI", 8),
        )
        lbl.pack()

    def _hide(self, _e=None) -> None:
        if self._tip is not None:
            self._tip.destroy()
            self._tip = None


class PSToolbar(tk.Frame):
    """Schmale vertikale Photoshop-Werkzeugleiste links (ca. 54px) inkl. Farbfeldern unten."""

    TOOLS: list[tuple[str, str, str]] = [
        ("select", "↖", "Verschieben / Auswählen (V)"),
        ("add_photo", "🖼", "Fotos platzieren / hinzufügen (O)"),
        ("crop", "✂", "Zuschneiden (C)"),
        ("wand", "🪄", "Zauberstab-Freistellen – Klick ins Bild (W)"),
        ("auto_cutout", "✨", "Auto-Freistellen (A)"),
        ("text", "T", "Text-Ebene hinzufügen (T)"),
        ("pipette_bg", "🧪", "Pipette – Hintergrundfarbe aufnehmen (I)"),
        ("reset_cutout", "↺", "Ebene auf Original zurücksetzen"),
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
            width=54,
            bg=PALETTE["bg_sidebar"],
            highlightbackground=PALETTE["border"],
            highlightthickness=1,
        )
        self.pack_propagate(False)
        self.on_tool_action = on_tool_action
        self.buttons: dict[str, tk.Button] = {}
        self.active_tool = "select"

        # Kleiner Griff oben wie in Photoshop
        tk.Label(self, text="•••", bg=PALETTE["bg_sidebar"], fg=PALETTE["fg_muted"], font=("Segoe UI", 7)).pack(
            pady=(4, 4)
        )

        for key, icon, tip in self.TOOLS:
            btn = tk.Button(
                self,
                text=icon,
                font=("Segoe UI", 12),
                width=3,
                height=1,
                bg=PALETTE["bg_sidebar"],
                fg=PALETTE["fg_primary"],
                activebackground=PALETTE["bg_hover"],
                activeforeground=PALETTE["teal_bright"],
                relief=tk.FLAT,
                bd=0,
                cursor="hand2",
                command=lambda k=key: self.on_tool_action(k),
            )
            btn.pack(pady=3, padx=5, fill=tk.X)
            _ToolTip(btn, tip)
            self.buttons[key] = btn

        # Trenner + Photoshop-Farbfelder (Vordergrund/Rahmen & Hintergrund) ganz unten
        spacer = tk.Frame(self, bg=PALETTE["bg_sidebar"])
        spacer.pack(fill=tk.BOTH, expand=True)

        ttk.Separator(self, orient=tk.HORIZONTAL).pack(fill=tk.X, padx=6, pady=6)

        swatch_box = tk.Frame(self, bg=PALETTE["bg_sidebar"], width=44, height=44)
        swatch_box.pack(pady=(2, 10))
        swatch_box.pack_propagate(False)

        self.bg_swatch = tk.Canvas(
            swatch_box, width=22, height=22, bg="#161e2a", highlightthickness=1, highlightbackground="#94a3b8", cursor="hand2"
        )
        self.bg_swatch.place(x=18, y=18)
        self.bg_swatch.bind("<Button-1>", lambda _e: on_pick_bg_color())
        _ToolTip(self.bg_swatch, "Hintergrundfarbe wählen")

        self.fg_swatch = tk.Canvas(
            swatch_box, width=22, height=22, bg="#ffffff", highlightthickness=1, highlightbackground="#00d2b4", cursor="hand2"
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
