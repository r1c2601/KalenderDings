from __future__ import annotations

import threading
import tkinter as tk
from collections.abc import Callable
from pathlib import Path
from tkinter import colorchooser, filedialog, messagebox, simpledialog, ttk
from typing import Any

from PIL import Image, ImageTk

from kalenderdings.core.ai_providers.base import ImageRequest
from kalenderdings.core.ai_providers.registry import create_provider_from_config
from kalenderdings.core.renderer.collage_engine import COLLAGE_LAYOUTS
from kalenderdings.core.renderer.cutout import (
    local_rembg_cutout,
    magic_wand_cutout,
    removebg_api_cutout,
)
from kalenderdings.core.renderer.layer_engine import (
    BLEND_MODES,
    CROP_RATIOS,
    Layer,
    LayerDocument,
    LayerEngine,
)
from kalenderdings.core.renderer.textures import TEXTURE_PRESETS
from kalenderdings.core.settings_store import SettingsStore
from kalenderdings.gui.settings_dialog import SettingsDialog
from kalenderdings.gui.theme import PALETTE, apply_ultrachic_theme

BG_PROMPT_PRESETS: dict[str, str] = {
    "Sanftes Aquarell": "soft pastel watercolor background wash, clean paper texture, calm, no text",
    "Helles Holz": "warm light natural oak wood planks background, subtle grain, flat top view, no text",
    "Winter-Bokeh": "soft winter snow bokeh lights background, deep blue and warm gold glow, no text",
    "Abendlicht": "soft golden hour sunset sky gradient background, warm pastel clouds, calm, no text",
    "Herbstlaub-Rand": "minimalist soft cream parchment with subtle blurred autumn leaves at edges, no text",
}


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
            self, width=self.img_w, height=self.img_h, bg="#0b0f15", highlightthickness=1, highlightbackground=PALETTE["border"]
        )
        self.canvas.pack(expand=True, pady=8)
        self.canvas.bind("<ButtonPress-1>", self._on_press)
        self.canvas.bind("<B1-Motion>", self._on_drag)

        bot = ttk.Frame(self, padding=(12, 8))
        bot.pack(fill=tk.X)
        ttk.Label(bot, text="Mit gedrückter Maustaste Ausschnitt aufziehen.", foreground=PALETTE["fg_secondary"]).pack(
            side=tk.LEFT
        )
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


