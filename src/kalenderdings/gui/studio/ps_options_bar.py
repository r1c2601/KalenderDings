from __future__ import annotations

import tkinter as tk
from collections.abc import Callable
from tkinter import ttk

from kalenderdings.core.renderer.collage_engine import COLLAGE_LAYOUTS
from kalenderdings.core.renderer.studio_templates import STUDIO_TEMPLATES
from kalenderdings.gui.theme import PALETTE


class PSOptionsBar(tk.Frame):
    """Horizontale Photoshop-Optionsleiste oben: Datei (.kdsd/Neu/Export), ⇄ Hoch/Quer, Werkzeug, Ø, Auswahl, Vorlagen, Undo/Redo."""

    def __init__(
        self,
        parent: tk.Misc,
        on_save_kdsd: Callable[[], None],
        on_load_kdsd: Callable[[], None],
        on_export_flat: Callable[[], None],
        on_apply_template: Callable[[str], None],
        on_apply_layout: Callable[[str], None],
        on_zoom_change: Callable[[str], None],
        on_grid_toggle: Callable[[bool], None],
        on_undo: Callable[[], None],
        on_redo: Callable[[], None],
        on_toggle_fullscreen: Callable[[], None],
        on_open_settings: Callable[[], None],
        on_brush_size_change: Callable[[int], None] | None = None,
        on_selection_keep: Callable[[], None] | None = None,
        on_selection_hide: Callable[[], None] | None = None,
        on_selection_clear: Callable[[], None] | None = None,
        on_new_canvas: Callable[[], None] | None = None,
        on_swap_orientation: Callable[[], None] | None = None,
        on_video_frame: Callable[[], None] | None = None,
        on_selection_invert: Callable[[], None] | None = None,
        on_print_guides_toggle: Callable[[bool], None] | None = None,
    ) -> None:
        super().__init__(
            parent,
            bg=PALETTE["bg_card"],
            highlightbackground=PALETTE["border"],
            highlightthickness=1,
            padx=8,
            pady=5,
        )
        self.on_apply_template = on_apply_template
        self.on_apply_layout = on_apply_layout
        self.on_zoom_change = on_zoom_change
        self.on_grid_toggle = on_grid_toggle
        self.on_brush_size_change = on_brush_size_change

        self.var_tool_badge = tk.StringVar(value="↖ Schieben (V)")
        self.var_zoom = tk.StringVar(value="Einpassen")
        self.var_grid = tk.BooleanVar(value=False)
        self.var_print_guides = tk.BooleanVar(value=False)
        self.var_grad_to_trans = tk.BooleanVar(value=False)
        self.var_brush_px = tk.IntVar(value=24)
        self.var_sel_feather = tk.IntVar(value=4)

        file_mb = tk.Menubutton(
            self,
            text="📁 Datei ▾",
            bg="#1f2937",
            fg=PALETTE["fg_primary"],
            activebackground=PALETTE["teal"],
            activeforeground="#061316",
            relief=tk.FLAT,
            padx=7,
            pady=3,
            font=("Segoe UI", 8, "bold"),
            cursor="hand2",
        )
        file_menu = tk.Menu(
            file_mb,
            tearoff=False,
            bg=PALETTE["bg_card"],
            fg=PALETTE["fg_primary"],
            activebackground=PALETTE["teal"],
            activeforeground="#061316",
        )
        if on_new_canvas:
            file_menu.add_command(label="✨ Neue freie Arbeitsfläche…", command=on_new_canvas)
            file_menu.add_separator()
        file_menu.add_command(label="💾 Als Studio-Datei speichern (.kdsd)…", command=on_save_kdsd)
        file_menu.add_command(label="📂 Studio-Datei öffnen (.kdsd)…", command=on_load_kdsd)
        if on_video_frame:
            file_menu.add_command(label="🎬 Frame aus Video ziehen…", command=on_video_frame)
        file_menu.add_separator()
        file_menu.add_command(label="🖼 Flach exportieren (.png / .jpg / .webp / .pdf)…", command=on_export_flat)
        file_mb.configure(menu=file_menu)
        file_mb.pack(side=tk.LEFT, padx=(0, 4))

        if on_swap_orientation:
            ttk.Button(
                self, text="⇄ H/Q", width=6, style="Mini.TButton", command=on_swap_orientation
            ).pack(side=tk.LEFT, padx=(0, 5))

        tk.Label(
            self,
            textvariable=self.var_tool_badge,
            bg="#143336",
            fg=PALETTE["teal_bright"],
            font=("Segoe UI", 8, "bold"),
            padx=6,
            pady=2,
        ).pack(side=tk.LEFT, padx=(0, 5))

        tk.Label(self, text="Ø:", bg=PALETTE["bg_card"], fg=PALETTE["fg_secondary"], font=("Segoe UI", 8)).pack(
            side=tk.LEFT, padx=(0, 2)
        )
        sp_b = ttk.Spinbox(
            self, from_=4, to=220, increment=2, textvariable=self.var_brush_px, width=4, command=self._emit_brush_size
        )
        sp_b.pack(side=tk.LEFT, padx=(0, 5))
        sp_b.bind("<Return>", lambda _e: self._emit_brush_size())
        sp_b.bind("<FocusOut>", lambda _e: self._emit_brush_size())

        tk.Label(self, text="Weich:", bg=PALETTE["bg_card"], fg=PALETTE["fg_secondary"], font=("Segoe UI", 8)).pack(
            side=tk.LEFT, padx=(0, 2)
        )
        ttk.Spinbox(self, from_=0, to=60, increment=2, textvariable=self.var_sel_feather, width=3).pack(
            side=tk.LEFT, padx=(0, 3)
        )
        if on_selection_keep:
            ttk.Button(self, text="🎭 Nur Ausw.", style="Mini.TButton", command=on_selection_keep).pack(
                side=tk.LEFT, padx=(0, 2)
            )
        if on_selection_hide:
            ttk.Button(self, text="✂ Ausbl.", style="Mini.TButton", command=on_selection_hide).pack(
                side=tk.LEFT, padx=(0, 2)
            )
        if on_selection_invert:
            ttk.Button(self, text="⇄ Inv.", style="Mini.TButton", command=on_selection_invert).pack(
                side=tk.LEFT, padx=(0, 2)
            )
        if on_selection_clear:
            ttk.Button(self, text="✕", width=2, style="Mini.TButton", command=on_selection_clear).pack(
                side=tk.LEFT, padx=(0, 5)
            )

        tpl_labels = [f"{k} | {v}" for k, v in STUDIO_TEMPLATES.items()]
        self.var_tpl_display = tk.StringVar(value=tpl_labels[0])
        ttk.Combobox(
            self, textvariable=self.var_tpl_display, values=tpl_labels, state="readonly", width=13
        ).pack(side=tk.LEFT, padx=(0, 2))
        ttk.Button(self, text="Start", style="Coral.TButton", command=self._emit_template).pack(
            side=tk.LEFT, padx=(0, 4)
        )

        lay_labels = [f"{k} | {v}" for k, v in COLLAGE_LAYOUTS.items()]
        self.var_layout_display = tk.StringVar(value=lay_labels[0])
        ttk.Combobox(
            self, textvariable=self.var_layout_display, values=lay_labels, state="readonly", width=10
        ).pack(side=tk.LEFT, padx=(0, 2))
        ttk.Button(self, text="OK", width=3, command=self._emit_layout).pack(side=tk.LEFT, padx=(0, 4))

        ttk.Checkbutton(
            self, text="Raster", variable=self.var_grid, command=lambda: self.on_grid_toggle(self.var_grid.get())
        ).pack(side=tk.LEFT, padx=(0, 3))
        if on_print_guides_toggle:
            ttk.Checkbutton(
                self,
                text="Druck",
                variable=self.var_print_guides,
                command=lambda: on_print_guides_toggle(self.var_print_guides.get()),
            ).pack(side=tk.LEFT, padx=(0, 4))
        ttk.Checkbutton(
            self,
            text="→Tr.",
            variable=self.var_grad_to_trans,
        ).pack(side=tk.LEFT, padx=(0, 4))

        ttk.Button(self, text="⚙", style="Gear.TButton", width=3, command=on_open_settings).pack(
            side=tk.RIGHT, padx=(3, 0)
        )
        ttk.Button(self, text="⛶", width=3, command=on_toggle_fullscreen).pack(side=tk.RIGHT, padx=(3, 0))
        ttk.Button(self, text="↷", width=3, command=on_redo).pack(side=tk.RIGHT, padx=(2, 0))
        ttk.Button(self, text="↶", width=3, command=on_undo).pack(side=tk.RIGHT)

    def set_tool_badge(self, label: str) -> None:
        self.var_tool_badge.set(label)

    def set_brush_size(self, px: int) -> None:
        self.var_brush_px.set(max(4, min(220, int(px))))

    def selection_feather_px(self) -> int:
        try:
            return max(0, min(60, int(self.var_sel_feather.get())))
        except (tk.TclError, ValueError):
            return 0

    def _emit_brush_size(self) -> None:
        if self.on_brush_size_change:
            try:
                self.on_brush_size_change(max(4, min(220, int(self.var_brush_px.get()))))
            except (tk.TclError, ValueError):
                pass

    def current_layout_key(self) -> str:
        return self.var_layout_display.get().split("|", 1)[0].strip()

    def _emit_template(self) -> None:
        key = self.var_tpl_display.get().split("|", 1)[0].strip()
        self.on_apply_template(key)

    def _emit_layout(self) -> None:
        self.on_apply_layout(self.current_layout_key())
