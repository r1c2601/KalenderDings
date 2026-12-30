from __future__ import annotations

import tkinter as tk
from collections.abc import Callable
from tkinter import ttk

from kalenderdings.core.renderer.layer_engine import (
    BLEND_MODES,
    COLOR_FILTERS,
    FRAME_STYLES,
    Layer,
)
from kalenderdings.core.renderer.textures import TEXTURE_PRESETS
from kalenderdings.gui.studio.bg_panel import BG_PROMPT_PRESETS
from kalenderdings.gui.theme import PALETTE


class PSRightDock(ttk.Frame):
    """Rechtes Photoshop-Dock: 4 kompakte Tabs (Ebene, Effekte, Farbe, BG/KI) + klassisches Ebenen-Panel."""

    def __init__(
        self,
        parent: tk.Misc,
        initial_texture: str,
        on_select_layer: Callable[[int], None],
        on_add_photos: Callable[[], None],
        on_add_empty: Callable[[], None],
        on_add_text: Callable[[], None],
        on_duplicate_layer: Callable[[], None],
        on_toggle_lock: Callable[[], None],
        on_toggle_vis: Callable[[], None],
        on_move_layer: Callable[[int], None],
        on_delete_layer: Callable[[], None],
        on_layer_props_changed: Callable[[], None],
        on_flip_h: Callable[[], None],
        on_flip_v: Callable[[], None],
        on_rotate_90: Callable[[], None],
        on_align: Callable[[str], None],
        on_pick_layer_color: Callable[[], None],
        on_pick_fill_color: Callable[[], None],
        on_pipette_layer_color: Callable[[], None],
        on_texture_change: Callable[[str], None],
        on_pick_bg_color: Callable[[], None],
        on_toggle_bg_transparent: Callable[[], None],
        on_pipette_bg_color: Callable[[], None],
        on_generate_ai_bg: Callable[[str, str], None],
        on_clear_ai_bg: Callable[[], None],
    ) -> None:
        super().__init__(parent, width=325)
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

        # Frame & Transparency vars
        self.var_frame_style = tk.StringVar(value="solid")
        self.var_border = tk.IntVar(value=8)
        self.var_radius = tk.IntVar(value=0)
        self.var_feather = tk.IntVar(value=0)
        self.var_fill_alpha = tk.IntVar(value=25)
        self.var_shadow = tk.BooleanVar(value=True)
        self.var_shadow_alpha = tk.IntVar(value=45)

        # Color vars
        self.var_brightness = tk.IntVar(value=100)
        self.var_contrast = tk.IntVar(value=100)
        self.var_saturation = tk.IntVar(value=100)
        self.var_filter = tk.StringVar(value="none")

        # --- OBERER BEREICH: 4 Tabs ---
        nb = ttk.Notebook(self)
        nb.pack(fill=tk.X, pady=(0, 8))

        # Tab 1: Ebene (Transform, Spiegeln, Ausrichten, Text)
        t_pos = ttk.Frame(nb, padding=8, style="Card.TFrame")
        nb.add(t_pos, text="Ebene")

        ttk.Label(t_pos, text="Pos X / Y (%):", style="Card.TLabel").grid(row=0, column=0, sticky=tk.W, pady=2)
        xy = ttk.Frame(t_pos, style="Card.TFrame")
        xy.grid(row=0, column=1, sticky=tk.EW, pady=2)
        ttk.Spinbox(xy, from_=0, to=100, textvariable=self.var_x, width=5, command=self._emit_prop).pack(side=tk.LEFT, padx=(0, 4))
        ttk.Spinbox(xy, from_=0, to=100, textvariable=self.var_y, width=5, command=self._emit_prop).pack(side=tk.LEFT)

        ttk.Label(t_pos, text="Größe / Dreh°:", style="Card.TLabel").grid(row=1, column=0, sticky=tk.W, pady=2)
        sr = ttk.Frame(t_pos, style="Card.TFrame")
        sr.grid(row=1, column=1, sticky=tk.EW, pady=2)
        ttk.Spinbox(sr, from_=10, to=260, textvariable=self.var_scale, width=5, command=self._emit_prop).pack(side=tk.LEFT, padx=(0, 4))
        ttk.Spinbox(sr, from_=-180, to=180, textvariable=self.var_rot, width=5, command=self._emit_prop).pack(side=tk.LEFT)

        fl = ttk.Frame(t_pos, style="Card.TFrame")
        fl.grid(row=2, column=0, columnspan=2, sticky=tk.EW, pady=4)
        ttk.Button(fl, text="⇄ Spieg. H", command=on_flip_h).pack(side=tk.LEFT, expand=True, fill=tk.X, padx=(0, 2))
        ttk.Button(fl, text="⇅ Spieg. V", command=on_flip_v).pack(side=tk.LEFT, expand=True, fill=tk.X, padx=2)
        ttk.Button(fl, text="↻ 90°", command=on_rotate_90).pack(side=tk.LEFT, expand=True, fill=tk.X, padx=(2, 0))

        al = ttk.Frame(t_pos, style="Card.TFrame")
        al.grid(row=3, column=0, columnspan=2, sticky=tk.EW, pady=2)
        for key, lbl in (("left", "⟸"), ("center_x", "⬌"), ("right", "⟹"), ("top", "⟰"), ("center_y", "⬍"), ("bottom", "⟱")):
            ttk.Button(al, text=lbl, width=3, command=lambda k=key: on_align(k)).pack(side=tk.LEFT, expand=True, fill=tk.X, padx=1)

        ttk.Label(t_pos, text="Polaroid / Text:", style="Card.TLabel").grid(row=4, column=0, sticky=tk.W, pady=(4, 2))
        ent_cap = ttk.Entry(t_pos, textvariable=self.var_caption)
        ent_cap.grid(row=4, column=1, sticky=tk.EW, pady=(4, 2))
        ent_cap.bind("<Return>", lambda _e: self._emit_prop())
        ent_cap.bind("<FocusOut>", lambda _e: self._emit_prop())
        t_pos.columnconfigure(1, weight=1)

        # Tab 2: Effekte & Frame (Transparenz, weiche Kante, Ecken, Rahmen, Glas, Schatten)
        t_fx = ttk.Frame(nb, padding=8, style="Card.TFrame")
        nb.add(t_fx, text="Effekte")

        ttk.Label(t_fx, text="Rahmen-Stil:", style="Card.TLabel").grid(row=0, column=0, sticky=tk.W, pady=2)
        cmb_fs = ttk.Combobox(t_fx, textvariable=self.var_frame_style, values=list(FRAME_STYLES.keys()), state="readonly", width=14)
        cmb_fs.grid(row=0, column=1, sticky=tk.EW, pady=2)
        cmb_fs.bind("<<ComboboxSelected>>", lambda _e: self._emit_prop())

        ttk.Label(t_fx, text="Rahmen / Ecken:", style="Card.TLabel").grid(row=1, column=0, sticky=tk.W, pady=2)
        re_fr = ttk.Frame(t_fx, style="Card.TFrame")
        re_fr.grid(row=1, column=1, sticky=tk.EW, pady=2)
        ttk.Spinbox(re_fr, from_=0, to=40, textvariable=self.var_border, width=5, command=self._emit_prop).pack(side=tk.LEFT, padx=(0, 4))
        ttk.Spinbox(re_fr, from_=0, to=120, increment=4, textvariable=self.var_radius, width=5, command=self._emit_prop).pack(side=tk.LEFT)

        ttk.Label(t_fx, text="Weiche Kante:", style="Card.TLabel").grid(row=2, column=0, sticky=tk.W, pady=2)
        ttk.Scale(t_fx, from_=0, to=60, variable=self.var_feather, command=lambda _v: self._emit_prop()).grid(row=2, column=1, sticky=tk.EW, pady=2)

        ttk.Label(t_fx, text="Füll-Transp.(%):", style="Card.TLabel").grid(row=3, column=0, sticky=tk.W, pady=2)
        ttk.Scale(t_fx, from_=0, to=100, variable=self.var_fill_alpha, command=lambda _v: self._emit_prop()).grid(row=3, column=1, sticky=tk.EW, pady=2)

        sh_fr = ttk.Frame(t_fx, style="Card.TFrame")
        sh_fr.grid(row=4, column=0, columnspan=2, sticky=tk.EW, pady=2)
        ttk.Checkbutton(sh_fr, text="Schatten", variable=self.var_shadow, command=self._emit_prop).pack(side=tk.LEFT, padx=(0, 6))
        ttk.Scale(sh_fr, from_=10, to=90, variable=self.var_shadow_alpha, command=lambda _v: self._emit_prop()).pack(side=tk.LEFT, fill=tk.X, expand=True)

        col_fr = ttk.Frame(t_fx, style="Card.TFrame")
        col_fr.grid(row=5, column=0, columnspan=2, sticky=tk.EW, pady=(4, 0))
        ttk.Button(col_fr, text="Rahmen", command=on_pick_layer_color).pack(side=tk.LEFT, expand=True, fill=tk.X, padx=(0, 2))
        ttk.Button(col_fr, text="Füllung", command=on_pick_fill_color).pack(side=tk.LEFT, expand=True, fill=tk.X, padx=2)
        ttk.Button(col_fr, text="🧪", width=3, command=on_pipette_layer_color).pack(side=tk.RIGHT)
        t_fx.columnconfigure(1, weight=1)

        # Tab 3: Farbe (Helligkeit, Kontrast, Sättigung, Filter)
        t_col = ttk.Frame(nb, padding=8, style="Card.TFrame")
        nb.add(t_col, text="Farbe")

        ttk.Label(t_col, text="Helligkeit:", style="Card.TLabel").grid(row=0, column=0, sticky=tk.W, pady=2)
        ttk.Scale(t_col, from_=40, to=170, variable=self.var_brightness, command=lambda _v: self._emit_prop()).grid(row=0, column=1, sticky=tk.EW, pady=2)

        ttk.Label(t_col, text="Kontrast:", style="Card.TLabel").grid(row=1, column=0, sticky=tk.W, pady=2)
        ttk.Scale(t_col, from_=40, to=170, variable=self.var_contrast, command=lambda _v: self._emit_prop()).grid(row=1, column=1, sticky=tk.EW, pady=2)

        ttk.Label(t_col, text="Sättigung:", style="Card.TLabel").grid(row=2, column=0, sticky=tk.W, pady=2)
        ttk.Scale(t_col, from_=0, to=180, variable=self.var_saturation, command=lambda _v: self._emit_prop()).grid(row=2, column=1, sticky=tk.EW, pady=2)

        ttk.Label(t_col, text="Farbfilter:", style="Card.TLabel").grid(row=3, column=0, sticky=tk.W, pady=4)
        cmb_flt = ttk.Combobox(t_col, textvariable=self.var_filter, values=list(COLOR_FILTERS.keys()), state="readonly", width=14)
        cmb_flt.grid(row=3, column=1, sticky=tk.EW, pady=4)
        cmb_flt.bind("<<ComboboxSelected>>", lambda _e: self._emit_prop())

        ttk.Button(t_col, text="Farbwerte zurücksetzen", command=self._reset_color_sliders).grid(
            row=4, column=0, columnspan=2, sticky=tk.EW, pady=(4, 0)
        )
        t_col.columnconfigure(1, weight=1)

        # Tab 4: Hintergrund & KI-BG
        t_bg = ttk.Frame(nb, padding=8, style="Card.TFrame")
        nb.add(t_bg, text="BG / KI")

        tex_labels = [f"{k} | {v}" for k, v in TEXTURE_PRESETS.items()]
        init_tex_label = next((lbl for lbl in tex_labels if lbl.startswith(f"{initial_texture} |")), tex_labels[0])
        self.var_tex_display = tk.StringVar(value=init_tex_label)
        cmb_tex = ttk.Combobox(t_bg, textvariable=self.var_tex_display, values=tex_labels, state="readonly")
        cmb_tex.pack(fill=tk.X, pady=(0, 5))
        cmb_tex.bind("<<ComboboxSelected>>", self._emit_texture)

        bg_row = ttk.Frame(t_bg, style="Card.TFrame")
        bg_row.pack(fill=tk.X, pady=(0, 6))
        ttk.Button(bg_row, text="Farbe…", command=on_pick_bg_color).pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(0, 3))
        ttk.Button(bg_row, text="🏁 Transp.", command=on_toggle_bg_transparent).pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(0, 3))
        ttk.Button(bg_row, text="🧪", width=3, command=on_pipette_bg_color).pack(side=tk.RIGHT)

        self.var_provider_display = tk.StringVar(value="")
        self.var_bg_preset = tk.StringVar(value="Sanftes Aquarell")
        self.var_bg_prompt = tk.StringVar(value=BG_PROMPT_PRESETS["Sanftes Aquarell"])

        self.cmb_ai_prov = ttk.Combobox(t_bg, textvariable=self.var_provider_display, state="readonly")
        self.cmb_ai_prov.pack(fill=tk.X, pady=(0, 4))
        cmb_pr = ttk.Combobox(t_bg, textvariable=self.var_bg_preset, values=list(BG_PROMPT_PRESETS.keys()), state="readonly")
        cmb_pr.pack(fill=tk.X, pady=(0, 4))
        cmb_pr.bind("<<ComboboxSelected>>", self._on_preset_change)
        ttk.Entry(t_bg, textvariable=self.var_bg_prompt).pack(fill=tk.X, pady=(0, 5))

        ai_btns = ttk.Frame(t_bg, style="Card.TFrame")
        ai_btns.pack(fill=tk.X)
        self.btn_ai_bg = ttk.Button(ai_btns, text="✦ KI-BG", style="Accent.TButton", command=self._emit_ai_bg)
        self.btn_ai_bg.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(0, 4))
        ttk.Button(ai_btns, text="Reset", command=on_clear_ai_bg).pack(side=tk.RIGHT)

        # --- UNTERER BEREICH: Klassisches Photoshop-Ebenen-Panel ---
        lf_layers = ttk.LabelFrame(self, text="Ebenen (Layers)", padding=8)
        lf_layers.pack(fill=tk.BOTH, expand=True)

        top_ctrl = ttk.Frame(lf_layers, style="Card.TFrame")
        top_ctrl.pack(fill=tk.X, pady=(0, 6))
        cmb_bl = ttk.Combobox(top_ctrl, textvariable=self.var_blend, values=list(BLEND_MODES.keys()), state="readonly", width=11)
        cmb_bl.pack(side=tk.LEFT, padx=(0, 6))
        cmb_bl.bind("<<ComboboxSelected>>", lambda _e: self._emit_prop())

        ttk.Label(top_ctrl, text="Deckkr.:", style="Muted.TLabel").pack(side=tk.LEFT)
        ttk.Scale(top_ctrl, from_=0, to=100, variable=self.var_opacity, command=lambda _v: self._emit_prop()).pack(
            side=tk.LEFT, fill=tk.X, expand=True, padx=(4, 0)
        )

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

        # Mini-Fußleiste (2 Zeilen kompakt, damit alles beschriftet & gut klickbar bleibt)
        m1 = ttk.Frame(lf_layers, style="Card.TFrame")
        m1.pack(fill=tk.X, pady=(0, 3))
        ttk.Button(m1, text="+Foto", command=on_add_photos).pack(side=tk.LEFT, expand=True, fill=tk.X, padx=(0, 2))
        ttk.Button(m1, text="+Leere", command=on_add_empty).pack(side=tk.LEFT, expand=True, fill=tk.X, padx=2)
        ttk.Button(m1, text="+Text", command=on_add_text).pack(side=tk.LEFT, expand=True, fill=tk.X, padx=2)
        ttk.Button(m1, text="⧉Dupl.", command=on_duplicate_layer).pack(side=tk.LEFT, expand=True, fill=tk.X, padx=(2, 0))

        m2 = ttk.Frame(lf_layers, style="Card.TFrame")
        m2.pack(fill=tk.X)
        ttk.Button(m2, text="👁", width=3, command=on_toggle_vis).pack(side=tk.LEFT, padx=(0, 2))
        ttk.Button(m2, text="🔒", width=3, command=on_toggle_lock).pack(side=tk.LEFT, padx=2)
        ttk.Button(m2, text="▲", width=3, command=lambda: on_move_layer(1)).pack(side=tk.LEFT, padx=2)
        ttk.Button(m2, text="▼", width=3, command=lambda: on_move_layer(-1)).pack(side=tk.LEFT, padx=2)
        ttk.Button(m2, text="🗑", width=3, style="Danger.TButton", command=on_delete_layer).pack(side=tk.RIGHT)

    def _reset_color_sliders(self) -> None:
        self.var_brightness.set(100)
        self.var_contrast.set(100)
        self.var_saturation.set(100)
        self.var_filter.set("none")
        self._emit_prop()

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
            lck = "🔒" if lay.locked else " "
            icon = "T" if lay.kind == "text" else ("⬜" if lay.kind == "empty" else ("✂" if lay.processed_path else "🖼"))
            self.lst_layers.insert(tk.END, f" {eye}{lck} [{icon}] {lay.name}")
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
            self.var_scale.set(int(lay.font_size) if lay.kind == "text" else int(lay.width_rel * 100))
            self.var_rot.set(int(lay.rotation))
            self.var_caption.set(lay.text if lay.kind == "text" else lay.polaroid_caption)

            self.var_frame_style.set("polaroid" if lay.polaroid_style else lay.frame_style)
            self.var_border.set(int(lay.border_px))
            self.var_radius.set(int(lay.corner_radius))
            self.var_feather.set(int(lay.feather_px))
            self.var_fill_alpha.set(int(lay.fill_alpha * 100))
            self.var_shadow.set(lay.shadow)
            self.var_shadow_alpha.set(int(lay.shadow_opacity * 100))

            self.var_brightness.set(int(lay.brightness * 100))
            self.var_contrast.set(int(lay.contrast * 100))
            self.var_saturation.set(int(lay.saturation * 100))
            self.var_filter.set(lay.color_filter)
        finally:
            self._syncing = False

    def write_to_layer(self, lay: Layer) -> None:
        lay.opacity = max(0.0, min(1.0, self.var_opacity.get() / 100.0))
        lay.blend_mode = self.var_blend.get()
        lay.x_rel = max(0.0, min(1.0, self.var_x.get() / 100.0))
        lay.y_rel = max(0.0, min(1.0, self.var_y.get() / 100.0))
        if lay.kind == "text":
            lay.font_size = max(12, min(260, int(self.var_scale.get())))
        else:
            new_w = max(0.06, min(1.5, self.var_scale.get() / 100.0))
            if lay.height_rel is not None and lay.width_rel > 0.01:
                ratio = new_w / lay.width_rel
                lay.height_rel = max(0.05, min(1.5, lay.height_rel * ratio))
            lay.width_rel = new_w
        lay.rotation = float(self.var_rot.get())
        if lay.kind == "text":
            lay.text = self.var_caption.get()
        else:
            lay.polaroid_caption = self.var_caption.get()

        fs = self.var_frame_style.get()
        lay.frame_style = fs
        lay.polaroid_style = fs == "polaroid"
        lay.border_px = max(0, int(self.var_border.get()))
        lay.corner_radius = max(0, int(self.var_radius.get()))
        lay.feather_px = max(0, int(self.var_feather.get()))
        lay.fill_alpha = max(0.0, min(1.0, self.var_fill_alpha.get() / 100.0))
        lay.shadow = bool(self.var_shadow.get())
        lay.shadow_opacity = max(0.1, min(0.95, self.var_shadow_alpha.get() / 100.0))

        lay.brightness = max(0.2, min(2.0, self.var_brightness.get() / 100.0))
        lay.contrast = max(0.2, min(2.0, self.var_contrast.get() / 100.0))
        lay.saturation = max(0.0, min(2.0, self.var_saturation.get() / 100.0))
        lay.color_filter = self.var_filter.get()
