from __future__ import annotations

import tkinter as tk
from collections.abc import Callable
from tkinter import ttk

from PIL import Image, ImageTk

from kalenderdings.core.renderer.layer_engine import Layer, LayerDocument, LayerEngine
from kalenderdings.gui.theme import PALETTE


class StudioCanvasView(ttk.LabelFrame):
    """Interaktive Arbeitsfläche: Maus-Drag, Mausrad-Zoom/Drehung, 4 Eckanfasser, Zoom, Drittel-Hilfslinien & Sperr-Schutz."""

    def __init__(
        self,
        parent: tk.Misc,
        get_doc: Callable[[], LayerDocument],
        get_selected_idx: Callable[[], int | None],
        on_select_layer: Callable[[int], None],
        on_before_change: Callable[[], None],
        on_layer_changed: Callable[[], None],
        on_tool_click: Callable[[str, float, float, str | None], None],
    ) -> None:
        super().__init__(
            parent,
            text="Arbeitsfläche (Ziehen = Verschieben • Mausrad = Größe • Shift+Rad = Drehen)",
            padding=8,
        )
        self.get_doc = get_doc
        self.get_selected_idx = get_selected_idx
        self.on_select_layer = on_select_layer
        self.on_before_change = on_before_change
        self.on_layer_changed = on_layer_changed
        self.on_tool_click = on_tool_click

        self._preview_pil: Image.Image | None = None
        self._preview_photo: ImageTk.PhotoImage | None = None
        self._preview_rect: tuple[int, int, int, int] = (0, 0, 1, 1)
        self._active_tool: str = "select"
        self._zoom_factor: float | None = None  # None = Einpassen
        self._show_grid: bool = False

        self._dragging: bool = False
        self._drag_offset: tuple[float, float] = (0.0, 0.0)
        self._drag_snapshot_taken: bool = False

        self.canvas = tk.Canvas(self, bg="#0b0f15", highlightthickness=0)
        self.canvas.pack(fill=tk.BOTH, expand=True)

        self.canvas.bind("<Configure>", lambda _e: self.refresh())
        self.canvas.bind("<ButtonPress-1>", self._on_press)
        self.canvas.bind("<B1-Motion>", self._on_drag)
        self.canvas.bind("<ButtonRelease-1>", self._on_release)
        self.canvas.bind("<MouseWheel>", self._on_wheel)
        self.canvas.bind("<Button-4>", lambda e: self._on_wheel(e, delta_override=120))
        self.canvas.bind("<Button-5>", lambda e: self._on_wheel(e, delta_override=-120))

    def set_tool(self, tool: str) -> None:
        self._active_tool = tool
        self.canvas.configure(cursor="crosshair" if tool != "select" else "")

    def set_zoom(self, zoom_label: str) -> None:
        if zoom_label == "Einpassen":
            self._zoom_factor = None
        else:
            try:
                self._zoom_factor = float(zoom_label.rstrip("%")) / 100.0
            except ValueError:
                self._zoom_factor = None
        self.refresh()

    def set_show_grid(self, show: bool) -> None:
        self._show_grid = show
        self.refresh()

    def _canvas_to_rel(self, x: int, y: int) -> tuple[float, float]:
        rx0, ry0, rw, rh = self._preview_rect
        return (x - rx0) / max(float(rw), 1.0), (y - ry0) / max(float(rh), 1.0)

    def _layer_box_rel(self, lay: Layer) -> tuple[float, float, float, float]:
        w = max(0.08, lay.width_rel)
        if lay.height_rel is not None:
            h = max(0.08, lay.height_rel)
        elif lay.kind == "text":
            h = 0.12
            w = max(0.28, len(lay.text) * 0.022)
        elif lay.kind == "empty":
            h = 0.22
        else:
            h = w * (1.16 if lay.polaroid_style else 0.78)
        return (lay.x_rel - w / 2, lay.y_rel - h / 2, lay.x_rel + w / 2, lay.y_rel + h / 2)

    def _hit_test(self, rel_x: float, rel_y: float) -> int | None:
        doc = self.get_doc()
        for idx in range(len(doc.layers) - 1, -1, -1):
            lay = doc.layers[idx]
            if not lay.visible:
                continue
            x0, y0, x1, y1 = self._layer_box_rel(lay)
            if x0 <= rel_x <= x1 and y0 <= rel_y <= y1:
                return idx
        return None

    def _on_press(self, event: tk.Event) -> None:
        if self._preview_pil is None:
            return
        rel_x, rel_y = self._canvas_to_rel(event.x, event.y)
        if not (0.0 <= rel_x <= 1.0 and 0.0 <= rel_y <= 1.0):
            return

        if self._active_tool != "select":
            tool = self._active_tool
            self.set_tool("select")
            hex_col: str | None = None
            if tool in ("pipette_bg", "pipette_border"):
                px_x = max(0, min(self._preview_pil.width - 1, int(rel_x * self._preview_pil.width)))
                px_y = max(0, min(self._preview_pil.height - 1, int(rel_y * self._preview_pil.height)))
                r, g, b = self._preview_pil.convert("RGB").getpixel((px_x, px_y))
                hex_col = f"#{r:02x}{g:02x}{b:02x}"
            self.on_tool_click(tool, rel_x, rel_y, hex_col)
            return

        hit = self._hit_test(rel_x, rel_y)
        if hit is not None:
            self.on_select_layer(hit)
            lay = self.get_doc().layers[hit]
            if lay.locked:
                return
            self._dragging = True
            self._drag_snapshot_taken = False
            self._drag_offset = (lay.x_rel - rel_x, lay.y_rel - rel_y)
            self.canvas.configure(cursor="fleur")
            self.refresh()

    def _on_drag(self, event: tk.Event) -> None:
        if not self._dragging:
            return
        idx = self.get_selected_idx()
        doc = self.get_doc()
        if idx is None or not (0 <= idx < len(doc.layers)):
            return
        lay = doc.layers[idx]
        if lay.locked:
            return

        if not self._drag_snapshot_taken:
            self.on_before_change()
            self._drag_snapshot_taken = True

        rel_x, rel_y = self._canvas_to_rel(event.x, event.y)
        nx = max(0.0, min(1.0, rel_x + self._drag_offset[0]))
        ny = max(0.0, min(1.0, rel_y + self._drag_offset[1]))

        if abs(nx - 0.5) < 0.015:
            nx = 0.5
        if abs(ny - 0.5) < 0.015:
            ny = 0.5

        lay.x_rel = nx
        lay.y_rel = ny
        self.on_layer_changed()

    def _on_release(self, _event: tk.Event) -> None:
        if self._dragging:
            self._dragging = False
            self.canvas.configure(cursor="")

    def _on_wheel(self, event: tk.Event, delta_override: int | None = None) -> None:
        idx = self.get_selected_idx()
        doc = self.get_doc()
        if idx is None or not (0 <= idx < len(doc.layers)):
            return
        lay = doc.layers[idx]
        if lay.locked:
            return
        delta = delta_override if delta_override is not None else getattr(event, "delta", 0)
        step = 1 if delta > 0 else -1
        self.on_before_change()
        shift_held = bool(getattr(event, "state", 0) & 0x0001)
        if shift_held:
            lay.rotation = max(-180.0, min(180.0, lay.rotation + step * 3.0))
        else:
            lay.width_rel = max(0.08, min(1.5, lay.width_rel + step * 0.03))
            if lay.height_rel is not None:
                lay.height_rel = max(0.08, min(1.5, lay.height_rel + step * 0.03))
        self.on_layer_changed()

    def refresh(self) -> None:
        self.canvas.delete("all")
        cw = max(self.canvas.winfo_width(), 420)
        ch = max(self.canvas.winfo_height(), 320)
        doc = self.get_doc()

        if not doc.layers and doc.bg_texture == "none" and not doc.bg_transparent and not doc.bg_image_path:
            self.canvas.create_text(
                cw / 2,
                ch / 2,
                text="Links auf 'Foto' (O), 'Leere' (N) oder oben eine Vorlage wählen.",
                fill=PALETTE["fg_muted"],
                justify=tk.CENTER,
                font=("Segoe UI", 10),
            )
            return

        try:
            rendered = LayerEngine.render_image(doc, target_width=800, target_height=600, show_checkerboard=True)
            if self._zoom_factor is None:
                disp = rendered.copy()
                disp.thumbnail((max(80, cw - 20), max(80, ch - 20)))
            else:
                zw = max(80, int(rendered.width * self._zoom_factor))
                zh = max(60, int(rendered.height * self._zoom_factor))
                disp = rendered.resize((zw, zh), Image.Resampling.BILINEAR)

            self._preview_pil = disp
            self._preview_photo = ImageTk.PhotoImage(disp)
            rx0 = (cw - disp.width) // 2
            ry0 = (ch - disp.height) // 2
            self._preview_rect = (rx0, ry0, disp.width, disp.height)
            self.canvas.create_image(rx0, ry0, anchor=tk.NW, image=self._preview_photo)

            # Drittel-Hilfslinien (Rule of Thirds)
            if self._show_grid:
                for frac in (1 / 3, 2 / 3):
                    gx = rx0 + disp.width * frac
                    gy = ry0 + disp.height * frac
                    self.canvas.create_line(gx, ry0, gx, ry0 + disp.height, fill="#475569", dash=(3, 3))
                    self.canvas.create_line(rx0, gy, rx0 + disp.width, gy, fill="#475569", dash=(3, 3))

            sel_idx = self.get_selected_idx()
            if sel_idx is not None and 0 <= sel_idx < len(doc.layers):
                lay = doc.layers[sel_idx]
                if lay.visible:
                    bx0, by0, bx1, by1 = self._layer_box_rel(lay)
                    px0 = rx0 + bx0 * disp.width
                    py0 = ry0 + by0 * disp.height
                    px1 = rx0 + bx1 * disp.width
                    py1 = ry0 + by1 * disp.height
                    outline_col = PALETTE["amber"] if lay.locked else PALETTE["teal_bright"]
                    self.canvas.create_rectangle(
                        px0, py0, px1, py1, outline=outline_col, width=2, dash=(6, 3)
                    )
                    hs = 4
                    for hx, hy in ((px0, py0), (px1, py0), (px0, py1), (px1, py1)):
                        self.canvas.create_rectangle(
                            hx - hs, hy - hs, hx + hs, hy + hs, fill=outline_col, outline="#061316", width=1
                        )
        except Exception as exc:
            self.canvas.create_text(cw / 2, ch / 2, text=str(exc), fill="#f87171")