class CollageDialog(tk.Toplevel):
    """Ebenen- & Collage-Studio: Ebenen, Mischmodi, Zuschneiden, Zauberstab/KI-Freistellen, Pipette, Texturen & KI-BG."""

    def __init__(
        self,
        parent: tk.Misc,
        app_data_dir: Path,
        settings_store: SettingsStore,
        month_label: str,
        year: int,
        month: int,
        on_apply: Callable[[Path], None],
        on_settings_changed: Callable[[], None] | None = None,
    ) -> None:
        super().__init__(parent)
        self.title(f"KalenderDings – Collage & Ebenen-Studio ({month_label} {year})")
        self.geometry("1240x760")
        self.minsize(1060, 660)
        self.transient(parent)
        self.grab_set()
        apply_ultrachic_theme(self)

        self.app_data_dir = app_data_dir
        self.settings_store = settings_store
        self.year = year
        self.month = month
        self.on_apply = on_apply
        self.on_settings_changed = on_settings_changed

        settings = self.settings_store.load()
        col_cfg = settings.get("collage", {})

        self.doc = LayerDocument(
            width=1600,
            height=1200,
            bg_color=str(col_cfg.get("default_bg_color", "#161e2a")),
            bg_texture=str(col_cfg.get("default_texture", "none")),
        )
        self.selected_layer_idx: int | None = None
        self._preview_pil: Image.Image | None = None
        self._preview_photo: ImageTk.PhotoImage | None = None
        self._preview_rect: tuple[int, int, int, int] = (0, 0, 1, 1)
        self._canvas_tool: str = "none"  # "none" | "pipette_bg" | "pipette_border" | "wand"

        self.var_layout = tk.StringVar(value=str(col_cfg.get("default_layout", "grid_2x2")))
        self.var_texture = tk.StringVar(value=self.doc.bg_texture)
        self.var_bg_preset = tk.StringVar(value="Sanftes Aquarell")
        self.var_bg_prompt = tk.StringVar(value=BG_PROMPT_PRESETS["Sanftes Aquarell"])
        self.var_provider_display = tk.StringVar(value="")
        self.var_status = tk.StringVar(
            value="Füge Fotos oder Text-Ebenen hinzu – oder wähle ein Layout-Preset."
        )

        # Layer property vars
        self.var_l_visible = tk.BooleanVar(value=True)
        self.var_l_opacity = tk.IntVar(value=100)
        self.var_l_blend = tk.StringVar(value="normal")
        self.var_l_x = tk.IntVar(value=50)
        self.var_l_y = tk.IntVar(value=50)
        self.var_l_scale = tk.IntVar(value=45)
        self.var_l_rot = tk.IntVar(value=0)
        self.var_l_border = tk.IntVar(value=8)
        self.var_l_shadow = tk.BooleanVar(value=True)
        self.var_l_polaroid = tk.BooleanVar(value=False)
        self.var_l_caption = tk.StringVar(value="")

        self._provider_map: dict[str, dict[str, Any]] = {}
        self._build_ui()
        self._reload_providers()
        self._refresh_preview()

    def _build_ui(self) -> None:
        # Topbar mit Zahnrad oben rechts
        top = ttk.Frame(self, padding=(12, 8))
        top.pack(side=tk.TOP, fill=tk.X)
        ttk.Label(top, text="Collage & Ebenen-Studio", style="Header.TLabel").pack(side=tk.LEFT)
        ttk.Label(
            top,
            text="  |  Ebenen • Zuschneiden • Freistellen • Pipette • Texturen • KI-Hintergrund",
            foreground=PALETTE["fg_secondary"],
        ).pack(side=tk.LEFT)
        ttk.Button(
            top,
            text="⚙",
            style="Gear.TButton",
            width=3,
            command=lambda: self._open_settings("collage"),
        ).pack(side=tk.RIGHT)

        # Footer
        footer = ttk.Frame(self, padding=(12, 8))
        footer.pack(side=tk.BOTTOM, fill=tk.X)
        ttk.Label(footer, textvariable=self.var_status, foreground=PALETTE["fg_secondary"]).pack(
            side=tk.LEFT
        )
        ttk.Button(footer, text="Abbrechen", command=self.destroy).pack(side=tk.RIGHT, padx=(6, 0))
        ttk.Button(
            footer,
            text="Collage für diesen Monat übernehmen",
            style="Accent.TButton",
            command=self._apply_collage,
        ).pack(side=tk.RIGHT)

        # 3-Spalten-Studio
        body = ttk.Frame(self, padding=(12, 4))
        body.pack(fill=tk.BOTH, expand=True)
        body.columnconfigure(0, weight=0, minsize=310)
        body.columnconfigure(1, weight=1)
        body.columnconfigure(2, weight=0, minsize=295)
        body.rowconfigure(0, weight=1)

        self._build_left_layers(body)
        self._build_center_canvas(body)
        self._build_right_bg_and_presets(body)

    def _build_left_layers(self, parent: ttk.Frame) -> None:
        left = ttk.Frame(parent)
        left.grid(row=0, column=0, sticky=tk.NSEW, padx=(0, 8))

        # Ebenen-Liste
        lf_list = ttk.LabelFrame(left, text="Ebenen (oben = Vordergrund)", padding=8)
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
        self.lst_layers.bind("<<ListboxSelect>>", self._on_layer_select)

        r1 = ttk.Frame(lf_list, style="Card.TFrame")
        r1.pack(fill=tk.X, pady=(0, 4))
        ttk.Button(r1, text="+ Fotos…", style="Accent.TButton", command=self._add_photo_layers).pack(
            side=tk.LEFT, padx=(0, 4)
        )
        ttk.Button(r1, text="+ Text", command=self._add_text_layer).pack(side=tk.LEFT, padx=(0, 4))
        ttk.Button(r1, text="👁", width=3, command=self._toggle_visibility).pack(side=tk.LEFT, padx=2)
        ttk.Button(r1, text="▲", width=3, command=lambda: self._move_layer(1)).pack(side=tk.LEFT, padx=2)
        ttk.Button(r1, text="▼", width=3, command=lambda: self._move_layer(-1)).pack(side=tk.LEFT, padx=2)
        ttk.Button(r1, text="✕", width=3, style="Danger.TButton", command=self._delete_layer).pack(
            side=tk.RIGHT
        )

        # Werkzeuge für aktive Ebene
        lf_tools = ttk.LabelFrame(left, text="Werkzeuge (aktive Ebene)", padding=8)
        lf_tools.pack(fill=tk.X, pady=(0, 8))

        t1 = ttk.Frame(lf_tools, style="Card.TFrame")
        t1.pack(fill=tk.X, pady=(0, 4))
        ttk.Button(t1, text="✂ Zuschneiden…", command=self._crop_layer).pack(
            side=tk.LEFT, fill=tk.X, expand=True, padx=(0, 4)
        )
        ttk.Button(t1, text="🪄 Auto-Freistellen", style="Amber.TButton", command=self._auto_cutout_layer).pack(
            side=tk.LEFT, fill=tk.X, expand=True
        )

        t2 = ttk.Frame(lf_tools, style="Card.TFrame")
        t2.pack(fill=tk.X)
        ttk.Button(
            t2, text="🪄 Zauberstab-Klick", command=lambda: self._activate_tool("wand")
        ).pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(0, 4))
        ttk.Button(t2, text="Original zurück", command=self._reset_cutout).pack(
            side=tk.LEFT, fill=tk.X, expand=True
        )

        # Ebenen-Einstellungen
        lf_prop = ttk.LabelFrame(left, text="Ebenen-Einstellungen", padding=8)
        lf_prop.pack(fill=tk.BOTH, expand=True)

        ttk.Label(lf_prop, text="Deckkraft (%):", style="Card.TLabel").grid(row=0, column=0, sticky=tk.W, pady=2)
        ttk.Scale(
            lf_prop,
            from_=0,
            to=100,
            variable=self.var_l_opacity,
            command=lambda _v: self._apply_layer_props(),
        ).grid(row=0, column=1, sticky=tk.EW, padx=(6, 0), pady=2)

        ttk.Label(lf_prop, text="Mischmodus:", style="Card.TLabel").grid(row=1, column=0, sticky=tk.W, pady=2)
        cmb_bl = ttk.Combobox(
            lf_prop,
            textvariable=self.var_l_blend,
            values=list(BLEND_MODES.keys()),
            state="readonly",
            width=14,
        )
        cmb_bl.grid(row=1, column=1, sticky=tk.EW, padx=(6, 0), pady=2)
        cmb_bl.bind("<<ComboboxSelected>>", lambda _e: self._apply_layer_props())

        ttk.Label(lf_prop, text="Position X / Y (%):", style="Card.TLabel").grid(row=2, column=0, sticky=tk.W, pady=2)
        xy_fr = ttk.Frame(lf_prop, style="Card.TFrame")
        xy_fr.grid(row=2, column=1, sticky=tk.EW, padx=(6, 0), pady=2)
        ttk.Spinbox(xy_fr, from_=0, to=100, textvariable=self.var_l_x, width=5, command=self._apply_layer_props).pack(
            side=tk.LEFT, padx=(0, 4)
        )
        ttk.Spinbox(xy_fr, from_=0, to=100, textvariable=self.var_l_y, width=5, command=self._apply_layer_props).pack(
            side=tk.LEFT
        )

        ttk.Label(lf_prop, text="Größe (%) / Dreh°:", style="Card.TLabel").grid(row=3, column=0, sticky=tk.W, pady=2)
        sr_fr = ttk.Frame(lf_prop, style="Card.TFrame")
        sr_fr.grid(row=3, column=1, sticky=tk.EW, padx=(6, 0), pady=2)
        ttk.Spinbox(sr_fr, from_=10, to=120, textvariable=self.var_l_scale, width=5, command=self._apply_layer_props).pack(
            side=tk.LEFT, padx=(0, 4)
        )
        ttk.Spinbox(sr_fr, from_=-45, to=45, textvariable=self.var_l_rot, width=5, command=self._apply_layer_props).pack(
            side=tk.LEFT
        )

        ttk.Label(lf_prop, text="Rahmen (px):", style="Card.TLabel").grid(row=4, column=0, sticky=tk.W, pady=2)
        br_fr = ttk.Frame(lf_prop, style="Card.TFrame")
        br_fr.grid(row=4, column=1, sticky=tk.EW, padx=(6, 0), pady=2)
        ttk.Spinbox(br_fr, from_=0, to=30, textvariable=self.var_l_border, width=5, command=self._apply_layer_props).pack(
            side=tk.LEFT, padx=(0, 4)
        )
        ttk.Button(br_fr, text="Farbe", command=self._pick_layer_color).pack(side=tk.LEFT, padx=(0, 2))
        ttk.Button(br_fr, text="🧪", width=3, command=lambda: self._activate_tool("pipette_border")).pack(
            side=tk.LEFT
        )

        chk_fr = ttk.Frame(lf_prop, style="Card.TFrame")
        chk_fr.grid(row=5, column=0, columnspan=2, sticky=tk.W, pady=4)
        ttk.Checkbutton(chk_fr, text="Schatten", variable=self.var_l_shadow, command=self._apply_layer_props).pack(
            side=tk.LEFT, padx=(0, 10)
        )
        ttk.Checkbutton(chk_fr, text="Polaroid-Rand", variable=self.var_l_polaroid, command=self._apply_layer_props).pack(
            side=tk.LEFT
        )

        ttk.Label(lf_prop, text="Polaroid / Text:", style="Card.TLabel").grid(row=6, column=0, sticky=tk.W, pady=2)
        ent_cap = ttk.Entry(lf_prop, textvariable=self.var_l_caption)
        ent_cap.grid(row=6, column=1, sticky=tk.EW, padx=(6, 0), pady=2)
        ent_cap.bind("<Return>", lambda _e: self._apply_layer_props())
        ent_cap.bind("<FocusOut>", lambda _e: self._apply_layer_props())

        lf_prop.columnconfigure(1, weight=1)

    def _build_center_canvas(self, parent: ttk.Frame) -> None:
        center = ttk.LabelFrame(parent, text="Live-Vorschau (Klick für Pipette / Zauberstab)", padding=8)
        center.grid(row=0, column=1, sticky=tk.NSEW, padx=4)
        self.canvas = tk.Canvas(center, bg="#0b0f15", highlightthickness=0)
        self.canvas.pack(fill=tk.BOTH, expand=True)
        self.canvas.bind("<Configure>", lambda _e: self._refresh_preview())
        self.canvas.bind("<Button-1>", self._on_canvas_click)

    def _build_right_bg_and_presets(self, parent: ttk.Frame) -> None:
        right = ttk.Frame(parent)
        right.grid(row=0, column=2, sticky=tk.NSEW, padx=(8, 0))

        # 1-Klick Layout-Presets
        lf_lay = ttk.LabelFrame(right, text="Layout-Presets (1-Klick Anordnung)", padding=8)
        lf_lay.pack(fill=tk.X, pady=(0, 8))

        layout_labels = [f"{k} | {v}" for k, v in COLLAGE_LAYOUTS.items()]
        self.var_layout_display = tk.StringVar(value=layout_labels[0])
        ttk.Combobox(
            lf_lay, textvariable=self.var_layout_display, values=layout_labels, state="readonly"
        ).pack(fill=tk.X, pady=(0, 6))
        ttk.Button(lf_lay, text="Layout anwenden", command=self._apply_preset).pack(fill=tk.X)

        # Hintergrund: Farbe + Offline-Textur + Pipette
        lf_tex = ttk.LabelFrame(right, text="Hintergrund & Offline-Texturen", padding=8)
        lf_tex.pack(fill=tk.X, pady=(0, 8))

        ttk.Label(lf_tex, text="Textur (offline, einfärbbar):", style="Card.TLabel").pack(anchor=tk.W)
        tex_labels = [f"{k} | {v}" for k, v in TEXTURE_PRESETS.items()]
        self.var_tex_display = tk.StringVar(value=tex_labels[0])
        cmb_tex = ttk.Combobox(
            lf_tex, textvariable=self.var_tex_display, values=tex_labels, state="readonly"
        )
        cmb_tex.pack(fill=tk.X, pady=(2, 6))
        cmb_tex.bind("<<ComboboxSelected>>", self._on_texture_change)

        c_row = ttk.Frame(lf_tex, style="Card.TFrame")
        c_row.pack(fill=tk.X)
        ttk.Button(c_row, text="Farbe wählen…", command=self._pick_bg_color).pack(
            side=tk.LEFT, fill=tk.X, expand=True, padx=(0, 4)
        )
        ttk.Button(
            c_row, text="🧪 Pipette", command=lambda: self._activate_tool("pipette_bg")
        ).pack(side=tk.RIGHT)

        # Optionaler KI-Hintergrund
        lf_ai = ttk.LabelFrame(right, text="Optional: KI-Hintergrund", padding=8)
        lf_ai.pack(fill=tk.X)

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
        cmb_pr.bind("<<ComboboxSelected>>", self._on_bg_preset_change)

        ttk.Label(lf_ai, text="Prompt:", style="Card.TLabel").pack(anchor=tk.W)
        ttk.Entry(lf_ai, textvariable=self.var_bg_prompt).pack(fill=tk.X, pady=(2, 6))

        b_row = ttk.Frame(lf_ai, style="Card.TFrame")
        b_row.pack(fill=tk.X)
        self.btn_ai_bg = ttk.Button(
            b_row, text="KI-Hintergrund", style="Accent.TButton", command=self._generate_ai_bg
        )
        self.btn_ai_bg.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(0, 4))
        ttk.Button(b_row, text="Reset", command=self._clear_bg_image).pack(side=tk.RIGHT)

    def _reload_providers(self) -> None:
        settings = self.settings_store.load()
        providers = settings.get("ai_providers", [])
        default_id = settings.get("default_provider", "pollinations")
        self._provider_map.clear()
        labels: list[str] = []
        default_label = ""
        for p in providers:
            if not p.get("enabled", True):
                continue
            label = f"{p['name']}"
            self._provider_map[label] = p
            labels.append(label)
            if p.get("id") == default_id:
                default_label = label
        self.cmb_ai_prov.configure(values=labels)
        if default_label:
            self.var_provider_display.set(default_label)
        elif labels:
            self.var_provider_display.set(labels[0])

    def _open_settings(self, section: str = "collage") -> None:
        def _after() -> None:
            self._reload_providers()
            if self.on_settings_changed:
                self.on_settings_changed()

        SettingsDialog(self, self.settings_store, initial_section=section, on_saved=_after)

    # --- Layer Operations ---
    def _add_photo_layers(self) -> None:
        paths = filedialog.askopenfilenames(
            title="Fotos hinzufügen",
            filetypes=[("Bilder", "*.jpg *.jpeg *.png *.webp *.bmp"), ("Alle Dateien", "*.*")],
            parent=self,
        )
        if not paths:
            return
        for p in paths:
            path = Path(p)
            self.doc.layers.append(Layer(name=path.name, kind="image", image_path=path))
        self.selected_layer_idx = len(self.doc.layers) - 1
        self._apply_preset()

    def _add_text_layer(self) -> None:
        txt = simpledialog.askstring(
            "Text-Ebene hinzufügen", "Text eingeben:", initialvalue="Unvergessliche Momente", parent=self
        )
        if not txt or not txt.strip():
            return
        lay = Layer(
            name=f"Text: {txt.strip()[:16]}",
            kind="text",
            text=txt.strip(),
            x_rel=0.5,
            y_rel=0.90,
            font_size=54,
            text_color="#ffffff",
            shadow=True,
        )
        self.doc.layers.append(lay)
        self.selected_layer_idx = len(self.doc.layers) - 1
        self._refresh_layer_list()
        self._sync_props_from_selected()
        self._refresh_preview()

    def _refresh_layer_list(self) -> None:
        self.lst_layers.delete(0, tk.END)
        # Zeige oberste Ebene zuerst in der Liste
        for real_idx in range(len(self.doc.layers) - 1, -1, -1):
            lay = self.doc.layers[real_idx]
            eye = "👁" if lay.visible else "—"
            icon = "T" if lay.kind == "text" else ("✂" if lay.processed_path else "🖼")
            self.lst_layers.insert(tk.END, f"{eye} [{icon}] {lay.name}")
        if self.selected_layer_idx is not None and 0 <= self.selected_layer_idx < len(self.doc.layers):
            list_idx = len(self.doc.layers) - 1 - self.selected_layer_idx
            self.lst_layers.selection_set(list_idx)

    def _on_layer_select(self, _e=None) -> None:
        sel = self.lst_layers.curselection()
        if not sel:
            return
        list_idx = sel[0]
        self.selected_layer_idx = len(self.doc.layers) - 1 - list_idx
        self._sync_props_from_selected()

    def _get_selected_layer(self) -> Layer | None:
        if self.selected_layer_idx is None:
            return None
        if 0 <= self.selected_layer_idx < len(self.doc.layers):
            return self.doc.layers[self.selected_layer_idx]
        return None

    def _sync_props_from_selected(self) -> None:
        lay = self._get_selected_layer()
        if not lay:
            return
        self.var_l_visible.set(lay.visible)
        self.var_l_opacity.set(int(lay.opacity * 100))
        self.var_l_blend.set(lay.blend_mode)
        self.var_l_x.set(int(lay.x_rel * 100))
        self.var_l_y.set(int(lay.y_rel * 100))
        self.var_l_scale.set(int(lay.width_rel * 100))
        self.var_l_rot.set(int(lay.rotation))
        self.var_l_border.set(int(lay.border_px))
        self.var_l_shadow.set(lay.shadow)
        self.var_l_polaroid.set(lay.polaroid_style)
        self.var_l_caption.set(lay.text if lay.kind == "text" else lay.polaroid_caption)

    def _apply_layer_props(self) -> None:
        lay = self._get_selected_layer()
        if not lay:
            return
        lay.opacity = max(0.0, min(1.0, self.var_l_opacity.get() / 100.0))
        lay.blend_mode = self.var_l_blend.get()
        lay.x_rel = max(0.0, min(1.0, self.var_l_x.get() / 100.0))
        lay.y_rel = max(0.0, min(1.0, self.var_l_y.get() / 100.0))
        lay.width_rel = max(0.08, min(1.5, self.var_l_scale.get() / 100.0))
        lay.rotation = float(self.var_l_rot.get())
        lay.border_px = max(0, int(self.var_l_border.get()))
        lay.shadow = bool(self.var_l_shadow.get())
        lay.polaroid_style = bool(self.var_l_polaroid.get())
        if lay.kind == "text":
            lay.text = self.var_l_caption.get()
        else:
            lay.polaroid_caption = self.var_l_caption.get()
        self._refresh_preview()

    def _toggle_visibility(self) -> None:
        lay = self._get_selected_layer()
        if not lay:
            return
        lay.visible = not lay.visible
        self._refresh_layer_list()
        self._refresh_preview()

    def _move_layer(self, delta: int) -> None:
        if self.selected_layer_idx is None:
            return
        idx = self.selected_layer_idx
        new_idx = idx + delta
        if 0 <= new_idx < len(self.doc.layers):
            self.doc.layers[idx], self.doc.layers[new_idx] = (
                self.doc.layers[new_idx],
                self.doc.layers[idx],
            )
            self.selected_layer_idx = new_idx
            self._refresh_layer_list()
            self._refresh_preview()

    def _delete_layer(self) -> None:
        if self.selected_layer_idx is None:
            return
        self.doc.layers.pop(self.selected_layer_idx)
        self.selected_layer_idx = len(self.doc.layers) - 1 if self.doc.layers else None
        self._refresh_layer_list()
        self._sync_props_from_selected()
        self._refresh_preview()

    # --- Tools: Crop, Cutout, Pipette ---
    def _crop_layer(self) -> None:
        lay = self._get_selected_layer()
        if not lay or lay.kind != "image" or not lay.active_image_path():
            messagebox.showinfo("Hinweis", "Bitte zuerst eine Foto-Ebene auswählen.", parent=self)
            return

        def _done(box: tuple[float, float, float, float]) -> None:
            lay.crop_box = box
            self.var_status.set(f"Zuschnitt für '{lay.name}' übernommen.")
            self._refresh_preview()

        CropDialog(self, lay.active_image_path(), lay.crop_box, _done)  # type: ignore[arg-type]

    def _auto_cutout_layer(self, seed_rel: list[tuple[float, float]] | None = None) -> None:
        lay = self._get_selected_layer()
        if not lay or lay.kind != "image" or not lay.image_path:
            messagebox.showinfo("Hinweis", "Bitte zuerst eine Foto-Ebene auswählen.", parent=self)
            return

        col_cfg = self.settings_store.load().get("collage", {})
        mode = str(col_cfg.get("cutout_mode", "magic_wand"))
        tol = int(col_cfg.get("magic_wand_tolerance", 36))
        feather = int(col_cfg.get("magic_wand_feather", 2))
        removebg_key = str(col_cfg.get("removebg_api_key", ""))

        self.var_status.set(f"Freistellen aktiv ({mode})…")

        def worker() -> None:
            try:
                if mode == "removebg_api" and seed_rel is None:
                    out_im = removebg_api_cutout(lay.image_path, removebg_key)  # type: ignore[arg-type]
                elif mode == "local_rembg" and seed_rel is None:
                    out_im = local_rembg_cutout(lay.image_path)  # type: ignore[arg-type]
                else:
                    out_im = magic_wand_cutout(
                        lay.image_path,  # type: ignore[arg-type]
                        seed_points_rel=seed_rel,
                        tolerance=tol,
                        feather_px=feather,
                    )
                out_file = self.app_data_dir / "images" / f"cutout_{lay.id}.png"
                out_im.save(out_file, format="PNG")
                self.after(0, lambda: self._on_cutout_done(lay, out_file, None))
            except Exception as exc:
                err = str(exc)
                self.after(0, lambda: self._on_cutout_done(lay, None, err))

        threading.Thread(target=worker, daemon=True).start()

    def _on_cutout_done(self, lay: Layer, out_file: Path | None, error: str | None) -> None:
        if error:
            self.var_status.set("Freistellen fehlgeschlagen.")
            messagebox.showwarning("Freistellen-Hinweis", error, parent=self)
            return
        if out_file:
            lay.processed_path = out_file
            self.var_status.set(f"Ebene '{lay.name}' freigestellt.")
            self._refresh_layer_list()
            self._refresh_preview()

    def _reset_cutout(self) -> None:
        lay = self._get_selected_layer()
        if not lay:
            return
        lay.processed_path = None
        lay.crop_box = (0.0, 0.0, 1.0, 1.0)
        self.var_status.set(f"Ebene '{lay.name}' auf Original zurückgesetzt.")
        self._refresh_layer_list()
        self._refresh_preview()

    def _activate_tool(self, tool: str) -> None:
        self._canvas_tool = tool
        if tool == "pipette_bg":
            self.var_status.set("🧪 Pipette aktiv: Klicke in die Vorschau, um die Hintergrundfarbe aufzunehmen.")
        elif tool == "pipette_border":
            self.var_status.set("🧪 Pipette aktiv: Klicke in die Vorschau, um Rahmen-/Textfarbe aufzunehmen.")
        elif tool == "wand":
            self.var_status.set("🪄 Zauberstab aktiv: Klicke auf die Hintergrundfarbe im gewählten Foto.")
        self.canvas.configure(cursor="crosshair")

    def _on_canvas_click(self, event: tk.Event) -> None:
        if self._canvas_tool == "none" or self._preview_pil is None:
            return
        rx0, ry0, rw, rh = self._preview_rect
        rel_x = (event.x - rx0) / max(float(rw), 1.0)
        rel_y = (event.y - ry0) / max(float(rh), 1.0)
        if not (0.0 <= rel_x <= 1.0 and 0.0 <= rel_y <= 1.0):
            return

        tool = self._canvas_tool
        self._canvas_tool = "none"
        self.canvas.configure(cursor="")

        if tool in ("pipette_bg", "pipette_border"):
            px_x = max(0, min(self._preview_pil.width - 1, int(rel_x * self._preview_pil.width)))
            px_y = max(0, min(self._preview_pil.height - 1, int(rel_y * self._preview_pil.height)))
            r, g, b = self._preview_pil.convert("RGB").getpixel((px_x, px_y))
            hex_col = f"#{r:02x}{g:02x}{b:02x}"
            if tool == "pipette_bg":
                self.doc.bg_color = hex_col
                self.doc.bg_image_path = None
                self.var_status.set(f"🧪 Hintergrundfarbe aufgenommen: {hex_col}")
            else:
                lay = self._get_selected_layer()
                if lay:
                    if lay.kind == "text":
                        lay.text_color = hex_col
                    else:
                        lay.border_color = hex_col
                    self.var_status.set(f"🧪 Ebenenfarbe aufgenommen: {hex_col}")
            self._refresh_preview()
        elif tool == "wand":
            self._auto_cutout_layer(seed_rel=[(rel_x, rel_y)])

    # --- Presets, Colors, Textures, AI BG ---
    def _apply_preset(self) -> None:
        raw = self.var_layout_display.get()
        key = raw.split("|", 1)[0].strip()
        LayerEngine.apply_layout_preset(self.doc, key, border_px=int(self.var_l_border.get()))
        self._refresh_layer_list()
        self._sync_props_from_selected()
        self._refresh_preview()

    def _on_texture_change(self, _e=None) -> None:
        raw = self.var_tex_display.get()
        self.doc.bg_texture = raw.split("|", 1)[0].strip()
        self.doc.bg_image_path = None
        self._refresh_preview()

    def _on_bg_preset_change(self, _e=None) -> None:
        preset = self.var_bg_preset.get()
        if preset in BG_PROMPT_PRESETS:
            self.var_bg_prompt.set(BG_PROMPT_PRESETS[preset])

    def _pick_bg_color(self) -> None:
        chosen = colorchooser.askcolor(initialcolor=self.doc.bg_color, parent=self)
        if chosen and chosen[1]:
            self.doc.bg_color = chosen[1]
            self.doc.bg_image_path = None
            self._refresh_preview()

    def _pick_layer_color(self) -> None:
        lay = self._get_selected_layer()
        if not lay:
            return
        init = lay.text_color if lay.kind == "text" else lay.border_color
        chosen = colorchooser.askcolor(initialcolor=init, parent=self)
        if chosen and chosen[1]:
            if lay.kind == "text":
                lay.text_color = chosen[1]
            else:
                lay.border_color = chosen[1]
            self._refresh_preview()

    def _clear_bg_image(self) -> None:
        self.doc.bg_image_path = None
        self.var_status.set("KI-Hintergrund entfernt.")
        self._refresh_preview()

    def _generate_ai_bg(self) -> None:
        label = self.var_provider_display.get()
        cfg = self._provider_map.get(label)
        if not cfg:
            messagebox.showwarning("Kein Anbieter", "Bitte KI-Anbieter im Zahnrad (⚙) prüfen.", parent=self)
            return
        try:
            provider = create_provider_from_config(cfg)
        except Exception as exc:
            if messagebox.askyesno(
                "KI-Anmeldung nötig",
                f"{exc}\n\nEinstellungen (⚙) jetzt direkt öffnen?",
                parent=self,
            ):
                self._open_settings("ai")
            return

        prompt = self.var_bg_prompt.get().strip() or "soft watercolor background, no text"
        req = ImageRequest(prompt=prompt, width=1280, height=960)
        self.btn_ai_bg.configure(state=tk.DISABLED)
        self.var_status.set(f"Generiere KI-Hintergrund via {cfg['name']}…")

        def worker() -> None:
            try:
                res = provider.generate(req)
                out = self.app_data_dir / "images" / f"collage_bg_{self.year}_{self.month:02d}.jpg"
                out.write_bytes(res.image_bytes)
                self.after(0, lambda: self._on_bg_done(out, None))
            except Exception as exc:
                err = str(exc)
                self.after(0, lambda: self._on_bg_done(None, err))

        threading.Thread(target=worker, daemon=True).start()

    def _on_bg_done(self, path: Path | None, error: str | None) -> None:
        self.btn_ai_bg.configure(state=tk.NORMAL)
        if error:
            self.var_status.set("KI-Hintergrund fehlgeschlagen.")
            messagebox.showerror("KI-Fehler", error, parent=self)
            return
        if path:
            self.doc.bg_image_path = path
            self.var_status.set("KI-Hintergrund aktiv!")
            self._refresh_preview()

    def _refresh_preview(self) -> None:
        self.canvas.delete("all")
        cw = max(self.canvas.winfo_width(), 420)
        ch = max(self.canvas.winfo_height(), 320)

        if not self.doc.layers and self.doc.bg_texture == "none" and not self.doc.bg_image_path:
            self.canvas.create_text(
                cw / 2,
                ch / 2,
                text="Links '+ Fotos…' oder '+ Text' klicken,\num Ebenen im Studio zu gestalten.",
                fill=PALETTE["fg_muted"],
                justify=tk.CENTER,
                font=("Segoe UI", 10),
            )
            return

        try:
            rendered = LayerEngine.render_image(self.doc, target_width=760, target_height=570)
            disp = rendered.copy()
            disp.thumbnail((max(80, cw - 20), max(80, ch - 20)))
            self._preview_pil = disp
            self._preview_photo = ImageTk.PhotoImage(disp)
            rx0 = (cw - disp.width) // 2
            ry0 = (ch - disp.height) // 2
            self._preview_rect = (rx0, ry0, disp.width, disp.height)
            self.canvas.create_image(rx0, ry0, anchor=tk.NW, image=self._preview_photo)
        except Exception as exc:
            self.canvas.create_text(cw / 2, ch / 2, text=str(exc), fill="#f87171")

    def _apply_collage(self) -> None:
        if not self.doc.layers:
            messagebox.showwarning("Keine Ebenen", "Bitte zuerst mindestens ein Foto hinzufügen.", parent=self)
            return
        try:
            jpg_bytes = LayerEngine.render_jpeg_bytes(self.doc, target_width=2000, target_height=1500)
            out = self.app_data_dir / "images" / f"collage_{self.year}_{self.month:02d}.jpg"
            out.write_bytes(jpg_bytes)
            self.on_apply(out)
            self.destroy()
        except Exception as exc:
            messagebox.showerror("Collage-Fehler", str(exc), parent=self)
