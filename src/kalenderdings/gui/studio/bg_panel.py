from __future__ import annotations

import tkinter as tk
from collections.abc import Callable
from tkinter import ttk
from typing import Any

from kalenderdings.core.renderer.collage_engine import COLLAGE_LAYOUTS
from kalenderdings.core.renderer.textures import TEXTURE_PRESETS

BG_PROMPT_PRESETS: dict[str, str] = {
    "Sanftes Aquarell": "soft pastel watercolor background wash, clean paper texture, calm, no text",
    "Helles Holz": "warm light natural oak wood planks background, subtle grain, flat top view, no text",
    "Winter-Bokeh": "soft winter snow bokeh lights background, deep blue and warm gold glow, no text",
    "Abendlicht": "soft golden hour sunset sky gradient background, warm pastel clouds, calm, no text",
    "Herbstlaub-Rand": "minimalist soft cream parchment with subtle blurred autumn leaves at edges, no text",
}


class BackgroundPanel(ttk.Frame):
    """Rechte Studio-Spalte: 1-Klick-Layouts, Offline-Texturen, Pipette & KI-Hintergrund."""

    def __init__(
        self,
        parent: tk.Misc,
        initial_texture: str,
        on_apply_layout: Callable[[str], None],
        on_texture_change: Callable[[str], None],
        on_pick_bg_color: Callable[[], None],
        on_pipette_bg: Callable[[], None],
        on_generate_ai_bg: Callable[[str, str], None],
        on_clear_ai_bg: Callable[[], None],
    ) -> None:
        super().__init__(parent)
        self.on_apply_layout = on_apply_layout
        self.on_texture_change = on_texture_change
        self.on_generate_ai_bg = on_generate_ai_bg

        # 1. Layout-Presets
        lf_lay = ttk.LabelFrame(self, text="Layout-Presets (1-Klick Anordnung)", padding=8)
        lf_lay.pack(fill=tk.X, pady=(0, 8))

        layout_labels = [f"{k} | {v}" for k, v in COLLAGE_LAYOUTS.items()]
        self.var_layout_display = tk.StringVar(value=layout_labels[0])
        ttk.Combobox(
            lf_lay, textvariable=self.var_layout_display, values=layout_labels, state="readonly"
        ).pack(fill=tk.X, pady=(0, 6))
        ttk.Button(lf_lay, text="Layout anwenden", command=self._emit_layout).pack(fill=tk.X)

        # 2. Hintergrund & Offline-Texturen
        lf_tex = ttk.LabelFrame(self, text="Hintergrund & Offline-Texturen", padding=8)
        lf_tex.pack(fill=tk.X, pady=(0, 8))

        ttk.Label(lf_tex, text="Textur (offline, einfärbbar):", style="Card.TLabel").pack(anchor=tk.W)
        tex_labels = [f"{k} | {v}" for k, v in TEXTURE_PRESETS.items()]
        init_tex_label = next(
            (lbl for lbl in tex_labels if lbl.startswith(f"{initial_texture} |")), tex_labels[0]
        )
        self.var_tex_display = tk.StringVar(value=init_tex_label)
        cmb_tex = ttk.Combobox(
            lf_tex, textvariable=self.var_tex_display, values=tex_labels, state="readonly"
        )
        cmb_tex.pack(fill=tk.X, pady=(2, 6))
        cmb_tex.bind("<<ComboboxSelected>>", self._emit_texture)

        c_row = ttk.Frame(lf_tex, style="Card.TFrame")
        c_row.pack(fill=tk.X)
        ttk.Button(c_row, text="Farbe wählen…", command=on_pick_bg_color).pack(
            side=tk.LEFT, fill=tk.X, expand=True, padx=(0, 4)
        )
        ttk.Button(c_row, text="🧪 Pipette", command=on_pipette_bg).pack(side=tk.RIGHT)

        # 3. Optionaler KI-Hintergrund
        lf_ai = ttk.LabelFrame(self, text="Optional: KI-Hintergrund", padding=8)
        lf_ai.pack(fill=tk.X)

        self.var_provider_display = tk.StringVar(value="")
        self.var_bg_preset = tk.StringVar(value="Sanftes Aquarell")
        self.var_bg_prompt = tk.StringVar(value=BG_PROMPT_PRESETS["Sanftes Aquarell"])

        ttk.Label(lf_ai, text="KI-Anbieter (aus ⚙):", style="Card.TLabel").pack(anchor=tk.W)
        self.cmb_ai_prov = ttk.Combobox(
            lf_ai, textvariable=self.var_provider_display, state="readonly"
        )
        self.cmb_ai_prov.pack(fill=tk.X, pady=(2, 6))

        ttk.Label(lf_ai, text="Deutsches Stil-Preset:", style="Card.TLabel").pack(anchor=tk.W)
        cmb_pr = ttk.Combobox(
            lf_ai,
            textvariable=self.var_bg_preset,
            values=list(BG_PROMPT_PRESETS.keys()),
            state="readonly",
        )
        cmb_pr.pack(fill=tk.X, pady=(2, 6))
        cmb_pr.bind("<<ComboboxSelected>>", self._on_preset_change)

        ttk.Label(lf_ai, text="Prompt:", style="Card.TLabel").pack(anchor=tk.W)
        ttk.Entry(lf_ai, textvariable=self.var_bg_prompt).pack(fill=tk.X, pady=(2, 6))

        b_row = ttk.Frame(lf_ai, style="Card.TFrame")
        b_row.pack(fill=tk.X)
        self.btn_ai_bg = ttk.Button(
            b_row, text="KI-Hintergrund", style="Accent.TButton", command=self._emit_ai_bg
        )
        self.btn_ai_bg.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(0, 4))
        ttk.Button(b_row, text="Reset", command=on_clear_ai_bg).pack(side=tk.RIGHT)

    def set_providers(self, labels: list[str], default_label: str) -> None:
        self.cmb_ai_prov.configure(values=labels)
        if default_label:
            self.var_provider_display.set(default_label)
        elif labels:
            self.var_provider_display.set(labels[0])

    def set_ai_busy(self, busy: bool) -> None:
        self.btn_ai_bg.configure(state=tk.DISABLED if busy else tk.NORMAL)

    def _emit_layout(self) -> None:
        key = self.var_layout_display.get().split("|", 1)[0].strip()
        self.on_apply_layout(key)

    def _emit_texture(self, _e=None) -> None:
        key = self.var_tex_display.get().split("|", 1)[0].strip()
        self.on_texture_change(key)

    def _on_preset_change(self, _e=None) -> None:
        p = self.var_bg_preset.get()
        if p in BG_PROMPT_PRESETS:
            self.var_bg_prompt.set(BG_PROMPT_PRESETS[p])

    def _emit_ai_bg(self) -> None:
        self.on_generate_ai_bg(self.var_provider_display.get(), self.var_bg_prompt.get().strip())
