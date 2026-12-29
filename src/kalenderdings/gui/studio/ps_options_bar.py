from __future__ import annotations

import tkinter as tk
from collections.abc import Callable
from tkinter import ttk

from kalenderdings.core.renderer.collage_engine import COLLAGE_LAYOUTS
from kalenderdings.gui.theme import PALETTE


class PSOptionsBar(tk.Frame):
    """Horizontale Photoshop-Optionsleiste direkt oben im Studio."""

    def __init__(
        self,
        parent: tk.Misc,
        on_apply_layout: Callable[[str], None],
        on_quick_prop_change: Callable[[], None],
        on_undo: Callable[[], None],
        on_open_settings: Callable[[], None],
    ) -> None:
        super().__init__(
            parent,
            bg=PALETTE["bg_card"],
            highlightbackground=PALETTE["border"],
            highlightthickness=1,
            padx=10,
            pady=6,
        )
        self.on_apply_layout = on_apply_layout
        self.on_quick_prop_change = on_quick_prop_change
        self._syncing = False

        self.var_tool_badge = tk.StringVar(value="↖ Verschieben (V)")
        self.var_border = tk.IntVar(value=8)
        self.var_shadow = tk.BooleanVar(value=True)
        self.var_polaroid = tk.BooleanVar(value=False)

        # Aktives Werkzeug-Badge
        tk.Label(
            self,
            textvariable=self.var_tool_badge,
            bg="#143336",
            fg=PALETTE["teal_bright"],
            font=("Segoe UI", 8, "bold"),
            padx=8,
            pady=3,
        ).pack(side=tk.LEFT, padx=(0, 12))

        # Layout-Preset Schnellwahl
        tk.Label(self, text="Layout:", bg=PALETTE["bg_card"], fg=PALETTE["fg_secondary"], font=("Segoe UI", 8)).pack(
            side=tk.LEFT, padx=(0, 4)
        )
        layout_labels = [f"{k} | {v}" for k, v in COLLAGE_LAYOUTS.items()]
        self.var_layout_display = tk.StringVar(value=layout_labels[0])
        ttk.Combobox(
            self, textvariable=self.var_layout_display, values=layout_labels, state="readonly", width=26
        ).pack(side=tk.LEFT, padx=(0, 4))
        ttk.Button(self, text="Anwenden", command=self._emit_layout).pack(side=tk.LEFT, padx=(0, 14))

        # Schnelle Ebenen-Optionen
        tk.Label(self, text="Rahmen:", bg=PALETTE["bg_card"], fg=PALETTE["fg_secondary"], font=("Segoe UI", 8)).pack(
            side=tk.LEFT, padx=(0, 4)
        )
        ttk.Spinbox(
            self, from_=0, to=30, textvariable=self.var_border, width=4, command=self._emit_prop
        ).pack(side=tk.LEFT, padx=(0, 10))

        ttk.Checkbutton(self, text="Schatten", variable=self.var_shadow, command=self._emit_prop).pack(
            side=tk.LEFT, padx=(0, 8)
        )
        ttk.Checkbutton(self, text="Polaroid", variable=self.var_polaroid, command=self._emit_prop).pack(
            side=tk.LEFT, padx=(0, 8)
        )

        # Rechts: Zahnrad & Rückgängig
        ttk.Button(self, text="⚙", style="Gear.TButton", width=3, command=on_open_settings).pack(
            side=tk.RIGHT, padx=(6, 0)
        )
        ttk.Button(self, text="↶ Strg+Z", command=on_undo).pack(side=tk.RIGHT)

    def set_tool_badge(self, label: str) -> None:
        self.var_tool_badge.set(label)

    def sync_layer_quick_props(self, border_px: int, shadow: bool, polaroid: bool) -> None:
        self._syncing = True
        try:
            self.var_border.set(int(border_px))
            self.var_shadow.set(bool(shadow))
            self.var_polaroid.set(bool(polaroid))
        finally:
            self._syncing = False

    def current_layout_key(self) -> str:
        return self.var_layout_display.get().split("|", 1)[0].strip()

    def _emit_layout(self) -> None:
        self.on_apply_layout(self.current_layout_key())

    def _emit_prop(self) -> None:
        if not self._syncing:
            self.on_quick_prop_change()
