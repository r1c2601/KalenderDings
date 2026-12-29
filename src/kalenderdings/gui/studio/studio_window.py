from __future__ import annotations

import copy
import threading
import tkinter as tk
from collections.abc import Callable
from pathlib import Path
from tkinter import colorchooser, filedialog, messagebox, simpledialog, ttk
from typing import Any

from kalenderdings.core.ai_providers.base import ImageRequest
from kalenderdings.core.ai_providers.registry import create_provider_from_config
from kalenderdings.core.renderer.cutout import (
    local_rembg_cutout,
    magic_wand_cutout,
    removebg_api_cutout,
)
from kalenderdings.core.renderer.layer_engine import Layer, LayerDocument, LayerEngine
from kalenderdings.core.renderer.project_store import StudioProjectStore
from kalenderdings.core.settings_store import SettingsStore
from kalenderdings.gui.settings_dialog import SettingsDialog
from kalenderdings.gui.studio.bg_panel import BackgroundPanel
from kalenderdings.gui.studio.canvas_view import StudioCanvasView
from kalenderdings.gui.studio.crop_dialog import CropDialog
from kalenderdings.gui.studio.layer_panel import LayerPanel
from kalenderdings.gui.theme import PALETTE, apply_ultrachic_theme


class CollageDialog(tk.Toplevel):
    """Modulares Collage- & Ebenen-Studio mit Maus-Steuerung, Rückgängig (Strg+Z) & Projekt-Speicherung."""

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
        self.geometry("1260x770")
        self.minsize(1060, 660)
        self.transient(parent)
        self.grab_set()
        apply_ultrachic_theme(self)

        self.app_data_dir = app_data_dir
        self.settings_store = settings_store
        self.project_store = StudioProjectStore(app_data_dir / "projects")
        self.year = year
        self.month = month
        self.on_apply = on_apply
        self.on_settings_changed = on_settings_changed

        # Gespeichertes Projekt laden (falls vorhanden), sonst frisches Dokument
        loaded = self.project_store.load(year, month)
        if loaded is not None:
            self.doc = loaded
            init_msg = f"Gespeichertes Studio-Projekt für {month_label} geladen ({len(loaded.layers)} Ebenen)."
        else:
            col_cfg = self.settings_store.load().get("collage", {})
            self.doc = LayerDocument(
                width=1600,
                height=1200,
                bg_color=str(col_cfg.get("default_bg_color", "#161e2a")),
                bg_texture=str(col_cfg.get("default_texture", "none")),
            )
            init_msg = "Füge Fotos oder Text-Ebenen hinzu – ziehe sie direkt mit der Maus auf der Vorschau."

        self.selected_layer_idx: int | None = len(self.doc.layers) - 1 if self.doc.layers else None
        self._undo_stack: list[LayerDocument] = []
        self._provider_map: dict[str, dict[str, Any]] = {}
        self.var_status = tk.StringVar(value=init_msg)

        self._build_ui()
        self._reload_providers()
        self._sync_ui()

        self.bind("<Control-z>", lambda _e: self._undo())
        self.bind("<Control-Z>", lambda _e: self._undo())

    def _build_ui(self) -> None:
        # Topbar mit Rückgängig & Zahnrad
        top = ttk.Frame(self, padding=(12, 8))
        top.pack(side=tk.TOP, fill=tk.X)
        ttk.Label(top, text="Collage & Ebenen-Studio", style="Header.TLabel").pack(side=tk.LEFT)
        ttk.Label(
            top,
            text="  |  Maus-Drag • Strg+Z • Projekt wird pro Monat gespeichert",
            foreground=PALETTE["fg_secondary"],
        ).pack(side=tk.LEFT)

        ttk.Button(
            top, text="⚙", style="Gear.TButton", width=3, command=lambda: self._open_settings("collage")
        ).pack(side=tk.RIGHT, padx=(6, 0))
        self.btn_undo = ttk.Button(top, text="↶ Rückgängig (Strg+Z)", command=self._undo)
        self.btn_undo.pack(side=tk.RIGHT)

        # Footer
        footer = ttk.Frame(self, padding=(12, 8))
        footer.pack(side=tk.BOTTOM, fill=tk.X)
        ttk.Label(footer, textvariable=self.var_status, foreground=PALETTE["fg_secondary"]).pack(
            side=tk.LEFT
        )
        ttk.Button(footer, text="Abbrechen", command=self.destroy).pack(side=tk.RIGHT, padx=(6, 0))
        ttk.Button(
            footer,
            text="Speichern & für diese Seite übernehmen",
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

        self.layer_panel = LayerPanel(
            body,
            on_add_photos=self._add_photo_layers,
            on_add_text=self._add_text_layer,
            on_toggle_vis=self._toggle_visibility,
            on_move=self._move_layer,
            on_delete=self._delete_layer,
            on_select=self._select_layer,
            on_crop=self._crop_layer,
            on_auto_cutout=lambda: self._auto_cutout_layer(None),
            on_wand_tool=lambda: self._activate_tool("wand"),
            on_reset_cutout=self._reset_cutout,
            on_pick_color=self._pick_layer_color,
            on_pipette_color=lambda: self._activate_tool("pipette_border"),
            on_props_changed=self._on_panel_props_changed,
        )
        self.layer_panel.grid(row=0, column=0, sticky=tk.NSEW, padx=(0, 8))

        self.canvas_view = StudioCanvasView(
            body,
            get_doc=lambda: self.doc,
            get_selected_idx=lambda: self.selected_layer_idx,
            on_select_layer=self._select_layer,
            on_before_change=self._push_undo,
            on_layer_changed=self._on_canvas_layer_changed,
            on_tool_click=self._on_canvas_tool_click,
        )
        self.canvas_view.grid(row=0, column=1, sticky=tk.NSEW, padx=4)

        self.bg_panel = BackgroundPanel(
            body,
            initial_texture=self.doc.bg_texture,
            on_apply_layout=self._apply_preset,
            on_texture_change=self._on_texture_change,
            on_pick_bg_color=self._pick_bg_color,
            on_pipette_bg=lambda: self._activate_tool("pipette_bg"),
            on_generate_ai_bg=self._generate_ai_bg,
            on_clear_ai_bg=self._clear_bg_image,
        )
        self.bg_panel.grid(row=0, column=2, sticky=tk.NSEW, padx=(8, 0))

    # --- Undo Stack ---
    def _push_undo(self) -> None:
        self._undo_stack.append(copy.deepcopy(self.doc))
        if len(self._undo_stack) > 25:
            self._undo_stack.pop(0)

    def _undo(self) -> None:
        if not self._undo_stack:
            self.var_status.set("Nichts zum Rückgängigmachen vorhanden.")
            return
        self.doc = self._undo_stack.pop()
        if self.selected_layer_idx is not None and self.selected_layer_idx >= len(self.doc.layers):
            self.selected_layer_idx = len(self.doc.layers) - 1 if self.doc.layers else None
        self.var_status.set("↶ Schritt rückgängig gemacht.")
        self._sync_ui()

    # --- Sync & Selection ---
    def _get_selected_layer(self) -> Layer | None:
        if self.selected_layer_idx is not None and 0 <= self.selected_layer_idx < len(self.doc.layers):
            return self.doc.layers[self.selected_layer_idx]
        return None

    def _sync_ui(self) -> None:
        self.layer_panel.refresh_list(self.doc.layers, self.selected_layer_idx)
        self.layer_panel.sync_from_layer(self._get_selected_layer())
        self.canvas_view.refresh()

    def _select_layer(self, idx: int) -> None:
        if 0 <= idx < len(self.doc.layers):
            self.selected_layer_idx = idx
            self._sync_ui()

    def _on_panel_props_changed(self) -> None:
        lay = self._get_selected_layer()
        if not lay:
            return
        self.layer_panel.write_to_layer(lay)
        self.canvas_view.refresh()

    def _on_canvas_layer_changed(self) -> None:
        self.layer_panel.sync_from_layer(self._get_selected_layer())
        self.canvas_view.refresh()

    # --- Layer Actions ---
    def _add_photo_layers(self) -> None:
        paths = filedialog.askopenfilenames(
            title="Fotos hinzufügen",
            filetypes=[("Bilder", "*.jpg *.jpeg *.png *.webp *.bmp"), ("Alle Dateien", "*.*")],
            parent=self,
        )
        if not paths:
            return
        self._push_undo()
        for p in paths:
            path = Path(p)
            self.doc.layers.append(Layer(name=path.name, kind="image", image_path=path))
        self.selected_layer_idx = len(self.doc.layers) - 1
        key = self.bg_panel.var_layout_display.get().split("|", 1)[0].strip()
        LayerEngine.apply_layout_preset(self.doc, key, border_px=int(self.layer_panel.var_border.get()))
        self._sync_ui()

    def _add_text_layer(self) -> None:
        txt = simpledialog.askstring(
            "Text-Ebene hinzufügen", "Text eingeben:", initialvalue="Unvergessliche Momente", parent=self
        )
        if not txt or not txt.strip():
            return
        self._push_undo()
        self.doc.layers.append(
            Layer(
                name=f"Text: {txt.strip()[:16]}",
                kind="text",
                text=txt.strip(),
                x_rel=0.5,
                y_rel=0.88,
                font_size=54,
                text_color="#ffffff",
                shadow=True,
            )
        )
        self.selected_layer_idx = len(self.doc.layers) - 1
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
        self._push_undo()
        self.doc.layers.pop(self.selected_layer_idx)
        self.selected_layer_idx = len(self.doc.layers) - 1 if self.doc.layers else None
        self._sync_ui()

    # --- Crop, Cutout, Tools ---
    def _crop_layer(self) -> None:
        lay = self._get_selected_layer()
        if not lay or lay.kind != "image" or not lay.active_image_path():
            messagebox.showinfo("Hinweis", "Bitte zuerst eine Foto-Ebene auswählen.", parent=self)
            return

        def _done(box: tuple[float, float, float, float]) -> None:
            self._push_undo()
            lay.crop_box = box
            self.var_status.set(f"✂ Zuschnitt für '{lay.name}' übernommen.")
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
        self.var_status.set(f"🪄 Freistellen aktiv ({mode})…")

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
            self.var_status.set(f"🪄 Ebene '{lay.name}' freigestellt.")
            self._sync_ui()

    def _reset_cutout(self) -> None:
        lay = self._get_selected_layer()
        if not lay:
            return
        self._push_undo()
        lay.processed_path = None
        lay.crop_box = (0.0, 0.0, 1.0, 1.0)
        self.var_status.set(f"Ebene '{lay.name}' auf Original zurückgesetzt.")
        self._sync_ui()

    def _activate_tool(self, tool: str) -> None:
        self.canvas_view.set_tool(tool)
        if tool == "pipette_bg":
            self.var_status.set("🧪 Pipette: Klicke in die Vorschau für Hintergrundfarbe.")
        elif tool == "pipette_border":
            self.var_status.set("🧪 Pipette: Klicke in die Vorschau für Rahmen-/Textfarbe.")
        elif tool == "wand":
            self.var_status.set("🪄 Zauberstab: Klicke auf die Hintergrundfarbe im Foto.")

    def _on_canvas_tool_click(self, tool: str, rel_x: float, rel_y: float, hex_col: str | None) -> None:
        if tool == "pipette_bg" and hex_col:
            self._push_undo()
            self.doc.bg_color = hex_col
            self.doc.bg_image_path = None
            self.var_status.set(f"🧪 Hintergrundfarbe: {hex_col}")
            self.canvas_view.refresh()
        elif tool == "pipette_border" and hex_col:
            lay = self._get_selected_layer()
            if lay:
                self._push_undo()
                if lay.kind == "text":
                    lay.text_color = hex_col
                else:
                    lay.border_color = hex_col
                self.var_status.set(f"🧪 Ebenenfarbe: {hex_col}")
                self.canvas_view.refresh()
        elif tool == "wand":
            self._auto_cutout_layer(seed_rel=[(rel_x, rel_y)])

    # --- Presets, BG, AI ---
    def _apply_preset(self, layout_key: str) -> None:
        self._push_undo()
        LayerEngine.apply_layout_preset(
            self.doc, layout_key, border_px=int(self.layer_panel.var_border.get())
        )
        self._sync_ui()

    def _on_texture_change(self, tex_key: str) -> None:
        self._push_undo()
        self.doc.bg_texture = tex_key
        self.doc.bg_image_path = None
        self.canvas_view.refresh()

    def _pick_bg_color(self) -> None:
        chosen = colorchooser.askcolor(initialcolor=self.doc.bg_color, parent=self)
        if chosen and chosen[1]:
            self._push_undo()
            self.doc.bg_color = chosen[1]
            self.doc.bg_image_path = None
            self.canvas_view.refresh()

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
            self.canvas_view.refresh()

    def _clear_bg_image(self) -> None:
        self._push_undo()
        self.doc.bg_image_path = None
        self.var_status.set("KI-Hintergrund entfernt.")
        self.canvas_view.refresh()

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
        self.bg_panel.set_providers(labels, default_label)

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

        req = ImageRequest(prompt=prompt or "soft watercolor background, no text", width=1280, height=960)
        self.bg_panel.set_ai_busy(True)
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
        self.bg_panel.set_ai_busy(False)
        if error:
            self.var_status.set("KI-Hintergrund fehlgeschlagen.")
            messagebox.showerror("KI-Fehler", error, parent=self)
            return
        if path:
            self._push_undo()
            self.doc.bg_image_path = path
            self.var_status.set("KI-Hintergrund aktiv!")
            self.canvas_view.refresh()

    def _apply_collage(self) -> None:
        if not self.doc.layers:
            messagebox.showwarning("Keine Ebenen", "Bitte zuerst mindestens ein Foto hinzufügen.", parent=self)
            return
        try:
            # 1. Ebenen-Projekt für späteres Weiterbearbeiten sichern
            self.project_store.save(self.year, self.month, self.doc)
            # 2. Druckfertiges JPG rendern
            jpg_bytes = LayerEngine.render_jpeg_bytes(self.doc, target_width=2000, target_height=1500)
            out = self.app_data_dir / "images" / f"collage_{self.year}_{self.month:02d}.jpg"
            out.write_bytes(jpg_bytes)
            self.on_apply(out)
            self.destroy()
        except Exception as exc:
            messagebox.showerror("Collage-Fehler", str(exc), parent=self)
