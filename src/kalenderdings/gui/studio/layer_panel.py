from __future__ import annotations

import tkinter as tk
from collections.abc import Callable
from tkinter import ttk

from kalenderdings.core.renderer.layer_engine import BLEND_MODES, Layer
from kalenderdings.gui.theme import PALETTE


class LayerPanel(ttk.Frame):
    """Linke Studio-Spalte: Ebenen-Liste, Werkzeuge (Zuschneiden/Freistellen) & Ebenen-Eigenschaften."""

    def __init__(
        self,
        parent: tk.Misc,
        on_add_photos: Callable[[], None],
        on_add_text: Callable[[], None],
        on_toggle_vis: Callable[[], None],
        on_move: Callable[[int], None],
        on_delete: Callable[[], None],
        on_select: Callable[[int], None],
        on_crop: Callable[[], None],
        on_auto_cutout: Callable[[], None],
        on_wand_tool: Callable[[], None],
        on_reset_cutout: Callable[[], None],
        on_pick_color: Callable[[], None],
        on_pipette_color: Callable[[], None],
        on_props_changed: Callable[[], None],
    ) -> None:
        super().__init__(parent)
        self.on_select = on_select
        self.on_props_changed = on_props_changed
        self._syncing = False

        self.var_opacity = tk.IntVar(value=100)
        self.var_blend = tk.StringVar(value="normal")
        self.var_x = tk.IntVar(value=50)
        self.var_y = tk.IntVar(value=50)
        self.var_scale = tk.IntVar(value=45)
        self.var_rot = tk.IntVar(value=0)
        self.var_border = tk.IntVar(value=8)
        self.var_shadow = tk.BooleanVar(value=True)
        self.var_polaroid = tk.BooleanVar(value=False)
        self.var_caption = tk.StringVar(value="")

        # 1. Ebenen-Liste
        lf_list = ttk.LabelFrame(self, text="Ebenen (oben = Vordergrund)", padding=8)
        lf_list.pack(fill=tk.X, pady=(0, 8))

        self.lst_layers = tk.Listbox(
            lf_list,
            height=6,
            bg=PALETTE["bg_input"],
            fg=PALETTE["fg_primary"],
            selectbackground="#143336",
            selectforeground=PALETTE["teal_bright"],
            relief=tk.FLAT,
            exportselection=False,
        )
        self.lst_layers.pack(fill=tk.X, pady=(0, 6))
        self.lst_layers.bind("<<ListboxSelect>>", self._handle_list_select)

        r1 = ttk.Frame(lf_list, style="Card.TFrame")
        r1.pack(fill=tk.X)
        ttk.Button(r1, text="+ Fotos…", style="Accent.TButton", command=on_add_photos).pack(
            side=tk.LEFT, padx=(0, 4)
        )
        ttk.Button(r1, text="+ Text", command=on_add_text).pack(side=tk.LEFT, padx=(0, 4))
        ttk.Button(r1, text="👁", width=3, command=on_toggle_vis).pack(side=tk.LEFT, padx=2)
        ttk.Button(r1, text="▲", width=3, command=lambda: on_move(1)).pack(side=tk.LEFT, padx=2)
        ttk.Button(r1, text="▼", width=3, command=lambda: on_move(-1)).pack(side=tk.LEFT, padx=2)
        ttk.Button(r1, text="✕", width=3, style="Danger.TButton", command=on_delete).pack(side=tk.RIGHT)

        # 2. Werkzeuge
        lf_tools = ttk.LabelFrame(self, text="Werkzeuge (aktive Ebene)", padding=8)
        lf_tools.pack(fill=tk.X, pady=(0, 8))

        t1 = ttk.Frame(lf_tools, style="Card.TFrame")
        t1.pack(fill=tk.X, pady=(0, 4))
        ttk.Button(t1, text="✂ Zuschneiden…", command=on_crop).pack(
            side=tk.LEFT, fill=tk.X, expand=True, padx=(0, 4)
        )
        ttk.Button(t1, text="🪄 Auto-Freistellen", style="Amber.TButton", command=on_auto_cutout).pack(
            side=tk.LEFT, fill=tk.X, expand=True
        )

        t2 = ttk.Frame(lf_tools, style="Card.TFrame")
        t2.pack(fill=tk.X)
        ttk.Button(t2, text="🪄 Zauberstab-Klick", command=on_wand_tool).pack(
            side=tk.LEFT, fill=tk.X, expand=True, padx=(0, 4)
        )
        ttk.Button(t2, text="Original zurück", command=on_reset_cutout).pack(
            side=tk.LEFT, fill=tk.X, expand=True
        )

        # 3. Ebenen-Einstellungen
        lf_prop = ttk.LabelFrame(self, text="Ebenen-Einstellungen", padding=8)
        lf_prop.pack(fill=tk.BOTH, expand=True)

        ttk.Label(lf_prop, text="Deckkraft (%):", style="Card.TLabel").grid(row=0, column=0, sticky=tk.W, pady=2)
        ttk.Scale(
            lf_prop, from_=0, to=100, variable=self.var_opacity, command=lambda _v: self._emit_change()
        ).grid(row=0, column=1, sticky=tk.EW, padx=(6, 0), pady=2)

        ttk.Label(lf_prop, text="Mischmodus:", style="Card.TLabel").grid(row=1, column=0, sticky=tk.W, pady=2)
        cmb_bl = ttk.Combobox(
            lf_prop, textvariable=self.var_blend, values=list(BLEND_MODES.keys()), state="readonly", width=14
        )
        cmb_bl.grid(row=1, column=1, sticky=tk.EW, padx=(6, 0), pady=2)
        cmb_bl.bind("<<ComboboxSelected>>", lambda _e: self._emit_change())

        ttk.Label(lf_prop, text="Position X / Y (%):", style="Card.TLabel").grid(row=2, column=0, sticky=tk.W, pady=2)
        xy_fr = ttk.Frame(lf_prop, style="Card.TFrame")
        xy_fr.grid(row=2, column=1, sticky=tk.EW, padx=(6, 0), pady=2)
        ttk.Spinbox(xy_fr, from_=0, to=100, textvariable=self.var_x, width=5, command=self._emit_change).pack(
            side=tk.LEFT, padx=(0, 4)
        )
        ttk.Spinbox(xy_fr, from_=0, to=100, textvariable=self.var_y, width=5, command=self._emit_change).pack(
            side=tk.LEFT
        )

        ttk.Label(lf_prop, text="Größe (%) / Dreh°:", style="Card.TLabel").grid(row=3, column=0, sticky=tk.W, pady=2)
        sr_fr = ttk.Frame(lf_prop, style="Card.TFrame")
        sr_fr.grid(row=3, column=1, sticky=tk.EW, padx=(6, 0), pady=2)
        ttk.Spinbox(sr_fr, from_=10, to=150, textvariable=self.var_scale, width=5, command=self._emit_change).pack(
            side=tk.LEFT, padx=(0, 4)
        )
        ttk.Spinbox(sr_fr, from_=-45, to=45, textvariable=self.var_rot, width=5, command=self._emit_change).pack(
            side=tk.LEFT
        )

        ttk.Label(lf_prop, text="Rahmen (px):", style="Card.TLabel").grid(row=4, column=0, sticky=tk.W, pady=2)
        br_fr = ttk.Frame(lf_prop, style="Card.TFrame")
        br_fr.grid(row=4, column=1, sticky=tk.EW, padx=(6, 0), pady=2)
        ttk.Spinbox(br_fr, from_=0, to=30, textvariable=self.var_border, width=5, command=self._emit_change).pack(
            side=tk.LEFT, padx=(0, 4)
        )
        ttk.Button(br_fr, text="Farbe", command=on_pick_color).pack(side=tk.LEFT, padx=(0, 2))
        ttk.Button(br_fr, text="🧪", width=3, command=on_pipette_color).pack(side=tk.LEFT)

        chk_fr = ttk.Frame(lf_prop, style="Card.TFrame")
        chk_fr.grid(row=5, column=0, columnspan=2, sticky=tk.W, pady=4)
        ttk.Checkbutton(chk_fr, text="Schatten", variable=self.var_shadow, command=self._emit_change).pack(
            side=tk.LEFT, padx=(0, 10)
        )
        ttk.Checkbutton(chk_fr, text="Polaroid-Rand", variable=self.var_polaroid, command=self._emit_change).pack(
            side=tk.LEFT
        )

        ttk.Label(lf_prop, text="Polaroid / Text:", style="Card.TLabel").grid(row=6, column=0, sticky=tk.W, pady=2)
        ent_cap = ttk.Entry(lf_prop, textvariable=self.var_caption)
        ent_cap.grid(row=6, column=1, sticky=tk.EW, padx=(6, 0), pady=2)
        ent_cap.bind("<Return>", lambda _e: self._emit_change())
        ent_cap.bind("<FocusOut>", lambda _e: self._emit_change())
        lf_prop.columnconfigure(1, weight=1)

    def _emit_change(self) -> None:
        if not self._syncing:
            self.on_props_changed()

    def _handle_list_select(self, _e=None) -> None:
        sel = self.lst_layers.curselection()
        if not sel:
            return
        total = self.lst_layers.size()
        real_idx = total - 1 - sel[0]
        self.on_select(real_idx)

    def refresh_list(self, layers: list[Layer], selected_idx: int | None) -> None:
        self.lst_layers.delete(0, tk.END)
        for real_idx in range(len(layers) - 1, -1, -1):
            lay = layers[real_idx]
            eye = "👁" if lay.visible else "—"
            icon = "T" if lay.kind == "text" else ("✂" if lay.processed_path else "🖼")
            self.lst_layers.insert(tk.END, f"{eye} [{icon}] {lay.name}")
        if selected_idx is not None and 0 <= selected_idx < len(layers):
            self.lst_layers.selection_set(len(layers) - 1 - selected_idx)

    def sync_from_layer(self, lay: Layer | None) -> None:
        if lay is None:
            return
        self._syncing = True
        try:
            self.var_opacity.set(int(lay.opacity * 100))
            self.var_blend.set(lay.blend_mode)
            self.var_x.set(int(lay.x_rel * 100))
            self.var_y.set(int(lay.y_rel * 100))
            self.var_scale.set(int(lay.width_rel * 100))
            self.var_rot.set(int(lay.rotation))
            self.var_border.set(int(lay.border_px))
            self.var_shadow.set(lay.shadow)
            self.var_polaroid.set(lay.polaroid_style)
            self.var_caption.set(lay.text if lay.kind == "text" else lay.polaroid_caption)
        finally:
            self._syncing = False

    def write_to_layer(self, lay: Layer) -> None:
        lay.opacity = max(0.0, min(1.0, self.var_opacity.get() / 100.0))
        lay.blend_mode = self.var_blend.get()
        lay.x_rel = max(0.0, min(1.0, self.var_x.get() / 100.0))
        lay.y_rel = max(0.0, min(1.0, self.var_y.get() / 100.0))
        lay.width_rel = max(0.08, min(1.5, self.var_scale.get() / 100.0))
        lay.rotation = float(self.var_rot.get())
        lay.border_px = max(0, int(self.var_border.get()))
        lay.shadow = bool(self.var_shadow.get())
        lay.polaroid_style = bool(self.var_polaroid.get())
        if lay.kind == "text":
            lay.text = self.var_caption.get()
        else:
            lay.polaroid_caption = self.var_caption.get()
