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
    """Kompakte, sinnvoll gruppierte Photoshop-Toolbar links (68px) mit Aufklapp-Gruppen & Farbfeldern."""

    # Mappt Unterwerkzeuge auf ihren Gruppen-Button für das aktive Highlight
    GROUP_MAP: dict[str, str] = {
        "select_rect": "group_select",
        "select_ellipse": "group_select",
        "select_lasso": "group_select",
        "wand": "group_cutout",
        "auto_cutout": "group_cutout",
        "add_empty": "group_shapes",
        "add_ellipse_shape": "group_shapes",
        "gradient_linear": "group_fill",
        "gradient_radial": "group_fill",
        "fill_bucket": "group_fill",
    }

    def __init__(
        self,
        parent: tk.Misc,
        on_tool_action: Callable[[str], None],
        on_pick_fg_color: Callable[[], None],
        on_pick_bg_color: Callable[[], None],
        on_swap_fg_bg: Callable[[], None] | None = None,
    ) -> None:
        super().__init__(
            parent,
            width=68,
            bg=PALETTE["bg_sidebar"],
            highlightbackground=PALETTE["border"],
            highlightthickness=1,
        )
        self.pack_propagate(False)
        self.on_tool_action = on_tool_action
        self.buttons: dict[str, tk.Widget] = {}
        self.active_tool = "select"

        tk.Label(self, text="•••", bg=PALETTE["bg_sidebar"], fg=PALETTE["fg_muted"], font=("Segoe UI", 6)).pack(
            pady=(3, 2)
        )

        # --- Gruppe 1: Auswahl & Schieben ---
        self._add_btn("select", "↖", "Schieben", "Verschieben / Auswählen (V)")
        self._add_group_btn(
            "group_select",
            "▭",
            "Ausw.▾",
            "Auswahlwerkzeuge: Rechteck (M), Ellipse, Lasso (L)",
            [
                ("▭  Rechteck-Auswahl (M)", "select_rect"),
                ("◯  Ellipsen-Auswahl", "select_ellipse"),
                ("〰  Freihand-Lasso (L)", "select_lasso"),
            ],
        )
        self._add_group_btn(
            "group_cutout",
            "🪄",
            "Freist.▾",
            "Freistellen: Zauberstab-Klick (W) oder Auto-Freistellen",
            [
                ("🪄  Zauberstab-Klick (W)", "wand"),
                ("✨  Auto-Freistellen", "auto_cutout"),
            ],
        )

        self._add_sep()

        # --- Gruppe 2: Retusche & Malen ---
        self._add_btn("brush", "🖌", "Pinsel", "Pinsel – Malen oder Maske (B)")
        self._add_btn("eraser", "🧽", "Radier", "Radiergummi – Zerstörungsfrei auf Maske (E)")
        self._add_btn("clone", "🩹", "Stempel", "Kopierstempel (S) • Alt+Klick = Quelle")
        self._add_group_btn(
            "group_fill",
            "🪣",
            "Verl.▾",
            "Füll- & Verlaufswerkzeug (G): Verlauf ziehen oder Vollton füllen",
            [
                ("🌈  Verlauf Linear (G)", "gradient_linear"),
                ("◎  Verlauf Radial", "gradient_radial"),
                ("🪣  Fülleimer (Vollton)", "fill_bucket"),
            ],
        )

        self._add_sep()

        # --- Gruppe 3: Inhalte & Formen ---
        self._add_btn("add_photo", "🖼", "Foto", "Fotos unbeschnitten einfügen (O)")
        self._add_group_btn(
            "group_shapes",
            "⬜",
            "Form▾",
            "Formen-Ebene hinzufügen (N): Rechteck/Rahmen oder Kreis/Ellipse",
            [
                ("⬜  Rechteck / Rahmen (N)", "add_empty"),
                ("◯  Kreis / Ellipse", "add_ellipse_shape"),
            ],
        )
        self._add_btn("text", "A", "Text", "Schreiben / Text-Ebene hinzufügen (T)")
        self._add_btn("crop", "✂", "Schnitt", "Foto zuschneiden (C)")

        self._add_sep()

        # --- Gruppe 4: Farbe & Reset ---
        self._add_btn("pipette_bg", "🧪", "Pipette", "Pipette – Farbe aufnehmen (I)")
        self._add_btn("reset_cutout", "↺", "Reset", "Aktive Ebene auf Original zurücksetzen")

        spacer = tk.Frame(self, bg=PALETTE["bg_sidebar"])
        spacer.pack(fill=tk.BOTH, expand=True)

        ttk.Separator(self, orient=tk.HORIZONTAL).pack(fill=tk.X, padx=6, pady=4)
        swatch_box = tk.Frame(self, bg=PALETTE["bg_sidebar"], width=44, height=44)
        swatch_box.pack(pady=(2, 8))
        swatch_box.pack_propagate(False)

        self.bg_swatch = tk.Canvas(
            swatch_box, width=22, height=22, bg="#161e2a", highlightthickness=1, highlightbackground="#94a3b8", cursor="hand2"
        )
        self.bg_swatch.place(x=18, y=18)
        self.bg_swatch.bind("<Button-1>", lambda _e: on_pick_bg_color())
        _ToolTip(self.bg_swatch, "Hintergrund- / Verlaufs-Endfarbe wählen")

        self.fg_swatch = tk.Canvas(
            swatch_box, width=22, height=22, bg="#ffffff", highlightthickness=1, highlightbackground="#00d2b4", cursor="hand2"
        )
        self.fg_swatch.place(x=4, y=4)
        self.fg_swatch.bind("<Button-1>", lambda _e: on_pick_fg_color())
        _ToolTip(self.fg_swatch, "Vordergrundfarbe (Pinsel, Fülleimer & Verlauf-Start)")
        if on_swap_fg_bg:
            sw_swap = tk.Label(
                swatch_box, text="⇄", bg=PALETTE["bg_sidebar"], fg=PALETTE["fg_muted"],
                font=("Segoe UI", 8, "bold"), cursor="hand2"
            )
            sw_swap.place(x=28, y=0)
            sw_swap.bind("<Button-1>", lambda _e: on_swap_fg_bg())
            _ToolTip(sw_swap, "Vorder- & Hintergrundfarbe tauschen")

        self.set_active_tool("select")

    def _add_sep(self) -> None:
        ttk.Separator(self, orient=tk.HORIZONTAL).pack(fill=tk.X, padx=8, pady=3)

    def _add_btn(self, key: str, icon: str, short_lbl: str, tip: str) -> None:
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
            pady=2,
            cursor="hand2",
            command=lambda k=key: self.on_tool_action(k),
        )
        btn.pack(pady=1, padx=4, fill=tk.X)
        _ToolTip(btn, tip)
        self.buttons[key] = btn

    def _add_group_btn(
        self, key: str, icon: str, short_lbl: str, tip: str, items: list[tuple[str, str]]
    ) -> None:
        mb = tk.Menubutton(
            self,
            text=f"{icon}\n{short_lbl}",
            font=("Segoe UI", 8),
            bg=PALETTE["bg_sidebar"],
            fg=PALETTE["fg_primary"],
            activebackground=PALETTE["bg_hover"],
            activeforeground=PALETTE["teal_bright"],
            relief=tk.FLAT,
            bd=0,
            pady=2,
            cursor="hand2",
        )
        menu = tk.Menu(
            mb,
            tearoff=False,
            bg=PALETTE["bg_card"],
            fg=PALETTE["fg_primary"],
            activebackground=PALETTE["teal"],
            activeforeground="#061316",
        )
        for label, action_key in items:
            menu.add_command(label=label, command=lambda ak=action_key: self.on_tool_action(ak))
        mb.configure(menu=menu)
        mb.pack(pady=1, padx=4, fill=tk.X)
        _ToolTip(mb, tip)
        self.buttons[key] = mb

    def set_active_tool(self, tool_key: str) -> None:
        self.active_tool = tool_key
        highlight_key = self.GROUP_MAP.get(tool_key, tool_key)
        for k, btn in self.buttons.items():
            if k == highlight_key:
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
