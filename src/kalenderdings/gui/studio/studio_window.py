from __future__ import annotations

import copy
import shutil
import threading
import tkinter as tk
import uuid
from collections.abc import Callable
from pathlib import Path
from tkinter import colorchooser, filedialog, messagebox, simpledialog, ttk
from typing import Any

from kalenderdings.core.ai_providers.base import ImageRequest
from kalenderdings.core.ai_providers.registry import create_provider_from_config
from kalenderdings.core.renderer.brush_engine import (
    apply_clone_stamp_stroke,
    apply_stroke_to_mask,
    apply_stroke_to_paint_layer,
    ensure_paint_canvas,
    ensure_white_mask,
    invert_mask,
)
from kalenderdings.core.renderer.cutout import (
    local_rembg_cutout,
    magic_wand_cutout,
    removebg_api_cutout,
)
from PIL import Image, ImageChops, ImageGrab

from kalenderdings.core.renderer.fill_engine import (
    apply_fill_to_paint_layer,
    apply_gradient_to_paint_layer,
)
from kalenderdings.core.renderer.layer_engine import Layer, LayerDocument, LayerEngine
from kalenderdings.core.renderer.palette_extractor import extract_dominant_colors
from kalenderdings.core.renderer.package_io import export_studio_flat, load_kdsd, save_kdsd
from kalenderdings.core.renderer.project_store import StudioProjectStore
from kalenderdings.core.renderer.selection_engine import (
    SelectionShape,
    apply_selection_to_mask,
    build_selection_mask_for_layer,
)
from kalenderdings.core.renderer.studio_templates import apply_studio_template
from kalenderdings.core.settings_store import SettingsStore
from kalenderdings.gui.settings_dialog import SettingsDialog
from kalenderdings.gui.splash import apply_window_icon
from kalenderdings.gui.studio.canvas_view import StudioCanvasView
from kalenderdings.gui.studio.crop_dialog import CropDialog
from kalenderdings.gui.studio.ps_options_bar import PSOptionsBar
from kalenderdings.gui.studio.ps_right_dock import PSRightDock
from kalenderdings.gui.studio.ps_toolbar import PSToolbar
from kalenderdings.gui.studio.studio_dialogs import (
    MultilineTextDialog,
    NewCanvasDialog,
    ShortcutsDialog,
)
from kalenderdings.gui.studio.video_frame_dialog import VideoFrameDialog
from kalenderdings.gui.theme import PALETTE, apply_ultrachic_theme


def attach_page_background_layer(doc: LayerDocument, image_path: Path, lock: bool = True) -> Layer:
    """Legt ein bestehendes Seitenbild unbeschnitten im Original-Seitenverhältnis als unterste Ebene 'Seiten-Hintergrund' an."""
    from PIL import Image as _PILImage

    doc.bg_image_path = None
    # Unbeschnitten einpassen: bei Bannern auf Hochkant-Deckblatt bleibt der transparente/dunkle Rest sichtbar statt abzuschneiden
    width_rel = 1.0
    height_rel: float | None = None
    try:
        with _PILImage.open(image_path) as im:
            iw, ih = im.size
        if iw > 0 and ih > 0 and doc.width > 0 and doc.height > 0:
            img_ratio = iw / float(ih)
            doc_ratio = doc.width / float(doc.height)
            if abs(img_ratio - doc_ratio) / max(doc_ratio, 0.01) <= 0.06:
                # Passt exakt zur Seite (z. B. DIN-Hochkant-Rückseite) -> vollflächig
                width_rel = 1.0
                height_rel = 1.0
                doc.bg_transparent = False
            elif img_ratio > doc_ratio:
                # Bild ist breiter als Arbeitsfläche (z. B. Banner auf Deckblatt) -> volle Breite, nichts abschneiden!
                width_rel = 1.0
                height_rel = None
            else:
                # Bild ist höher als Arbeitsfläche -> volle Höhe, nichts abschneiden!
                width_rel = max(0.1, min(1.0, (doc.height * img_ratio) / float(doc.width)))
                height_rel = None
    except Exception:
        width_rel = 1.0
        height_rel = None

    existing = next((l for l in doc.layers if l.name == "Seiten-Hintergrund"), None)
    if existing is not None:
        existing.image_path = image_path
        existing.processed_path = None
        existing.width_rel = width_rel
        existing.height_rel = height_rel
        return existing
    bg_lay = Layer(
        name="Seiten-Hintergrund",
        kind="image",
        image_path=image_path,
        x_rel=0.5,
        y_rel=0.5,
        width_rel=width_rel,
        height_rel=height_rel,
        border_px=0,
        shadow=False,
        locked=lock,
    )
    doc.layers.insert(0, bg_lay)
    return bg_lay


