from __future__ import annotations

import tkinter as tk
from collections.abc import Callable
from tkinter import ttk

from kalenderdings.core.renderer.layer_engine import BLEND_MODES, Layer
from kalenderdings.core.renderer.textures import TEXTURE_PRESETS
from kalenderdings.gui.studio.bg_panel import BG_PROMPT_PRESETS
from kalenderdings.gui.theme import PALETTE


class PSRightDock(ttk.Frame):
    """Rechtes Photoshop-Dock: Oben Eigenschaften/Hintergrund/KI-Tabs, unten das klassische Ebenen-Panel."""

    def __init__(
        self,
        parent: tk.Misc,
        initial_texture: str,
        on_select_layer: Callable[[int], None],
        on_add_photos: Callable[[], None],
        on_add_text: Callable[[], None],
        on_toggle_vis: Callable[[], None],
        on_move_layer: Callable[[int], None],
        on_delete_layer: Callable[[], None],
        on_layer_props_changed: Callable[[], None],
        on_pick_layer_color: Callable[[], None],
        on_pipette_layer_color: Callable[[], None],
        on_texture_change: Callable[[str], None],
        on_pick_bg_color: Callable[[], None],
        on_pipette_bg_color: Callable[[], None],
        on_generate_ai_bg: Callable[[str, str], None],
        on_clear_ai_bg: Callable[[], None],
    ) -> None:
        super().__init__(parent, width=305)
        self.pack_propagate(False)

        self.on_select_layer = on_select_layer
        self.on_layer_props_changed = on_layer_props_changed
        self.on_texture_change = on_texture_change
        self.on_generate_ai_bg = on_generate_ai_bg
        self._syncing = False

        # Layer vars
        self.var_opacity = tk.IntVar(value=100)
        self.var_blend = tk.StringVar(value="normal")
        self.var_x = tk.IntVar(value=50)
        self.var_y = tk.IntVar(value=50)
        self.var_scale = tk.IntVar(value=45)
        self.var_rot = tk.IntVar(value=0)
        self.var_caption = tk.StringVar(value="")

        # --- OBERER BEREICH: Tab-Panel (Eigenschaften | Hintergrund | KI-BG) ---
        nb = ttk.Notebook(self)
        nb.pack(fill=tk.X, pady=(0, 8))

        # Tab 1: Ebene (Transform & Text)
        tab_prop = ttk.Frame(nb, padding=8, style="Card.TFrame")
        nb.add(tab_prop, text="Eigenschaften")

        ttk.Label(tab_prop, text="Position X / Y (%):", style="Card.TLabel").grid(row=0, column=0, sticky=tk.W, pady=3)
        xy = ttk.Frame(tab_prop, style="Card.TFrame")
        xy.grid(row=0, column=1, sticky=tk.EW, pady=3)
        ttk.Spinbox(xy, from_=0, to=100, textvariable=self.var_x, width=5, command=self._emit_prop).pack(
            side=tk.LEFT, padx=(0, 4)
        )
        ttk.Spinbox(xy, from_=0, to=100, textvariable=self.var_y, width=5, command=self._emit_prop).pack(side=tk.LEFT)

        ttk.Label(tab_prop, text="Größe (%) / Dreh°:", style="Card.TLabel").grid(row=1, column=0, sticky=tk.W, pady=3)
        sr = ttk.Frame(tab_prop, style="Card.TFrame")
        sr.grid(row=1, column=1, sticky=tk.EW, pady=3)
        ttk.Spinbox(sr, from_=10, to=150, textvariable=self.var_scale, width=5, command=self._emit_prop).pack(
            side=tk.LEFT, padx=(0, 4)
        )
        ttk.Spinbox(sr, from_=-45, to=45, textvariable=self.var_rot, width=5, command=self._emit_prop).pack(side=tk.LEFT)

        ttk.Label(tab_prop, text="Rahmen / Textfarbe:", style="Card.TLabel").grid(row=2, column=0, sticky=tk.W, pady=3)
        cf = ttk.Frame(tab_prop, style="Card.TFrame")
        cf.grid(row=2, column=1, sticky=tk.EW, pady=3)
        ttk.Button(cf, text="Farbe…", command=on_pick_layer_color).pack(side=tk.LEFT, padx=(0, 4))
        ttk.Button(cf, text="🧪 Pipette", command=on_pipette_layer_color).pack(side=tk.LEFT)

        ttk.Label(tab_prop, text="Polaroid / Text:", style="Card.TLabel").grid(row=3, column=0, sticky=tk.W, pady=3)
        ent_cap = ttk.Entry(tab_prop, textvariable=self.var_caption)
        ent_cap.grid(row=3, column=1, sticky=tk.EW, pady=3)
        ent_cap.bind("<Return>", lambda _e: self._emit_prop())
        ent_cap.bind("<FocusOut>", lambda _e: self._emit_prop())
        tab_prop.columnconfigure(1, weight=1)

        # Tab 2: Hintergrund & Offline-Texturen
        tab_bg = ttk.Frame(nb, padding=8, style="Card.TFrame")
        nb.add(tab_bg, text="Hintergrund")

        ttk.Label(tab_bg, text="Offline-Textur (einfärbbar):", style="Card.TLabel").pack(anchor=tk.W)
        tex_labels = [f"{k} | {v}" for k, v in TEXTURE_PRESETS.items()]
        init_tex_label = next(
            (lbl for lbl in tex_labels if lbl.startswith(f"{initial_texture} |")), tex_labels[0]
        )
        self.var_tex_display = tk.StringVar(value=init_tex_label)
        cmb_tex = ttk.Combobox(tab_bg, textvariable=self.var_tex_display, values=tex_labels, state="readonly")
        cmb_tex.pack(fill=tk.X, pady=(3, 8))
        cmb_tex.bind("<<ComboboxSelected>>", self._emit_texture)

        bg_row = ttk.Frame(tab_bg, style="Card.TFrame")
        bg_row.pack(fill=tk.X)
        ttk.Button(bg_row, text="Farbe wählen…", command=on_pick_bg_color).pack(
            side=tk.LEFT, fill=tk.X, expand=True, padx=(0, 4)
        )
        ttk.Button(bg_row, text="🧪 Pipette", command=on_pipette_bg_color).pack(side=tk.RIGHT)

        # Tab 3: KI-Hintergrund
        tab_ai = ttk.Frame(nb, padding=8, style="Card.TFrame")
        nb.add(tab_ai, text="KI-BG")

        self.var_provider_display = tk.StringVar(value="")
        self.var_bg_preset = tk.StringVar(value="Sanftes Aquarell")
        self.var_bg_prompt = tk.StringVar(value=BG_PROMPT_PRESETS["Sanftes Aquarell"])

        ttk.Label(tab_ai, text="Anbieter (aus ⚙):", style="Card.TLabel").pack(anchor=tk.W)
        self.cmb_ai_prov = ttk.Combobox(tab_ai, textvariable=self.var_provider_display, state="readonly")
        self.cmb_ai_prov.pack(fill=tk.X, pady=(2, 5))

        cmb_pr = ttk.Combobox(
            tab_ai, textvariable=self.var_bg_preset, values=list(BG_PROMPT_PRESETS.keys()), state="readonly"
        )
        cmb_pr.pack(fill=tk.X, pady=(0, 5))
        cmb_pr.bind("<<ComboboxSelected>>", self._on_preset_change)

        ttk.Entry(tab_ai, textvariable=self.var_bg_prompt).pack(fill=tk.X, pady=(0, 6))

        ai_btns = ttk.Frame(tab_ai, style="Card.TFrame")
        ai_btns.pack(fill=tk.X)
        self.btn_ai_bg = ttk.Button(
            ai_btns, text="✦ Generieren", style="Accent.TButton", command=self._emit_ai_bg
        )
        self.btn_ai_bg.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(0, 4))
        ttk.Button(ai_btns, text="Reset", command=on_clear_ai_bg).pack(side=tk.RIGHT)

        # --- UNTERER BEREICH: Klassisches Photoshop-Ebenen-Panel ---
        lf_layers = ttk.LabelFrame(self, text="Ebenen (Layers)", padding=8)
        lf_layers.pack(fill=tk.BOTH, expand=True)

        # Mischmodus + Deckkraft genau wie in Photoshop oben im Ebenen-Panel
        top_ctrl = ttk.Frame(lf_layers, style="Card.TFrame")
        top_ctrl.pack(fill=tk.X, pady=(0, 6))
        cmb_bl = ttk.Combobox(
            top_ctrl, textvariable=self.var_blend, values=list(BLEND_MODES.keys()), state="readonly", width=11
        )
        cmb_bl.pack(side=tk.LEFT, padx=(0, 6))
        cmb_bl.bind("<<ComboboxSelected>>", lambda _e: self._emit_prop())

        ttk.Label(top_ctrl, text="Deckkr.:", style="Muted.TLabel").pack(side=tk.LEFT)
        ttk.Scale(
            top_ctrl, from_=0, to=100, variable=self.var_opacity, command=lambda _v: self._emit_prop()
        ).pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(4, 0))

        # Ebenen-Liste
        self.lst_layers = tk.Listbox(
            lf_layers,
            bg=PALETTE["bg_input"],
            fg=PALETTE["fg_primary"],
            selectbackground="#143336",
            selectforeground=PALETTE["teal_bright"],
            relief=tk.FLAT,
            exportselection=False,
            font=("Segoe UI", 9),
        )
        self.lst_layers.pack(fill=tk.BOTH, expand=True, pady=(0, 6))
        self.lst_layers.bind("<<ListboxSelect>>", self._handle_list_select)

        # Mini-Fussleiste im Ebenen-Panel (Photoshop-Style)
        mini = ttk.Frame(lf_layers, style="Card.TFrame")
        mini.pack(fill=tk.X)
        ttk.Button(mini, text="+ 🖼", width=4, command=on_add_photos).pack(side=tk.LEFT, padx=(0, 3))
        ttk.Button(mini, text="+ T", width=4, command=on_add_text).pack(side=tk.LEFT, padx=(0, 3))
        ttk.Button(mini, text="👁", width=3, command=on_toggle_vis).pack(side=tk.LEFT, padx=2)
        ttk.Button(mini, text="▲", width=3, command=lambda: on_move_layer(1)).pack(side=tk.LEFT, padx=2)
        ttk.Button(mini, text="▼", width=3, command=lambda: on_move_layer(-1)).pack(side=tk.LEFT, padx=2)
        ttk.Button(mini, text="🗑", width=3, style="Danger.TButton", command=on_delete_layer).pack(side=tk.RIGHT)

    def _emit_prop(self) -> None:
        if not self._syncing:
            self.on_layer_props_changed()

    def _emit_texture(self, _e=None) -> None:
        key = self.var_tex_display.get().split("|", 1)[0].strip()
        self.on_texture_change(key)

    def _on_preset_change(self, _e=None) -> None:
        p = self.var_bg_preset.get()
        if p in BG_PROMPT_PRESETS:
            self.var_bg_prompt.set(BG_PROMPT_PRESETS[p])

    def _emit_ai_bg(self) -> None:
        self.on_generate_ai_bg(self.var_provider_display.get(), self.var_bg_prompt.get().strip())

    def _handle_list_select(self, _e=None) -> None:
        sel = self.lst_layers.curselection()
        if not sel:
            return
        real_idx = self.lst_layers.size() - 1 - sel[0]
        self.on_select_layer(real_idx)

    def set_providers(self, labels: list[str], default_label: str) -> None:
        self.cmb_ai_prov.configure(values=labels)
        if default_label:
            self.var_provider_display.set(default_label)
        elif labels:
            self.var_provider_display.set(labels[0])

    def set_ai_busy(self, busy: bool) -> None:
        self.btn_ai_bg.configure(state=tk.DISABLED if busy else tk.NORMAL)

    def refresh_list(self, layers: list[Layer], selected_idx: int | None) -> None:
        self.lst_layers.delete(0, tk.END)
        for real_idx in range(len(layers) - 1, -1, -1):
            lay = layers[real_idx]
            eye = "👁" if lay.visible else "—"
            icon = "T" if lay.kind == "text" else ("✂" if lay.processed_path else "🖼")
            self.lst_layers.insert(tk.END, f" {eye}  [{icon}]  {lay.name}")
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
        if lay.kind == "text":
            lay.text = self.var_caption.get()
        else:
            lay.polaroid_caption = self.var_caption.get()