class CollageDialog(tk.Toplevel):
    """Eigenständiges, voll maximier- & ablegbares Photoshop2go-Studio (v1.1.2)."""

    def __init__(
        self,
        parent: tk.Misc,
        app_data_dir: Path,
        settings_store: SettingsStore,
        month_label: str,
        year: int,
        month: int,
        on_apply: Callable[[Path], None] | None,
        on_settings_changed: Callable[[], None] | None = None,
        side: str = "front",
        existing_page_image: Path | None = None,
        canvas_size: tuple[int, int] | None = None,
        standalone: bool = False,
    ) -> None:
        super().__init__(parent)
        self.side = side
        self.standalone = standalone or (on_apply is None)
        sw = max(960, self.winfo_screenwidth() - 60)
        sh = max(620, self.winfo_screenheight() - 90)
        win_w = min(1340, sw)
        win_h = min(820, sh)
        self.geometry(f"{win_w}x{win_h}+20+15")
        self.minsize(1120, 680)
        self.resizable(True, True)
        apply_ultrachic_theme(self)
        apply_window_icon(self)

        self.app_data_dir = app_data_dir
        self.settings_store = settings_store
        self.project_store = StudioProjectStore(app_data_dir / "projects")
        self.year = year
        self.month = month
        self.month_label = month_label
        self.on_apply = on_apply
        self.on_settings_changed = on_settings_changed
        self._is_fullscreen = False
        self._active_selection: SelectionShape | None = None
        self._transform_snapshot: LayerDocument | None = None
        self._copied_selection_path: Path | None = None

        doc_w, doc_h = canvas_size if canvas_size else (1600, 1200)
        self._pending_new_page_bg: Path | None = None

        loaded = None if self.standalone else self.project_store.load(year, month, side=side)
        if loaded is not None:
            self.doc = loaded
            init_msg = f"Projekt geladen ({len(loaded.layers)} Ebenen)"
            # Automatischer Format-Abgleich: altes Projekt (z. B. 4:3) an aktuelles Kalender-Seitenformat anpassen
            if canvas_size is not None:
                old_ratio = self.doc.width / max(float(self.doc.height), 1.0)
                new_ratio = doc_w / max(float(doc_h), 1.0)
                if abs(old_ratio - new_ratio) / max(new_ratio, 0.01) > 0.08:
                    self.doc.width = doc_w
                    self.doc.height = doc_h
                    init_msg = f"Format an Seite angepasst ({doc_w}×{doc_h} px)"
            if existing_page_image and existing_page_image.exists():
                is_own_export = existing_page_image.name.startswith(f"collage_{year}_{month:02d}")
                cur_bg = next((l for l in self.doc.layers if l.name in ("Seiten-Hintergrund", "KI-Hintergrund")), None)
                already_same = cur_bg is not None and cur_bg.image_path == existing_page_image
                if not is_own_export and not already_same:
                    self._pending_new_page_bg = existing_page_image
        else:
            col_cfg = self.settings_store.load().get("collage", {})
            def_tex = str(col_cfg.get("default_texture", "transparent"))
            self.doc = LayerDocument(
                width=doc_w,
                height=doc_h,
                bg_color=str(col_cfg.get("default_bg_color", "#161e2a")),
                bg_texture=def_tex,
                bg_transparent=(def_tex == "transparent"),
            )
            if not self.standalone and existing_page_image and existing_page_image.exists():
                attach_page_background_layer(self.doc, existing_page_image, lock=True)
                init_msg = f"Seitenbild übernommen ({doc_w}×{doc_h} px)"
            else:
                init_msg = f"Bereit ({doc_w}×{doc_h} px)"

        self.selected_layer_idx: int | None = len(self.doc.layers) - 1 if self.doc.layers else None
        self._undo_stack: list[LayerDocument] = []
        self._redo_stack: list[LayerDocument] = []
        self._provider_map: dict[str, dict[str, Any]] = {}
        self.var_status = tk.StringVar(value=init_msg)

        self._update_window_title()
        self._build_ui()
        self._reload_providers()
        self._sync_ui()
        self._bind_shortcuts()
        if self._pending_new_page_bg is not None:
            self.after(200, self._prompt_adopt_new_page_bg)

    def _update_window_title(self) -> None:
        ori_txt = "Hochkant" if self.doc.height > self.doc.width else ("Quadrat" if self.doc.width == self.doc.height else "Quer")
        if self.standalone:
            self.title(f"KalenderDings Studio – Freies Projekt ({self.doc.width}×{self.doc.height}, {ori_txt})")
        else:
            side_suffix = " (Rückseite)" if self.side == "back" else ""
            self.title(
                f"KalenderDings Studio – {self.month_label} {self.year}{side_suffix} ({self.doc.width}×{self.doc.height}, {ori_txt})"
            )

    def _build_ui(self) -> None:
        self.options_bar = PSOptionsBar(
            self,
            on_save_kdsd=self._save_kdsd_dialog,
            on_load_kdsd=self._load_kdsd_dialog,
            on_export_flat=self._export_flat_dialog,
            on_apply_template=self._apply_studio_template,
            on_apply_layout=self._apply_preset,
            on_zoom_change=self._on_options_zoom_change,
            on_grid_toggle=lambda g: self.canvas_view.set_show_grid(g),
            on_undo=self._undo,
            on_redo=self._redo,
            on_toggle_fullscreen=self._toggle_fullscreen,
            on_open_settings=lambda: self._open_settings("collage"),
            on_brush_size_change=self._set_brush_size,
            on_selection_keep=lambda: self._apply_selection_mask("keep_inside"),
            on_selection_hide=lambda: self._apply_selection_mask("hide_inside"),
            on_selection_clear=self._clear_selection,
            on_new_canvas=self._open_new_canvas_dialog,
            on_swap_orientation=self._swap_canvas_orientation,
            on_video_frame=self._open_video_frame_dialog,
            on_selection_invert=self._invert_selection,
            on_print_guides_toggle=lambda v: self.canvas_view.set_show_print_guides(v),
        )
        self.options_bar.pack(side=tk.TOP, fill=tk.X, padx=8, pady=(6, 4))

        # Kompakte Fußleiste: Links ⌨ Shortcuts + kurzer Status | Rechts Zoom-Regler + Speichern/Export + Schließen
        footer = ttk.Frame(self, padding=(8, 5))
        footer.pack(side=tk.BOTTOM, fill=tk.X)

        ttk.Button(
            footer, text="⌨ Shortcuts", style="Mini.TButton", command=self._open_shortcuts_popup
        ).pack(side=tk.LEFT, padx=(0, 8))

        self.lbl_status = ttk.Label(
            footer, textvariable=self.var_status, foreground=PALETTE["fg_secondary"], anchor=tk.W
        )
        self.lbl_status.pack(side=tk.LEFT, fill=tk.X, expand=True)

        ttk.Button(footer, text="Schließen", style="Mini.TButton", command=self.destroy).pack(
            side=tk.RIGHT, padx=(6, 0)
        )
        self.btn_primary_action = ttk.Button(
            footer,
            text="Flach exportieren…" if self.standalone else "Speichern & übernehmen",
            style="Accent.TButton",
            command=self._export_flat_dialog if self.standalone else self._apply_collage,
        )
        self.btn_primary_action.pack(side=tk.RIGHT, padx=(8, 0))

        # Word-Stil Zoom-Schieberegler am unteren Rand (25%–300% + Einpassen)
        self._zoom_syncing = False
        self.var_zoom_slider = tk.IntVar(value=100)
        self.var_zoom_lbl = tk.StringVar(value="Einp.")
        z_bar = ttk.Frame(footer)
        z_bar.pack(side=tk.RIGHT, padx=(6, 2))
        ttk.Button(z_bar, text="Einp.", style="Mini.TButton", width=5, command=self._zoom_fit).pack(
            side=tk.LEFT, padx=(0, 3)
        )
        ttk.Button(z_bar, text="−", style="Mini.TButton", width=2, command=lambda: self._step_zoom(-15)).pack(
            side=tk.LEFT
        )
        ttk.Scale(
            z_bar, from_=25, to=300, variable=self.var_zoom_slider, length=105, command=self._on_zoom_slider
        ).pack(side=tk.LEFT, padx=3)
        ttk.Button(z_bar, text="+", style="Mini.TButton", width=2, command=lambda: self._step_zoom(15)).pack(
            side=tk.LEFT
        )
        ttk.Label(z_bar, textvariable=self.var_zoom_lbl, width=5, anchor=tk.E, foreground=PALETTE["teal_bright"]).pack(
            side=tk.LEFT, padx=(3, 0)
        )

        workspace = ttk.Frame(self, padding=(8, 2, 8, 2))
        workspace.pack(fill=tk.BOTH, expand=True)

        self.toolbar = PSToolbar(
            workspace,
            on_tool_action=self._on_toolbar_action,
            on_pick_fg_color=self._pick_brush_color,
            on_pick_bg_color=self._pick_bg_color,
            on_swap_fg_bg=self._swap_fg_bg_colors,
        )
        self.toolbar.pack(side=tk.LEFT, fill=tk.Y, padx=(0, 8))

        self.right_dock = PSRightDock(
            workspace,
            initial_texture=self.doc.bg_texture,
            on_select_layer=self._select_layer,
            on_add_photos=self._add_photo_layers,
            on_add_empty=self._add_empty_layer,
            on_add_text=self._add_text_layer,
            on_duplicate_layer=self._duplicate_layer,
            on_toggle_lock=self._toggle_lock,
            on_toggle_vis=self._toggle_visibility,
            on_move_layer=self._move_layer,
            on_delete_layer=self._delete_layer,
            on_layer_props_changed=self._on_dock_props_changed,
            on_flip_h=self._flip_h,
            on_flip_v=self._flip_v,
            on_rotate_90=self._rotate_90,
            on_align=self._align_layer,
            on_pick_layer_color=self._pick_layer_color,
            on_pick_fill_color=self._pick_fill_color,
            on_pipette_layer_color=lambda: self._activate_canvas_tool("pipette_border"),
            on_texture_change=self._on_texture_change,
            on_pick_bg_color=self._pick_bg_color,
            on_toggle_bg_transparent=self._set_bg_transparent,
            on_pipette_bg_color=lambda: self._activate_canvas_tool("pipette_bg"),
            on_generate_ai_bg=self._generate_ai_bg,
            on_clear_ai_bg=self._clear_bg_image,
            on_pick_brush_color=self._pick_brush_color,
            on_add_mask=self._add_layer_mask,
            on_invert_mask=self._invert_layer_mask,
            on_remove_mask=self._remove_layer_mask,
            on_add_paint_layer=self._add_paint_layer,
            on_brush_size_changed=self._on_dock_brush_size,
            on_pick_stroke_color=lambda: self._pick_style_color("stroke_color"),
            on_pick_glow_color=lambda: self._pick_style_color("glow_color"),
            on_pick_grad1_color=lambda: self._pick_style_color("gradient_color1"),
            on_pick_grad2_color=lambda: self._pick_style_color("gradient_color2"),
            on_pick_shadow_color=lambda: self._pick_style_color("shadow_color"),
            on_toggle_vis_idx=self._toggle_visibility_idx,
            on_reorder_layer=self._reorder_layer,
            on_rename_layer=self._rename_layer,
            on_extract_palette=self._extract_doc_palette,
            on_pick_palette_color=self._apply_palette_color,
            on_toggle_before_after=self._toggle_before_after,
        )
        self.right_dock.pack(side=tk.RIGHT, fill=tk.Y, padx=(8, 0))

        self.canvas_view = StudioCanvasView(
            workspace,
            get_doc=lambda: self.doc,
            get_selected_idx=lambda: self.selected_layer_idx,
            on_select_layer=self._select_layer,
            on_before_change=self._push_undo,
            on_layer_changed=self._on_canvas_layer_changed,
            on_tool_click=self._on_canvas_tool_click,
            on_brush_stroke=self._on_brush_stroke,
            on_edit_text_layer=self._edit_text_layer_inline,
            get_brush_preview=lambda: (
                int(self.right_dock.var_brush_size.get()),
                self.right_dock.var_brush_color.get(),
            ),
            on_brush_size_delta=self._nudge_brush_size,
            get_selection=lambda: self._active_selection,
            on_selection_changed=self._on_selection_changed,
            on_clone_stroke=self._on_clone_stroke,
            on_clone_source_set=lambda pt: self.var_status.set(
                f"🩹 Quelle ({int(pt[0]*100)}%, {int(pt[1]*100)}%) gesetzt"
            ),
            on_zoom_synced=self._sync_zoom_controls,
            on_context_action=self._on_context_action,
            on_gradient_draw=self._on_gradient_draw,
            on_fill_click=self._on_fill_click,
        )
        self.canvas_view.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

    # --- Neue Arbeitsfläche, Hoch/Quer & Shortcuts-Popup ---
    def _open_shortcuts_popup(self) -> None:
        ShortcutsDialog(self)

    def _open_new_canvas_dialog(self) -> None:
        def _create(w: int, h: int, transparent: bool, detach: bool) -> None:
            self._push_undo()
            self.doc = LayerDocument(
                width=w,
                height=h,
                bg_color="#161e2a",
                bg_texture="transparent" if transparent else "none",
                bg_transparent=transparent,
            )
            self.selected_layer_idx = None
            self._active_selection = None
            if detach:
                self.standalone = True
                self.btn_primary_action.configure(text="Flach exportieren…", command=self._export_flat_dialog)
            self._update_window_title()
            self._zoom_fit()
            self.var_status.set(f"✨ Neue Arbeitsfläche ({w}×{h} px)")
            self._sync_ui()

        NewCanvasDialog(self, self.doc.width, self.doc.height, _create)

    def _swap_canvas_orientation(self) -> None:
        self._push_undo()
        self.doc.width, self.doc.height = self.doc.height, self.doc.width
        self._update_window_title()
        self.var_status.set(f"⇄ Format gedreht ({self.doc.width}×{self.doc.height} px)")
        self.canvas_view.refresh()

    def _on_context_action(self, action: str) -> None:
        if action == "transform":
            self._enter_free_transform()
        elif action == "duplicate":
            self._duplicate_layer()
        elif action == "bring_front":
            self._bring_to_front()
        elif action == "send_back":
            self._send_to_back()
        elif action == "add_mask":
            self._add_layer_mask()
        elif action == "toggle_lock":
            self._toggle_lock()
        elif action == "delete":
            self._delete_layer()
        elif action == "add_photo":
            self._add_photo_layers()
        elif action == "add_text":
            self._add_text_layer()
        elif action == "swap_ori":
            self._swap_canvas_orientation()
        elif action == "toggle_clip":
            self._toggle_clip_to_below()
        elif action == "merge_down":
            self._merge_layer_down()
        elif action == "export_layer_png":
            self._export_single_layer_png()
        elif action == "rename":
            if self.selected_layer_idx is not None:
                self._rename_layer(self.selected_layer_idx)

    def _bring_to_front(self) -> None:
        if self.selected_layer_idx is None or self.selected_layer_idx >= len(self.doc.layers) - 1:
            return
        self._push_undo()
        lay = self.doc.layers.pop(self.selected_layer_idx)
        self.doc.layers.append(lay)
        self.selected_layer_idx = len(self.doc.layers) - 1
        self._sync_ui()

    def _send_to_back(self) -> None:
        if self.selected_layer_idx is None or self.selected_layer_idx <= 0:
            return
        self._push_undo()
        lay = self.doc.layers.pop(self.selected_layer_idx)
        self.doc.layers.insert(0, lay)
        self.selected_layer_idx = 0
        self._sync_ui()

    # --- Adobe Strg+T Frei transformieren ---
    def _enter_free_transform(self) -> None:
        lay = self._get_selected_layer()
        if not lay:
            if self.doc.layers:
                self.selected_layer_idx = len(self.doc.layers) - 1
                lay = self.doc.layers[self.selected_layer_idx]
            else:
                return
        if lay.locked:
            self.var_status.set("🔒 Ebene gesperrt – zuerst entsperren.")
            return
        self._transform_snapshot = copy.deepcopy(self.doc)
        self._on_toolbar_action("select")
        self.var_status.set("↔ Frei transformieren (Enter = OK, Esc = Abbrechen)")
        self._sync_ui()

    def _confirm_free_transform(self) -> None:
        if self._transform_snapshot is not None:
            self._transform_snapshot = None
            self.var_status.set("✓ Transformation übernommen.")

    def _cancel_free_transform(self) -> bool:
        if self._transform_snapshot is not None:
            self.doc = self._transform_snapshot
            self._transform_snapshot = None
            self.var_status.set("✕ Transformation verworfen.")
            self._sync_ui()
            return True
        return False

    def _toggle_mask_mode_x(self, event: tk.Event) -> None:
        if self._is_text_input_focused(event):
            return
        cur = self.right_dock.current_brush_target()
        if cur == "mask_hide":
            self.right_dock.var_brush_target_display.set("mask_reveal | Maske: Einblenden (Weiß)")
            self.var_status.set("🎭 Maske: Einblenden (Weiß)")
        else:
            self.right_dock.var_brush_target_display.set("mask_hide | Maske: Ausblenden (Schwarz)")
            self.var_status.set("🎭 Maske: Ausblenden (Schwarz)")

    def _prompt_adopt_new_page_bg(self) -> None:
        img = self._pending_new_page_bg
        self._pending_new_page_bg = None
        if img is None or not img.exists():
            return
        if messagebox.askyesno(
            "Neues Seitenbild übernehmen?",
            f"Auf dieser Seite liegt ein neues Bild vor ({img.name}).\n\n"
            "Soll es als bearbeitbare Ebene 'Seiten-Hintergrund' nach ganz unten gelegt werden?\n"
            "(Deine bestehenden Texte & Ebenen darüber bleiben vollständig erhalten.)",
            parent=self,
        ):
            self._push_undo()
            attach_page_background_layer(self.doc, img, lock=True)
            self.var_status.set(f"🖼 '{img.name}' als Hintergrund übernommen.")
            self._sync_ui()

    def _on_space_down(self, event: tk.Event) -> None:
        if self._is_text_input_focused(event):
            return
        self.canvas_view.set_space_pan(True)

    def _on_space_up(self, _event: tk.Event) -> None:
        self.canvas_view.set_space_pan(False)

    def _zoom_fit(self) -> None:
        self._zoom_syncing = True
        try:
            self.var_zoom_slider.set(100)
            self.var_zoom_lbl.set("Einp.")
            self.options_bar.var_zoom.set("Einpassen")
        finally:
            self._zoom_syncing = False
        self.canvas_view.set_zoom_percent(None)

    def _step_zoom(self, delta: int) -> None:
        cur = int(self.var_zoom_slider.get())
        new_pct = max(25, min(300, cur + delta))
        self._sync_zoom_controls(new_pct)
        self.canvas_view.set_zoom_percent(new_pct)

    def _on_zoom_slider(self, _val: str) -> None:
        if self._zoom_syncing:
            return
        pct = max(25, min(300, int(round(float(self.var_zoom_slider.get())))))
        self.var_zoom_lbl.set(f"{pct}%")
        self.options_bar.var_zoom.set(f"{pct}%")
        self.canvas_view.set_zoom_percent(pct)

    def _on_options_zoom_change(self, label: str) -> None:
        if label == "Einpassen":
            self._zoom_fit()
            return
        try:
            pct = max(25, min(300, int(label.rstrip("%").strip())))
            self._sync_zoom_controls(pct)
            self.canvas_view.set_zoom_percent(pct)
        except ValueError:
            self._zoom_fit()

    def _sync_zoom_controls(self, pct: int) -> None:
        self._zoom_syncing = True
        try:
            self.var_zoom_slider.set(pct)
            self.var_zoom_lbl.set(f"{pct}%")
            self.options_bar.var_zoom.set(f"{pct}%")
        finally:
            self._zoom_syncing = False

    def _toggle_fullscreen(self) -> None:
        self._is_fullscreen = not self._is_fullscreen
        self.attributes("-fullscreen", self._is_fullscreen)

    def _bind_shortcuts(self) -> None:
        # Adobe-Photoshop-Standard-Shortcuts
        self.bind("<Control-z>", lambda _e: self._undo())
        self.bind("<Control-Z>", lambda _e: self._redo())
        self.bind("<Control-Shift-z>", lambda _e: self._redo())
        self.bind("<Control-Shift-Z>", lambda _e: self._redo())
        self.bind("<Control-y>", lambda _e: self._redo())
        self.bind("<Control-Y>", lambda _e: self._redo())

        self.bind("<Control-t>", lambda _e: self._enter_free_transform())
        self.bind("<Control-T>", lambda _e: self._enter_free_transform())
        self.bind("<Return>", lambda e: self._confirm_free_transform() if not self._is_text_input_focused(e) else None)

        self.bind("<Control-j>", lambda _e: self._duplicate_layer())
        self.bind("<Control-J>", lambda _e: self._duplicate_layer())
        self.bind("<Control-d>", lambda _e: self._clear_selection_or_layer())
        self.bind("<Control-D>", lambda _e: self._clear_selection_or_layer())
        self.bind("<Control-Shift-i>", lambda _e: self._invert_selection())
        self.bind("<Control-Shift-I>", lambda _e: self._invert_selection())
        self.bind("<Control-e>", lambda _e: self._merge_layer_down())
        self.bind("<Control-E>", lambda _e: self._merge_layer_down())
        self.bind("<Control-c>", self._on_copy_shortcut)
        self.bind("<Control-C>", self._on_copy_shortcut)
        self.bind("<Control-v>", self._on_paste_shortcut)
        self.bind("<Control-V>", self._on_paste_shortcut)

        # Adobe Zoom-Shortcuts
        self.bind("<Control-Key-0>", lambda _e: self._zoom_fit())
        self.bind("<Control-Key-1>", lambda _e: (self._sync_zoom_controls(100), self.canvas_view.set_zoom_percent(100)))
        self.bind("<Control-plus>", lambda _e: self._step_zoom(15))
        self.bind("<Control-equal>", lambda _e: self._step_zoom(15))
        self.bind("<Control-minus>", lambda _e: self._step_zoom(-15))

        self.bind("<F11>", lambda _e: self._toggle_fullscreen())
        self.bind("<KeyPress-space>", self._on_space_down)
        self.bind("<KeyRelease-space>", self._on_space_up)
        self.bind("<Escape>", lambda _e: self._on_escape_key())
        self.bind("<Delete>", lambda e: self._on_delete_key(e))
        self.bind("<BackSpace>", lambda e: self._on_delete_key(e))
        self.bind("<x>", self._toggle_mask_mode_x)

        self.bind("<plus>", lambda e: self._brush_key_delta(e, 4))
        self.bind("<minus>", lambda e: self._brush_key_delta(e, -4))
        self.bind("<bracketright>", lambda e: self._brush_key_delta(e, 4))
        self.bind("<bracketleft>", lambda e: self._brush_key_delta(e, -4))

        self.bind("<Left>", lambda e: self._nudge_selected(e, -1, 0))
        self.bind("<Right>", lambda e: self._nudge_selected(e, 1, 0))
        self.bind("<Up>", lambda e: self._nudge_selected(e, 0, -1))
        self.bind("<Down>", lambda e: self._nudge_selected(e, 0, 1))
        self.bind("<Shift-Left>", lambda e: self._nudge_selected(e, -10, 0))
        self.bind("<Shift-Right>", lambda e: self._nudge_selected(e, 10, 0))
        self.bind("<Shift-Up>", lambda e: self._nudge_selected(e, 0, -10))
        self.bind("<Shift-Down>", lambda e: self._nudge_selected(e, 0, 10))

        for key, tool in (
            ("v", "select"),
            ("m", "select_rect"),
            ("l", "select_lasso"),
            ("s", "clone"),
            ("g", "gradient_linear"),
            ("o", "add_photo"),
            ("n", "add_empty"),
            ("b", "brush"),
            ("e", "eraser"),
            ("c", "crop"),
            ("w", "wand"),
            ("t", "text"),
            ("i", "pipette_bg"),
        ):
            self.bind(f"<{key}>", lambda e, tk_key=tool: self._shortcut_dispatch(e, tk_key))

    def _is_text_input_focused(self, event: tk.Event) -> bool:
        return isinstance(event.widget, (tk.Entry, ttk.Entry, tk.Text, ttk.Spinbox, ttk.Combobox))

    def _nudge_selected(self, event: tk.Event, dx_px: int, dy_px: int) -> None:
        if self._is_text_input_focused(event):
            return
        lay = self._get_selected_layer()
        if not lay or lay.locked:
            return
        self._push_undo()
        lay.x_rel = max(0.0, min(1.0, lay.x_rel + dx_px / max(float(self.doc.width), 1.0)))
        lay.y_rel = max(0.0, min(1.0, lay.y_rel + dy_px / max(float(self.doc.height), 1.0)))
        self._on_canvas_layer_changed()

    def _clear_selection_or_layer(self) -> None:
        if self._active_selection is not None:
            self._clear_selection()
        elif self.selected_layer_idx is not None:
            self._select_layer(None)

    def _on_escape_key(self) -> None:
        if self._cancel_free_transform():
            return
        if self._is_fullscreen:
            self._toggle_fullscreen()
        elif self._active_selection is not None:
            self._clear_selection()
        elif self.selected_layer_idx is not None:
            self._select_layer(None)

    def _on_delete_key(self, event: tk.Event) -> None:
        if self._is_text_input_focused(event):
            return
        if self._active_selection is not None:
            self._apply_selection_mask("hide_inside")
        elif self.selected_layer_idx is not None:
            self._delete_layer()

    def _on_selection_changed(self, sel: SelectionShape | None) -> None:
        if sel is not None:
            sel.feather_px = self.options_bar.selection_feather_px()
            self._active_selection = sel
            self.var_status.set("Auswahl aktiv (Entf = Ausbl., Strg+D = Aufheben)")
        else:
            self._active_selection = None

    def _clear_selection(self) -> None:
        self._active_selection = None
        self.var_status.set("Auswahl aufgehoben.")
        self.canvas_view.refresh()

    def _apply_selection_mask(self, mode: str) -> None:
        if self._active_selection is None or not self._active_selection.is_valid():
            messagebox.showinfo(
                "Keine Auswahl", "Bitte zuerst mit Auswahl (M) oder Lasso (L) einen Bereich aufziehen.", parent=self
            )
            return
        lay = self._get_selected_layer()
        if not lay or lay.locked:
            messagebox.showinfo("Ebene wählen", "Bitte eine entsperrte Ebene auswählen.", parent=self)
            return
        self._push_undo()
        self._active_selection.feather_px = self.options_bar.selection_feather_px()
        if lay.mask_path is None or not lay.mask_path.exists():
            lay.mask_path = self.app_data_dir / "images" / f"mask_{lay.id}_{uuid.uuid4().hex[:6]}.png"
            ensure_white_mask(lay.mask_path, size=(1024, 1024))
        else:
            new_m = self.app_data_dir / "images" / f"mask_{lay.id}_{uuid.uuid4().hex[:6]}.png"
            shutil.copy2(lay.mask_path, new_m)
            lay.mask_path = new_m

        box = self.canvas_view.layer_box_rel(lay)
        apply_selection_to_mask(
            lay.mask_path,
            self._active_selection,
            layer_box_rel=box,
            mode=mode,
            doc_width=self.doc.width,
        )
        self._active_selection = None
        self.var_status.set(f"🎭 Auswahl {'freigestellt' if mode == 'keep_inside' else 'ausgeblendet'}.")
        self._sync_ui()

    def _on_clone_stroke(self, source_rel: tuple[float, float], points_rel: list[tuple[float, float]]) -> None:
        lay = self._get_selected_layer()
        if not lay or lay.locked or lay.kind != "image":
            self.var_status.set("🩹 Kopierstempel benötigt eine entsperrte Foto-Ebene.")
            return
        src_img = lay.active_image_path()
        if src_img is None or not src_img.exists():
            return
        self._push_undo()
        work_copy = self.app_data_dir / "images" / f"clone_{lay.id}_{uuid.uuid4().hex[:6]}.png"
        from PIL import Image as _PILImage

        with _PILImage.open(src_img) as im:
            im.convert("RGBA").save(work_copy, format="PNG")
        lay.processed_path = work_copy

        mapped_all, mw_doc, mh_doc = LayerEngine.map_canvas_points_to_layer_local(
            self.doc, lay, [source_rel, *points_rel]
        )
        src_local = mapped_all[0]
        local_pts = mapped_all[1:]
        offset_rel = (src_local[0] - local_pts[0][0], src_local[1] - local_pts[0][1])

        size_px = int(self.right_dock.var_brush_size.get())
        hardness = float(self.right_dock.var_brush_hardness.get()) / 100.0
        opacity = float(self.right_dock.var_brush_opacity.get()) / 100.0
        diam_x_rel = max(0.004, min(0.8, size_px / max(1.0, mw_doc)))
        diam_y_rel = max(0.004, min(0.8, size_px / max(1.0, mh_doc)))

        apply_clone_stamp_stroke(
            work_copy,
            local_pts,
            offset_rel=offset_rel,
            hardness=hardness,
            opacity=opacity,
            diam_x_rel=diam_x_rel,
            diam_y_rel=diam_y_rel,
        )
        self.var_status.set(f"🩹 Stempel auf '{lay.name}' angewendet.")
        self._sync_ui()

    def _pick_style_color(self, attr_name: str) -> None:
        lay = self._get_selected_layer()
        if not lay or lay.locked:
            return
        init = str(getattr(lay, attr_name, "#ffffff"))
        chosen = colorchooser.askcolor(initialcolor=init, parent=self)
        if chosen and chosen[1]:
            self._push_undo()
            setattr(lay, attr_name, chosen[1])
            self._sync_ui()

    def _shortcut_dispatch(self, event: tk.Event, tool_key: str) -> None:
        if self._is_text_input_focused(event):
            return
        self._on_toolbar_action(tool_key)

    def _on_toolbar_action(self, tool_key: str) -> None:
        if tool_key == "select":
            self.toolbar.set_active_tool("select")
            self.canvas_view.set_tool("select")
            self.options_bar.set_tool_badge("↖ Schieben (V)")
        elif tool_key == "brush":
            self.toolbar.set_active_tool("brush")
            self.canvas_view.set_tool("brush")
            self.options_bar.set_tool_badge("🖌 Pinsel (B)")
            self.var_status.set("🖌 Pinsel aktiv (X tauscht Masken-Modus)")
        elif tool_key == "eraser":
            self.toolbar.set_active_tool("eraser")
            self.canvas_view.set_tool("eraser")
            self.options_bar.set_tool_badge("🧽 Radierer (E)")
            self.var_status.set("🧽 Radierer aktiv (zerstörungsfreie Maske)")
        elif tool_key == "select_rect":
            self.toolbar.set_active_tool("select_rect")
            self.canvas_view.set_tool("select_rect")
            self.options_bar.set_tool_badge("▭ Rechteck (M)")
            self.var_status.set("▭ Rechteck-Auswahl aufziehen")
        elif tool_key == "select_ellipse":
            self.toolbar.set_active_tool("select_ellipse")
            self.canvas_view.set_tool("select_ellipse")
            self.options_bar.set_tool_badge("◯ Ellipse")
            self.var_status.set("◯ Ellipsen-Auswahl aufziehen")
        elif tool_key == "select_lasso":
            self.toolbar.set_active_tool("select_lasso")
            self.canvas_view.set_tool("select_lasso")
            self.options_bar.set_tool_badge("〰 Lasso (L)")
            self.var_status.set("〰 Lasso-Auswahl aufziehen")
        elif tool_key == "clone":
            self.toolbar.set_active_tool("clone")
            self.canvas_view.set_tool("clone")
            self.options_bar.set_tool_badge("🩹 Stempel (S)")
            self.var_status.set("🩹 Alt+Klick = Quelle, Ziehen = Stempeln")
        elif tool_key == "gradient_linear":
            self.toolbar.set_active_tool("gradient_linear")
            self.canvas_view.set_tool("gradient_linear")
            self.options_bar.set_tool_badge("🌈 Verlauf (G)")
            self.var_status.set("🌈 Linie ziehen = Linearer Verlauf (respektiert Auswahl)")
        elif tool_key == "gradient_radial":
            self.toolbar.set_active_tool("gradient_radial")
            self.canvas_view.set_tool("gradient_radial")
            self.options_bar.set_tool_badge("◎ Radial")
            self.var_status.set("◎ Von Mitte nach außen ziehen = Radialer Verlauf")
        elif tool_key == "fill_bucket":
            self.toolbar.set_active_tool("fill_bucket")
            self.canvas_view.set_tool("fill_bucket")
            self.options_bar.set_tool_badge("🪣 Fülleimer")
            self.var_status.set("🪣 Klick füllt mit Pinselfarbe (respektiert Auswahl)")
        elif tool_key == "add_photo":
            self._add_photo_layers()
        elif tool_key == "add_empty":
            self._add_empty_layer(shape="rect")
        elif tool_key == "add_ellipse_shape":
            self._add_empty_layer(shape="ellipse")
        elif tool_key == "crop":
            self._crop_layer()
        elif tool_key == "wand":
            self._activate_canvas_tool("wand")
        elif tool_key == "auto_cutout":
            self._auto_cutout_layer(None)
        elif tool_key == "text":
            self._add_text_layer()
        elif tool_key == "pipette_bg":
            self._activate_canvas_tool("pipette_bg")
        elif tool_key == "reset_cutout":
            self._reset_cutout()

    def _push_undo(self) -> None:
        snap = copy.deepcopy(self.doc)
        snap_dir = self.app_data_dir / "images" / "undo_snaps"
        snap_dir.mkdir(parents=True, exist_ok=True)
        for lay in snap.layers:
            if lay.mask_path and lay.mask_path.exists():
                dst = snap_dir / f"mask_{uuid.uuid4().hex[:8]}.png"
                shutil.copy2(lay.mask_path, dst)
                lay.mask_path = dst
            if lay.paint_path and lay.paint_path.exists():
                dst = snap_dir / f"paint_{uuid.uuid4().hex[:8]}.png"
                shutil.copy2(lay.paint_path, dst)
                lay.paint_path = dst
        self._undo_stack.append(snap)
        if len(self._undo_stack) > 30:
            self._undo_stack.pop(0)
        self._redo_stack.clear()

    def _undo(self) -> None:
        if not self._undo_stack:
            self.var_status.set("Nichts zum Rückgängigmachen.")
            return
        self._redo_stack.append(copy.deepcopy(self.doc))
        self.doc = self._undo_stack.pop()
        if self.selected_layer_idx is not None and self.selected_layer_idx >= len(self.doc.layers):
            self.selected_layer_idx = len(self.doc.layers) - 1 if self.doc.layers else None
        self._update_window_title()
        self.var_status.set("↶ Rückgängig.")
        self._sync_ui()

    def _redo(self) -> None:
        if not self._redo_stack:
            self.var_status.set("Nichts zum Wiederherstellen.")
            return
        self._undo_stack.append(copy.deepcopy(self.doc))
        self.doc = self._redo_stack.pop()
        if self.selected_layer_idx is not None and self.selected_layer_idx >= len(self.doc.layers):
            self.selected_layer_idx = len(self.doc.layers) - 1 if self.doc.layers else None
        self._update_window_title()
        self.var_status.set("↷ Wiederhergestellt.")
        self._sync_ui()

    def _get_selected_layer(self) -> Layer | None:
        if self.selected_layer_idx is not None and 0 <= self.selected_layer_idx < len(self.doc.layers):
            return self.doc.layers[self.selected_layer_idx]
        return None

    def _sync_ui(self) -> None:
        self.right_dock.refresh_list(self.doc.layers, self.selected_layer_idx)
        lay = self._get_selected_layer()
        self.right_dock.sync_from_layer(lay)
        fg = self.right_dock.var_brush_color.get() or "#14b8a6"
        self.toolbar.update_swatches(fg, self.doc.bg_color)
        self.canvas_view.refresh()

    def _select_layer(self, idx: int | None) -> None:
        if idx is None:
            if self.selected_layer_idx is not None:
                self.selected_layer_idx = None
                self.var_status.set("Auswahl aufgehoben.")
                self._sync_ui()
            return
        if 0 <= idx < len(self.doc.layers):
            self.selected_layer_idx = idx
            self._sync_ui()

    def _on_dock_props_changed(self) -> None:
        lay = self._get_selected_layer()
        if not lay or lay.locked:
            return
        self.right_dock.write_to_layer(lay)
        self.canvas_view.refresh()

    def _on_canvas_layer_changed(self) -> None:
        self.right_dock.sync_from_layer(self._get_selected_layer())
        self.canvas_view.refresh()

    def _edit_text_layer_inline(self, idx: int) -> None:
        if not (0 <= idx < len(self.doc.layers)):
            return
        lay = self.doc.layers[idx]
        if lay.kind != "text" or lay.locked:
            return

        def _apply(text: str, align: str) -> None:
            self._push_undo()
            lay.text = text
            lay.text_align = align
            first_line = text.splitlines()[0] if text.splitlines() else text
            lay.name = f"Text: {first_line[:16]}"
            self._sync_ui()

        MultilineTextDialog(self, initial_text=lay.text, initial_align=lay.text_align, on_apply=_apply)

    def _set_brush_size(self, px: int) -> None:
        val = max(4, min(220, int(px)))
        self.right_dock.set_brush_size(val)
        self.options_bar.set_brush_size(val)

    def _on_dock_brush_size(self, px: int) -> None:
        self.options_bar.set_brush_size(px)

    def _nudge_brush_size(self, delta: int) -> None:
        cur = int(self.right_dock.var_brush_size.get())
        self._set_brush_size(cur + delta)
        self.var_status.set(f"🖌 Größe: {self.right_dock.var_brush_size.get()} px")

    def _brush_key_delta(self, event: tk.Event, delta: int) -> None:
        if self._is_text_input_focused(event):
            return
        self._nudge_brush_size(delta)

    def _pick_brush_color(self) -> None:
        chosen = colorchooser.askcolor(initialcolor=self.right_dock.var_brush_color.get(), parent=self)
        if chosen and chosen[1]:
            self.right_dock.set_brush_color(chosen[1])
            self.toolbar.update_swatches(chosen[1], self.doc.bg_color)
            self.var_status.set(f"🎨 Vordergrundfarbe: {chosen[1]}")

    def _swap_fg_bg_colors(self) -> None:
        old_fg = self.right_dock.var_brush_color.get() or "#14b8a6"
        old_bg = self.doc.bg_color or "#161e2a"
        self.right_dock.set_brush_color(old_bg)
        self.doc.bg_color = old_fg
        self.toolbar.update_swatches(old_bg, old_fg)
        self.var_status.set(f"⇄ Farben getauscht (Vordergrund: {old_bg}, Hintergrund: {old_fg})")

    def _add_paint_layer(self) -> None:
        self._push_undo()
        p_id = uuid.uuid4().hex[:8]
        p_path = self.app_data_dir / "images" / f"paint_{p_id}.png"
        ensure_paint_canvas(p_path, size=(self.doc.width, self.doc.height))
        count = sum(1 for l in self.doc.layers if l.kind == "paint") + 1
        self.doc.layers.append(
            Layer(
                name=f"Ebene {count}",
                kind="paint",
                paint_path=p_path,
                x_rel=0.5,
                y_rel=0.5,
                width_rel=1.0,
                height_rel=1.0,
                shadow=False,
                border_px=0,
            )
        )
        self.selected_layer_idx = len(self.doc.layers) - 1
        self.var_status.set(f"＋ Neue transparente Ebene 'Ebene {count}' (100 % Arbeitsfläche) angelegt.")
        self._sync_ui()

    def _add_layer_mask(self) -> None:
        lay = self._get_selected_layer()
        if not lay or lay.locked:
            messagebox.showinfo("Hinweis", "Bitte zuerst eine entsperrte Ebene auswählen.", parent=self)
            return
        self._push_undo()
        m_path = self.app_data_dir / "images" / f"mask_{lay.id}_{uuid.uuid4().hex[:6]}.png"
        ensure_white_mask(m_path, size=(1024, 1024))
        lay.mask_path = m_path
        self.var_status.set(f"🎭 Maske für '{lay.name}' angelegt.")
        self._sync_ui()

    def _invert_layer_mask(self) -> None:
        lay = self._get_selected_layer()
        if not lay or not lay.mask_path or not lay.mask_path.exists():
            return
        self._push_undo()
        new_m = self.app_data_dir / "images" / f"mask_{lay.id}_{uuid.uuid4().hex[:6]}.png"
        shutil.copy2(lay.mask_path, new_m)
        invert_mask(new_m)
        lay.mask_path = new_m
        self.var_status.set("🎭 Maske invertiert.")
        self._sync_ui()

    def _remove_layer_mask(self) -> None:
        lay = self._get_selected_layer()
        if not lay or lay.mask_path is None:
            return
        self._push_undo()
        lay.mask_path = None
        self.var_status.set("🎭 Maske entfernt.")
        self._sync_ui()

    def _on_brush_stroke(self, tool: str, points_rel: list[tuple[float, float]]) -> None:
        if not points_rel:
            return
        size_px = int(self.right_dock.var_brush_size.get())
        hardness = float(self.right_dock.var_brush_hardness.get()) / 100.0
        opacity = float(self.right_dock.var_brush_opacity.get()) / 100.0
        color_hex = self.right_dock.var_brush_color.get()
        target_mode = self.right_dock.current_brush_target()

        lay = self._get_selected_layer()
        if lay is not None and lay.locked:
            self.var_status.set("🔒 Aktive Ebene ist gesperrt.")
            return

        use_mask = False
        reveal = False

        if target_mode == "mask_hide":
            use_mask = True
            reveal = False
        elif target_mode == "mask_reveal":
            use_mask = True
            reveal = True
        elif target_mode == "paint":
            use_mask = False
        else:
            if lay is not None and lay.kind == "paint":
                use_mask = False
            elif tool == "eraser":
                use_mask = True
                reveal = False
            elif lay is not None and lay.mask_path is not None and lay.mask_path.exists():
                use_mask = True
                reveal = True
            else:
                use_mask = False

        self._push_undo()

        if use_mask:
            if lay is None:
                self.var_status.set("Bitte zuerst eine Ebene wählen.")
                return
            local_pts, mw_doc, mh_doc = LayerEngine.map_canvas_points_to_layer_local(
                self.doc, lay, points_rel
            )
            if lay.mask_path is None or not lay.mask_path.exists():
                lay.mask_path = self.app_data_dir / "images" / f"mask_{lay.id}_{uuid.uuid4().hex[:6]}.png"
                # Hochauflösende Maske im exakten Seitenverhältnis der Ebene (bis 1280px Kante)
                m_scale = min(1.0, 1280.0 / max(mw_doc, mh_doc, 1.0))
                mask_w = max(256, int(round(mw_doc * m_scale)))
                mask_h = max(256, int(round(mh_doc * m_scale)))
                ensure_white_mask(lay.mask_path, size=(mask_w, mask_h))
            else:
                new_m = self.app_data_dir / "images" / f"mask_{lay.id}_{uuid.uuid4().hex[:6]}.png"
                shutil.copy2(lay.mask_path, new_m)
                lay.mask_path = new_m

            diam_x_rel = max(0.002, min(1.0, size_px / max(1.0, mw_doc)))
            diam_y_rel = max(0.002, min(1.0, size_px / max(1.0, mh_doc)))
            apply_stroke_to_mask(
                lay.mask_path,
                local_pts,
                hardness=hardness,
                opacity=opacity,
                reveal=reveal,
                diam_x_rel=diam_x_rel,
                diam_y_rel=diam_y_rel,
            )
            self.var_status.set(f"🎭 Maske {'eingeblendet' if reveal else 'ausgeblendet'}.")
            self._sync_ui()
            return

        if lay is None or lay.kind != "paint":
            p_id = uuid.uuid4().hex[:8]
            p_path = self.app_data_dir / "images" / f"paint_{p_id}.png"
            ensure_paint_canvas(p_path, size=(self.doc.width, self.doc.height))
            count = sum(1 for l in self.doc.layers if l.kind == "paint") + 1
            lay = Layer(
                name=f"Mal-Ebene {count}",
                kind="paint",
                paint_path=p_path,
                x_rel=0.5,
                y_rel=0.5,
                width_rel=1.0,
                height_rel=1.0,
                shadow=False,
                border_px=0,
            )
            self.doc.layers.append(lay)
            self.selected_layer_idx = len(self.doc.layers) - 1
        elif lay.paint_path and lay.paint_path.exists():
            new_p = self.app_data_dir / "images" / f"paint_{lay.id}_{uuid.uuid4().hex[:6]}.png"
            shutil.copy2(lay.paint_path, new_p)
            lay.paint_path = new_p

        assert lay.paint_path is not None
        local_pts, mw_doc, mh_doc = LayerEngine.map_canvas_points_to_layer_local(
            self.doc, lay, points_rel
        )
        diam_x_rel = max(0.002, min(1.0, size_px / max(1.0, mw_doc)))
        diam_y_rel = max(0.002, min(1.0, size_px / max(1.0, mh_doc)))
        apply_stroke_to_paint_layer(
            lay.paint_path,
            local_pts,
            color_hex=color_hex,
            hardness=hardness,
            opacity=opacity,
            erase=(tool == "eraser"),
            canvas_size=(self.doc.width, self.doc.height),
            diam_x_rel=diam_x_rel,
            diam_y_rel=diam_y_rel,
        )
        self.var_status.set("🖌 Pinselstrich übernommen.")
        self._sync_ui()

    def _save_kdsd_dialog(self) -> None:
        default_name = f"{self.month_label}_{self.year}.kdsd" if not self.standalone else "Studio_Projekt.kdsd"
        out = filedialog.asksaveasfilename(
            title="Studio-Datei speichern (.kdsd)",
            defaultextension=".kdsd",
            initialfile=default_name,
            filetypes=[("KalenderDings Studio-Datei", "*.kdsd")],
            parent=self,
        )
        if not out:
            return
        try:
            save_kdsd(self.doc, Path(out), preview_size=self.doc.scaled_size(1200))
            self.var_status.set(f"💾 Gespeichert: {Path(out).name}")
        except Exception as exc:
            messagebox.showerror("Speichern fehlgeschlagen", str(exc), parent=self)

    def _load_kdsd_dialog(self) -> None:
        path = filedialog.askopenfilename(
            title="Studio-Datei öffnen (.kdsd)",
            filetypes=[("KalenderDings Studio-Datei", "*.kdsd"), ("Alle Dateien", "*.*")],
            parent=self,
        )
        if not path:
            return
        try:
            self._push_undo()
            doc, _prev = load_kdsd(Path(path), self.app_data_dir / "images")
            self.doc = doc
            self.selected_layer_idx = len(self.doc.layers) - 1 if self.doc.layers else None
            self._update_window_title()
            self.var_status.set(f"📂 Geladen: {Path(path).name}")
            self._sync_ui()
        except Exception as exc:
            messagebox.showerror("Laden fehlgeschlagen", str(exc), parent=self)

    def _export_flat_dialog(self) -> None:
        default_name = f"{self.month_label}_{self.year}.png" if not self.standalone else "Studio_Export.png"
        out = filedialog.asksaveasfilename(
            title="Flach exportieren (PNG / JPG / WEBP / PDF)",
            defaultextension=".png",
            initialfile=default_name,
            filetypes=[
                ("PNG (Verlustfrei + Transparenz)", "*.png"),
                ("JPEG (Foto)", "*.jpg;*.jpeg"),
                ("WebP", "*.webp"),
                ("Einzelblatt PDF", "*.pdf"),
            ],
            parent=self,
        )
        if not out:
            return
        try:
            ew, eh = self.doc.scaled_size(max_side=2000)
            export_studio_flat(self.doc, Path(out), target_width=ew, target_height=eh)
            self.var_status.set(f"🖼 Exportiert: {Path(out).name} ({ew}×{eh})")
        except Exception as exc:
            messagebox.showerror("Export fehlgeschlagen", str(exc), parent=self)

    def _add_photo_layers(self) -> None:
        paths = filedialog.askopenfilenames(
            title="Fotos platzieren / hinzufügen",
            filetypes=[("Bilder", "*.jpg *.jpeg *.png *.webp *.bmp"), ("Alle Dateien", "*.*")],
            parent=self,
        )
        if not paths:
            return
        self._push_undo()
        for idx, p in enumerate(paths):
            path = Path(p)
            offset = (idx % 5) * 0.03
            self.doc.layers.append(
                Layer(
                    name=path.name,
                    kind="image",
                    image_path=path,
                    x_rel=min(0.85, 0.5 + offset),
                    y_rel=min(0.85, 0.5 + offset),
                    width_rel=0.48,
                    height_rel=None,
                    border_px=0,
                    shadow=False,
                )
            )
        self.selected_layer_idx = len(self.doc.layers) - 1
        self.var_status.set(f"🖼 {len(paths)} Foto(s) eingefügt.")
        self._sync_ui()

    def _add_empty_layer(self, shape: str = "rect") -> None:
        self._push_undo()
        count = sum(1 for l in self.doc.layers if l.kind == "empty") + 1
        is_ell = shape == "ellipse"
        self.doc.layers.append(
            Layer(
                name=f"Ellipse {count}" if is_ell else f"Rechteck {count}",
                kind="empty",
                shape=shape,
                x_rel=0.5,
                y_rel=0.5,
                width_rel=0.38 if is_ell else 0.70,
                height_rel=0.38 if is_ell else 0.22,
                frame_style="glass",
                border_px=4,
                border_color="#ffffff",
                fill_color="#14b8a6",
                fill_alpha=0.28,
                corner_radius=16,
            )
        )
        self.selected_layer_idx = len(self.doc.layers) - 1
        self.var_status.set("◯ Ellipse hinzugefügt." if is_ell else "⬜ Rechteck/Rahmen hinzugefügt.")
        self._sync_ui()

    def _add_text_layer(self) -> None:
        def _apply(text: str, align: str) -> None:
            self._push_undo()
            first_line = text.splitlines()[0] if text.splitlines() else text
            self.doc.layers.append(
                Layer(
                    name=f"Text: {first_line[:16]}",
                    kind="text",
                    text=text,
                    text_align=align,
                    x_rel=0.5,
                    y_rel=0.82,
                    font_size=54,
                    text_color="#ffffff",
                    shadow=True,
                )
            )
            self.selected_layer_idx = len(self.doc.layers) - 1
            self._sync_ui()

        MultilineTextDialog(self, initial_text="Unvergessliche Momente", initial_align="center", on_apply=_apply)

    def _duplicate_layer(self) -> None:
        lay = self._get_selected_layer()
        if not lay:
            return
        self._push_undo()
        dup = copy.deepcopy(lay)
        dup.id = uuid.uuid4().hex[:8]
        dup.name = f"{lay.name} (Kopie)"
        dup.locked = False
        dup.x_rel = min(0.95, lay.x_rel + 0.04)
        dup.y_rel = min(0.95, lay.y_rel + 0.04)
        self.doc.layers.append(dup)
        self.selected_layer_idx = len(self.doc.layers) - 1
        self.var_status.set(f"⧉ Dupliziert: '{lay.name}'")
        self._sync_ui()

    def _toggle_lock(self) -> None:
        lay = self._get_selected_layer()
        if not lay:
            return
        self._push_undo()
        lay.locked = not lay.locked
        self.var_status.set(f"🔒 '{lay.name}' {'gesperrt' if lay.locked else 'entsperrt'}.")
        self._sync_ui()

    def _open_video_frame_dialog(self) -> None:
        def _on_pick(frame_path: Path, label: str) -> None:
            self._push_undo()
            self.doc.layers.append(
                Layer(
                    name=f"Video: {label}",
                    kind="image",
                    image_path=frame_path,
                    x_rel=0.5,
                    y_rel=0.5,
                    width_rel=0.65,
                    height_rel=None,
                    border_px=0,
                    shadow=False,
                )
            )
            self.selected_layer_idx = len(self.doc.layers) - 1
            self.var_status.set(f"🎬 Video-Frame '{label}' als Ebene eingefügt.")
            self._sync_ui()

        VideoFrameDialog(self, self.app_data_dir / "images", _on_pick)

    def _toggle_visibility_idx(self, idx: int) -> None:
        if 0 <= idx < len(self.doc.layers):
            self._push_undo()
            lay = self.doc.layers[idx]
            lay.visible = not lay.visible
            self.var_status.set(f"{'👁' if lay.visible else '○'} '{lay.name}' {'sichtbar' if lay.visible else 'ausgeblendet'}.")
            self._sync_ui()

    def _reorder_layer(self, from_idx: int, to_idx: int) -> None:
        n = len(self.doc.layers)
        if not (0 <= from_idx < n and 0 <= to_idx < n) or from_idx == to_idx:
            return
        self._push_undo()
        lay = self.doc.layers.pop(from_idx)
        self.doc.layers.insert(to_idx, lay)
        self.selected_layer_idx = to_idx
        self.var_status.set(f"↕ Ebene '{lay.name}' verschoben.")
        self._sync_ui()

    def _toggle_visibility(self) -> None:
        lay = self._get_selected_layer()
        if not lay:
            return
        self._push_undo()
        lay.visible = not lay.visible
        self._sync_ui()

    def _move_layer(self, delta: int) -> None:
        if self.selected_layer_idx is None:
            return
        idx = self.selected_layer_idx
        new_idx = idx + delta
        if 0 <= new_idx < len(self.doc.layers):
            self._push_undo()
            self.doc.layers[idx], self.doc.layers[new_idx] = (
                self.doc.layers[new_idx],
                self.doc.layers[idx],
            )
            self.selected_layer_idx = new_idx
            self._sync_ui()

    def _delete_layer(self) -> None:
        if self.selected_layer_idx is None:
            return
        lay = self._get_selected_layer()
        if lay and lay.locked:
            messagebox.showinfo("Gesperrt", "Diese Ebene ist gesperrt (🔒). Bitte zuerst entsperren.", parent=self)
            return
        self._push_undo()
        self.doc.layers.pop(self.selected_layer_idx)
        self.selected_layer_idx = len(self.doc.layers) - 1 if self.doc.layers else None
        self._sync_ui()

    def _flip_h(self) -> None:
        lay = self._get_selected_layer()
        if lay and not lay.locked:
            self._push_undo()
            lay.flip_h = not lay.flip_h
            self.canvas_view.refresh()

    def _flip_v(self) -> None:
        lay = self._get_selected_layer()
        if lay and not lay.locked:
            self._push_undo()
            lay.flip_v = not lay.flip_v
            self.canvas_view.refresh()

    def _rotate_90(self) -> None:
        lay = self._get_selected_layer()
        if lay and not lay.locked:
            self._push_undo()
            lay.rotation = ((lay.rotation + 90.0 + 180.0) % 360.0) - 180.0
            self._sync_ui()

    def _align_layer(self, direction: str) -> None:
        lay = self._get_selected_layer()
        if not lay or lay.locked:
            return
        self._push_undo()
        if direction == "left":
            lay.x_rel = max(0.05, lay.width_rel / 2 + 0.03)
        elif direction == "center_x":
            lay.x_rel = 0.5
        elif direction == "right":
            lay.x_rel = min(0.95, 1.0 - lay.width_rel / 2 - 0.03)
        elif direction == "top":
            lay.y_rel = 0.22
        elif direction == "center_y":
            lay.y_rel = 0.5
        elif direction == "bottom":
            lay.y_rel = 0.80
        self._sync_ui()

    def _crop_layer(self) -> None:
        lay = self._get_selected_layer()
        if not lay or lay.kind != "image" or not lay.active_image_path():
            messagebox.showinfo("Hinweis", "Bitte zuerst eine Foto-Ebene auswählen.", parent=self)
            return

        def _done(box: tuple[float, float, float, float]) -> None:
            self._push_undo()
            lay.crop_box = box
            self.var_status.set("✂ Zuschnitt übernommen.")
            self.canvas_view.refresh()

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
        self.var_status.set(f"🪄 Freistellen ({mode})…")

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
            self._push_undo()
            lay.processed_path = out_file
            self.var_status.set(f"🪄 '{lay.name}' freigestellt.")
            self._sync_ui()

    def _reset_cutout(self) -> None:
        lay = self._get_selected_layer()
        if not lay:
            return
        self._push_undo()
        lay.processed_path = None
        lay.mask_path = None
        lay.crop_box = (0.0, 0.0, 1.0, 1.0)
        lay.brightness = 1.0
        lay.contrast = 1.0
        lay.saturation = 1.0
        lay.color_filter = "none"
        lay.feather_px = 0
        lay.corner_radius = 0
        lay.skew_x = 0.0
        lay.skew_y = 0.0
        lay.levels_black = 0
        lay.levels_gamma = 1.0
        lay.levels_white = 255
        lay.wb_temp = 0
        lay.wb_tint = 0
        lay.blur_px = 0.0
        lay.sharpen_amount = 0
        self.var_status.set(f"↺ '{lay.name}' zurückgesetzt.")
        self._sync_ui()

    def _activate_canvas_tool(self, tool: str) -> None:
        self.canvas_view.set_tool(tool)
        if tool == "pipette_bg":
            self.toolbar.set_active_tool("pipette_bg")
            self.options_bar.set_tool_badge("🧪 Pipette (I)")
            self.var_status.set("🧪 Klicke für Hintergrundfarbe.")
        elif tool == "pipette_border":
            self.toolbar.set_active_tool("pipette_bg")
            self.options_bar.set_tool_badge("🧪 Pipette (Ebene)")
            self.var_status.set("🧪 Klicke für Ebenenfarbe.")
        elif tool == "wand":
            self.toolbar.set_active_tool("wand")
            self.options_bar.set_tool_badge("🪄 Zauberstab (W)")
            self.var_status.set("🪄 Klicke auf Hintergrund im Foto.")

    def _on_canvas_tool_click(self, tool: str, rel_x: float, rel_y: float, hex_col: str | None) -> None:
        self.toolbar.set_active_tool("select")
        self.options_bar.set_tool_badge("↖ Schieben (V)")
        if tool == "pipette_bg" and hex_col:
            self._push_undo()
            self.doc.bg_color = hex_col
            self.doc.bg_transparent = False
            if self.doc.bg_texture == "transparent":
                self.doc.bg_texture = "none"
            self.doc.bg_image_path = None
            self.var_status.set(f"🧪 BG-Farbe: {hex_col}")
            self._sync_ui()
        elif tool == "pipette_border" and hex_col:
            lay = self._get_selected_layer()
            if lay:
                self._push_undo()
                if lay.kind == "text":
                    lay.text_color = hex_col
                else:
                    lay.border_color = hex_col
                self.var_status.set(f"🧪 Ebenenfarbe: {hex_col}")
                self._sync_ui()
        elif tool == "wand":
            self._auto_cutout_layer(seed_rel=[(rel_x, rel_y)])

    def _apply_studio_template(self, tpl_key: str) -> None:
        self._push_undo()
        apply_studio_template(self.doc, tpl_key, title_text=f"{self.month_label.upper()} {self.year}")
        self.selected_layer_idx = len(self.doc.layers) - 1 if self.doc.layers else None
        self.var_status.set(f"✦ Vorlage '{tpl_key}' aktiv.")
        self._sync_ui()

    def _apply_preset(self, layout_key: str) -> None:
        self._push_undo()
        LayerEngine.apply_layout_preset(
            self.doc, layout_key, border_px=int(self.right_dock.var_border.get())
        )
        self._sync_ui()

    def _set_bg_transparent(self) -> None:
        self._push_undo()
        self.doc.bg_transparent = True
        self.doc.bg_texture = "transparent"
        self.doc.bg_image_path = None
        self.right_dock.var_tex_display.set("transparent | Transparent (Schachbrett / Leer)")
        self.var_status.set("🏁 Transparenter Hintergrund aktiv.")
        self.canvas_view.refresh()

    def _on_texture_change(self, tex_key: str) -> None:
        self._push_undo()
        self.doc.bg_texture = tex_key
        self.doc.bg_transparent = tex_key == "transparent"
        self.doc.bg_image_path = None
        self.canvas_view.refresh()

    def _pick_bg_color(self) -> None:
        chosen = colorchooser.askcolor(initialcolor=self.doc.bg_color, parent=self)
        if chosen and chosen[1]:
            self._push_undo()
            self.doc.bg_color = chosen[1]
            self.doc.bg_transparent = False
            if self.doc.bg_texture == "transparent":
                self.doc.bg_texture = "none"
                self.right_dock.var_tex_display.set("none | Keine (Volltonfarbe)")
            self.doc.bg_image_path = None
            self._sync_ui()

    def _pick_layer_color(self) -> None:
        lay = self._get_selected_layer()
        if not lay:
            return
        init = lay.text_color if lay.kind == "text" else lay.border_color
        chosen = colorchooser.askcolor(initialcolor=init, parent=self)
        if chosen and chosen[1]:
            self._push_undo()
            if lay.kind == "text":
                lay.text_color = chosen[1]
            else:
                lay.border_color = chosen[1]
            self._sync_ui()

    def _pick_fill_color(self) -> None:
        lay = self._get_selected_layer()
        if not lay:
            return
        chosen = colorchooser.askcolor(initialcolor=lay.fill_color, parent=self)
        if chosen and chosen[1]:
            self._push_undo()
            lay.fill_color = chosen[1]
            self.canvas_view.refresh()

    def _clear_bg_image(self) -> None:
        self._push_undo()
        self.doc.bg_image_path = None
        self.doc.layers = [l for l in self.doc.layers if l.name != "KI-Hintergrund"]
        if self.selected_layer_idx is not None and self.selected_layer_idx >= len(self.doc.layers):
            self.selected_layer_idx = len(self.doc.layers) - 1 if self.doc.layers else None
        self.var_status.set("KI-Hintergrund entfernt.")
        self._sync_ui()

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
            label = str(p["name"])
            self._provider_map[label] = p
            labels.append(label)
            if p.get("id") == default_id:
                default_label = label
        self.right_dock.set_providers(labels, default_label)

    def _open_settings(self, section: str = "collage") -> None:
        def _after() -> None:
            self._reload_providers()
            if self.on_settings_changed:
                self.on_settings_changed()

        SettingsDialog(self, self.settings_store, initial_section=section, on_saved=_after)

    def _generate_ai_bg(self, provider_label: str, prompt: str) -> None:
        cfg = self._provider_map.get(provider_label)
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

        req_w, req_h = self.doc.scaled_size(max_side=1280)
        req = ImageRequest(prompt=prompt or "soft watercolor background, no text", width=req_w, height=req_h)
        self.right_dock.set_ai_busy(True)
        self.var_status.set(f"Generiere KI-BG ({req_w}×{req_h})…")

        def worker() -> None:
            try:
                res = provider.generate(req)
                out = self.app_data_dir / "images" / f"collage_bg_{self.year}_{self.month:02d}_{uuid.uuid4().hex[:4]}.jpg"
                out.write_bytes(res.image_bytes)
                self.after(0, lambda: self._on_bg_done(out, None))
            except Exception as exc:
                err = str(exc)
                self.after(0, lambda: self._on_bg_done(None, err))

        threading.Thread(target=worker, daemon=True).start()

    def _on_bg_done(self, path: Path | None, error: str | None) -> None:
        self.right_dock.set_ai_busy(False)
        if error:
            self.var_status.set("KI-BG fehlgeschlagen.")
            messagebox.showerror("KI-Fehler", error, parent=self)
            return
        if path:
            self._push_undo()
            self.doc.bg_image_path = None
            self.doc.bg_transparent = False
            existing_idx = next((i for i, l in enumerate(self.doc.layers) if l.name == "KI-Hintergrund"), None)
            if existing_idx is not None:
                lay = self.doc.layers[existing_idx]
                lay.image_path = path
                lay.processed_path = None
                self.selected_layer_idx = existing_idx
            else:
                bg_layer = Layer(
                    name="KI-Hintergrund",
                    kind="image",
                    image_path=path,
                    x_rel=0.5,
                    y_rel=0.5,
                    width_rel=1.0,
                    height_rel=1.0,
                    border_px=0,
                    shadow=False,
                )
                self.doc.layers.insert(0, bg_layer)
                self.selected_layer_idx = 0
            self.var_status.set("✦ KI-BG als bearbeitbare Ebene angelegt!")
            self._sync_ui()

    def _apply_collage(self) -> None:
        if not self.doc.layers:
            messagebox.showwarning("Keine Ebenen", "Bitte zuerst mindestens eine Ebene hinzufügen.", parent=self)
            return
        if self.standalone or self.on_apply is None:
            self._export_flat_dialog()
            return
        try:
            self.project_store.save(self.year, self.month, self.doc, side=self.side)
            side_tag = "_back" if self.side == "back" else ""
            ew, eh = self.doc.scaled_size(max_side=2000)
            is_trans = (self.doc.bg_transparent or self.doc.bg_texture == "transparent") and not self.doc.bg_image_path
            if is_trans:
                png_bytes = LayerEngine.render_png_bytes(self.doc, target_width=ew, target_height=eh)
                out = self.app_data_dir / "images" / f"collage_{self.year}_{self.month:02d}{side_tag}.png"
                out.write_bytes(png_bytes)
            else:
                jpg_bytes = LayerEngine.render_jpeg_bytes(self.doc, target_width=ew, target_height=eh)
                out = self.app_data_dir / "images" / f"collage_{self.year}_{self.month:02d}{side_tag}.jpg"
                out.write_bytes(jpg_bytes)
            self.on_apply(out)
            self.destroy()
        except Exception as exc:
            messagebox.showerror("Collage-Fehler", str(exc), parent=self)

    # --- v1.3.0: Auswahl umkehren, Füllen/Verlauf, Copy/Paste, Schnittmaske, Zusammenführen, Palette, Vorher/Nachher ---
    def _invert_selection(self) -> None:
        if self._active_selection is None or not self._active_selection.is_valid():
            self.var_status.set("Keine aktive Auswahl zum Umkehren.")
            return
        self._active_selection.inverted = not self._active_selection.inverted
        lbl = "invertiert (Äußeres gewählt)" if self._active_selection.inverted else "normal (Inneres gewählt)"
        self.var_status.set(f"⇄ Auswahl {lbl} – Entf blendet jetzt diesen Bereich aus.")
        self.canvas_view.refresh()

    def _ensure_paint_target_layer(self, label_prefix: str = "Ebene") -> Layer:
        lay = self._get_selected_layer()
        if lay is not None and lay.kind == "paint" and not lay.locked and lay.paint_path and lay.paint_path.exists():
            new_p = self.app_data_dir / "images" / f"paint_{lay.id}_{uuid.uuid4().hex[:6]}.png"
            shutil.copy2(lay.paint_path, new_p)
            lay.paint_path = new_p
            return lay
        p_id = uuid.uuid4().hex[:8]
        p_path = self.app_data_dir / "images" / f"paint_{p_id}.png"
        ensure_paint_canvas(p_path, size=(self.doc.width, self.doc.height))
        count = sum(1 for l in self.doc.layers if l.kind == "paint") + 1
        new_lay = Layer(
            name=f"{label_prefix} {count}",
            kind="paint",
            paint_path=p_path,
            x_rel=0.5,
            y_rel=0.5,
            width_rel=1.0,
            height_rel=1.0,
            shadow=False,
            border_px=0,
        )
        self.doc.layers.append(new_lay)
        self.selected_layer_idx = len(self.doc.layers) - 1
        return new_lay

    def _on_gradient_draw(self, mode: str, start_rel: tuple[float, float], end_rel: tuple[float, float]) -> None:
        self._push_undo()
        lay = self._ensure_paint_target_layer("Verlauf")
        assert lay.paint_path is not None
        c1 = self.right_dock.var_brush_color.get() or "#14b8a6"
        c2 = self.doc.bg_color or "#161e2a"
        to_trans = bool(self.options_bar.var_grad_to_trans.get())
        opacity = float(self.right_dock.var_brush_opacity.get()) / 100.0
        box = self.canvas_view.layer_box_rel(lay)
        if self._active_selection is not None:
            self._active_selection.feather_px = self.options_bar.selection_feather_px()
        apply_gradient_to_paint_layer(
            lay.paint_path,
            start_rel=start_rel,
            end_rel=end_rel,
            color1_hex=c1,
            color2_hex=c2,
            mode=mode,
            to_transparent=to_trans,
            opacity=opacity,
            canvas_size=(self.doc.width, self.doc.height),
            selection=self._active_selection,
            layer_box_rel=box,
            doc_width=self.doc.width,
        )
        self.var_status.set(f"🌈 {'Radialer' if mode == 'radial' else 'Linearer'} Verlauf angewendet.")
        self._sync_ui()

    def _on_fill_click(self, _rel_x: float, _rel_y: float) -> None:
        self._push_undo()
        lay = self._ensure_paint_target_layer("Füllung")
        assert lay.paint_path is not None
        c1 = self.right_dock.var_brush_color.get() or "#14b8a6"
        opacity = float(self.right_dock.var_brush_opacity.get()) / 100.0
        box = self.canvas_view.layer_box_rel(lay)
        if self._active_selection is not None:
            self._active_selection.feather_px = self.options_bar.selection_feather_px()
        apply_fill_to_paint_layer(
            lay.paint_path,
            color_hex=c1,
            opacity=opacity,
            canvas_size=(self.doc.width, self.doc.height),
            selection=self._active_selection,
            layer_box_rel=box,
            doc_width=self.doc.width,
        )
        self.var_status.set(f"🪣 Mit {c1} gefüllt.")
        self._sync_ui()

    def _on_copy_shortcut(self, event: tk.Event) -> None:
        if self._is_text_input_focused(event):
            return
        if self._active_selection is None or not self._active_selection.is_valid():
            return
        # Aktuelles Rendering innerhalb der Auswahl ausschneiden & als interne Kopie merken
        rendered = LayerEngine.render_image(self.doc, self.doc.width, self.doc.height, show_checkerboard=False)
        self._active_selection.feather_px = self.options_bar.selection_feather_px()
        sel_m = build_selection_mask_for_layer(
            self._active_selection, (0.0, 0.0, 1.0, 1.0), mask_size=rendered.size, doc_width=self.doc.width
        )
        out = rendered.convert("RGBA")
        out.putalpha(ImageChops.multiply(out.getchannel("A"), sel_m))
        bbox = out.getbbox()
        if bbox is None:
            return
        cropped = out.crop(bbox)
        p = self.app_data_dir / "images" / f"sel_copy_{uuid.uuid4().hex[:6]}.png"
        cropped.save(p, format="PNG")
        self._copied_selection_path = p
        self.var_status.set("📋 Auswahl kopiert – mit Strg+V als neue Ebene einfügen!")

    def _on_paste_shortcut(self, event: tk.Event) -> None:
        if self._is_text_input_focused(event):
            return
        # 1. Zuerst prüfen, ob ein Bild in der Windows-Zwischenablage liegt (z. B. Snipping Tool)
        try:
            clip = ImageGrab.grabclipboard()
        except Exception:
            clip = None
        if isinstance(clip, Image.Image):
            self._push_undo()
            p = self.app_data_dir / "images" / f"studio_paste_{uuid.uuid4().hex[:6]}.png"
            clip.convert("RGBA").save(p, format="PNG")
            self.doc.layers.append(
                Layer(
                    name="Zwischenablage",
                    kind="image",
                    image_path=p,
                    x_rel=0.5,
                    y_rel=0.5,
                    width_rel=0.55,
                    height_rel=None,
                    border_px=0,
                    shadow=False,
                )
            )
            self.selected_layer_idx = len(self.doc.layers) - 1
            self.var_status.set("📋 Bild aus Zwischenablage als Ebene eingefügt!")
            self._sync_ui()
            return
        # 2. Sonst intern kopierte Auswahl (Strg+C) einfügen
        if self._copied_selection_path and self._copied_selection_path.exists():
            self._push_undo()
            self.doc.layers.append(
                Layer(
                    name="Auswahl-Kopie",
                    kind="image",
                    image_path=self._copied_selection_path,
                    x_rel=0.52,
                    y_rel=0.52,
                    width_rel=0.45,
                    height_rel=None,
                    border_px=0,
                    shadow=False,
                )
            )
            self.selected_layer_idx = len(self.doc.layers) - 1
            self.var_status.set("📋 Kopierte Auswahl als neue Ebene eingefügt!")
            self._sync_ui()

    def _toggle_clip_to_below(self) -> None:
        lay = self._get_selected_layer()
        if not lay or self.selected_layer_idx is None or self.selected_layer_idx == 0:
            messagebox.showinfo(
                "Schnittmaske",
                "Für eine Schnittmaske muss eine andere Ebene (z. B. Kreis, Rahmen oder Text) direkt darunter liegen.",
                parent=self,
            )
            return
        self._push_undo()
        lay.clipped_to_below = not lay.clipped_to_below
        self.var_status.set(
            f"↳ Schnittmaske für '{lay.name}' {'aktiviert' if lay.clipped_to_below else 'gelöst'}."
        )
        self._sync_ui()

    def _merge_layer_down(self) -> None:
        idx = self.selected_layer_idx
        if idx is None or idx <= 0 or idx >= len(self.doc.layers):
            self.var_status.set("Keine Ebene darunter zum Zusammenführen.")
            return
        top_lay = self.doc.layers[idx]
        bot_lay = self.doc.layers[idx - 1]
        if top_lay.locked or bot_lay.locked:
            messagebox.showinfo("Gesperrt", "Eine der beiden Ebenen ist gesperrt (🔒).", parent=self)
            return
        self._push_undo()
        temp_doc = LayerDocument(
            width=self.doc.width,
            height=self.doc.height,
            bg_transparent=True,
            bg_texture="transparent",
            layers=[copy.deepcopy(bot_lay), copy.deepcopy(top_lay)],
        )
        merged_im = LayerEngine.render_image(temp_doc, self.doc.width, self.doc.height, show_checkerboard=False)
        out_p = self.app_data_dir / "images" / f"merged_{uuid.uuid4().hex[:8]}.png"
        merged_im.save(out_p, format="PNG")
        merged_layer = Layer(
            name=f"{bot_lay.name} + {top_lay.name}"[:28],
            kind="image",
            image_path=out_p,
            x_rel=0.5,
            y_rel=0.5,
            width_rel=1.0,
            height_rel=1.0,
            border_px=0,
            shadow=False,
        )
        self.doc.layers[idx - 1 : idx + 1] = [merged_layer]
        self.selected_layer_idx = idx - 1
        self.var_status.set("⬇ Ebenen zusammengeführt (Strg+E).")
        self._sync_ui()

    def _export_single_layer_png(self) -> None:
        lay = self._get_selected_layer()
        if not lay:
            return
        out = filedialog.asksaveasfilename(
            title="Einzelne Ebene als PNG exportieren",
            defaultextension=".png",
            initialfile=f"{lay.name.replace(' ', '_')}.png",
            filetypes=[("PNG (Transparent)", "*.png")],
            parent=self,
        )
        if not out:
            return
        temp_doc = LayerDocument(
            width=self.doc.width,
            height=self.doc.height,
            bg_transparent=True,
            bg_texture="transparent",
            layers=[copy.deepcopy(lay)],
        )
        im = LayerEngine.render_image(temp_doc, self.doc.width, self.doc.height, show_checkerboard=False)
        bbox = im.getbbox()
        if bbox:
            im = im.crop(bbox)
        im.save(Path(out), format="PNG", optimize=True)
        self.var_status.set(f"💾 Ebene als PNG exportiert: {Path(out).name}")

    def _rename_layer(self, idx: int) -> None:
        if not (0 <= idx < len(self.doc.layers)):
            return
        lay = self.doc.layers[idx]
        new_name = simpledialog.askstring("Ebene umbenennen", "Neuer Ebenenname:", initialvalue=lay.name, parent=self)
        if new_name and new_name.strip():
            self._push_undo()
            lay.name = new_name.strip()
            self._sync_ui()

    def _extract_doc_palette(self) -> list[str]:
        pw, ph = self.doc.scaled_size(240)
        im = LayerEngine.render_image(self.doc, pw, ph, show_checkerboard=False)
        colors = extract_dominant_colors(im, count=5)
        self.var_status.set("🎨 5 dominante Bildfarben ausgelesen!")
        return colors

    def _apply_palette_color(self, hex_color: str) -> None:
        self.right_dock.set_brush_color(hex_color)
        lay = self._get_selected_layer()
        if lay is not None and not lay.locked:
            self._push_undo()
            if lay.kind == "text":
                lay.text_color = hex_color
            elif lay.kind == "empty":
                lay.fill_color = hex_color
            else:
                lay.border_color = hex_color
            self._sync_ui()
        self.var_status.set(f"🎨 Palettenfarbe {hex_color} übernommen.")

    def _toggle_before_after(self, show_original: bool) -> None:
        lay = self._get_selected_layer()
        self.canvas_view.set_bypass_color_layer(lay.id if (show_original and lay) else None)
