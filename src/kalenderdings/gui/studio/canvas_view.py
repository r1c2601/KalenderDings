from __future__ import annotations

import math
import tkinter as tk
from collections.abc import Callable
from tkinter import ttk

from PIL import Image, ImageTk

from kalenderdings.core.renderer.layer_engine import Layer, LayerDocument, LayerEngine
from kalenderdings.core.renderer.selection_engine import SelectionShape
from kalenderdings.gui.theme import PALETTE

HANDLE_CURSORS: dict[str, str] = {
    "nw": "size_nw_se",
    "se": "size_nw_se",
    "ne": "size_ne_sw",
    "sw": "size_ne_sw",
    "n": "size_ns",
    "s": "size_ns",
    "e": "size_we",
    "w": "size_we",
    "rot": "exchange",
}

SELECTION_TOOLS = {"select_rect", "select_ellipse", "select_lasso"}


def compute_rotated_angle(
    center_px: tuple[float, float],
    mouse_px: tuple[float, float],
    snap_15: bool = False,
) -> float:
    dx = mouse_px[0] - center_px[0]
    dy = mouse_px[1] - center_px[1]
    if math.hypot(dx, dy) < 2.0:
        return 0.0
    cw_deg = math.degrees(math.atan2(dx, -dy))
    pil_deg = -cw_deg
    while pil_deg > 180.0:
        pil_deg -= 360.0
    while pil_deg < -180.0:
        pil_deg += 360.0
    if snap_15:
        pil_deg = round(pil_deg / 15.0) * 15.0
    return float(round(pil_deg, 1))


def compute_resized_layer_geometry(
    lay: Layer,
    handle: str,
    start_box: tuple[float, float, float, float],
    start_font_size: int,
    rel_x: float,
    rel_y: float,
    keep_aspect: bool = True,
) -> None:
    """Skaliert eine Ebene über 8 Anfasser. Ecken skalieren standardmäßig proportional (Shift = frei)."""
    x0, y0, x1, y1 = start_box
    nx0, ny0, nx1, ny1 = x0, y0, x1, y1
    min_w = 0.06
    min_h = 0.05
    old_w = max(0.01, x1 - x0)
    old_h = max(0.01, y1 - y0)

    is_corner = handle in ("nw", "ne", "se", "sw")

    if "w" in handle:
        nx0 = max(-0.2, min(x1 - min_w, rel_x))
    if "e" in handle:
        nx1 = min(1.2, max(x0 + min_w, rel_x))
    if "n" in handle:
        ny0 = max(-0.2, min(y1 - min_h, rel_y))
    if "s" in handle:
        ny1 = min(1.2, max(y0 + min_h, rel_y))

    new_w = max(min_w, min(1.6, nx1 - nx0))
    new_h = max(min_h, min(1.6, ny1 - ny0))

    # Ecken standardmäßig proportional (wie in modernem Photoshop; Shift löst Seitenverhältnis)
    if is_corner and keep_aspect:
        scale_w = new_w / old_w
        scale_h = new_h / old_h
        factor = scale_w if abs(scale_w - 1.0) >= abs(scale_h - 1.0) else scale_h
        factor = max(min_w / old_w, min(1.6 / old_w, factor))
        new_w = max(min_w, min(1.6, old_w * factor))
        new_h = max(min_h, min(1.6, old_h * factor))
        # Gegenüberliegende Ecke als Anker festhalten
        if "w" in handle:
            nx0 = x1 - new_w
            nx1 = x1
        else:
            nx0 = x0
            nx1 = x0 + new_w
        if "n" in handle:
            ny0 = y1 - new_h
            ny1 = y1
        else:
            ny0 = y0
            ny1 = y0 + new_h

    if lay.kind == "text":
        if handle in ("n", "s"):
            ratio = new_h / old_h
        elif handle in ("e", "w"):
            ratio = new_w / old_w
        else:
            ratio = new_w / old_w if keep_aspect else max(new_w / old_w, new_h / old_h)
        lay.font_size = max(12, min(260, int(round(start_font_size * ratio))))
        lay.width_rel = max(0.10, min(1.5, new_w))
        lay.x_rel = max(0.0, min(1.0, (nx0 + nx1) / 2.0))
        lay.y_rel = max(0.0, min(1.0, (ny0 + ny1) / 2.0))
        return

    lay.x_rel = max(0.0, min(1.0, (nx0 + nx1) / 2.0))
    lay.y_rel = max(0.0, min(1.0, (ny0 + ny1) / 2.0))
    lay.width_rel = max(0.06, min(1.5, new_w))
    if lay.kind == "image" and is_corner and keep_aspect:
        if lay.polaroid_style or lay.height_rel is None:
            lay.height_rel = None
        else:
            lay.height_rel = max(0.05, min(1.5, new_h))
    else:
        lay.height_rel = max(0.05, min(1.5, new_h))


def compute_precision_move(
    start_pos: tuple[float, float],
    start_mouse: tuple[float, float],
    cur_mouse: tuple[float, float],
    fine_mode: bool = False,
    disable_snap: bool = False,
) -> tuple[float, float]:
    factor = 0.2 if fine_mode else 1.0
    dx = (cur_mouse[0] - start_mouse[0]) * factor
    dy = (cur_mouse[1] - start_mouse[1]) * factor
    nx = max(0.0, min(1.0, start_pos[0] + dx))
    ny = max(0.0, min(1.0, start_pos[1] + dy))
    if not disable_snap and not fine_mode:
        if abs(nx - 0.5) < 0.012:
            nx = 0.5
        if abs(ny - 0.5) < 0.012:
            ny = 0.5
    return nx, ny


class StudioCanvasView(ttk.LabelFrame):
    def __init__(
        self,
        parent: tk.Misc,
        get_doc: Callable[[], LayerDocument],
        get_selected_idx: Callable[[], int | None],
        on_select_layer: Callable[[int | None], None],
        on_before_change: Callable[[], None],
        on_layer_changed: Callable[[], None],
        on_tool_click: Callable[[str, float, float, str | None], None],
        on_brush_stroke: Callable[[str, list[tuple[float, float]]], None] | None = None,
        on_edit_text_layer: Callable[[int], None] | None = None,
        get_brush_preview: Callable[[], tuple[int, str]] | None = None,
        on_brush_size_delta: Callable[[int], None] | None = None,
        get_selection: Callable[[], SelectionShape | None] | None = None,
        on_selection_changed: Callable[[SelectionShape | None], None] | None = None,
        on_clone_stroke: Callable[[tuple[float, float], list[tuple[float, float]]], None] | None = None,
        on_clone_source_set: Callable[[tuple[float, float]], None] | None = None,
        on_zoom_synced: Callable[[int], None] | None = None,
        on_context_action: Callable[[str], None] | None = None,
        on_gradient_draw: Callable[[str, tuple[float, float], tuple[float, float]], None] | None = None,
        on_fill_click: Callable[[float, float], None] | None = None,
    ) -> None:
        super().__init__(parent, text="Arbeitsfläche", padding=6)
        self.get_doc = get_doc
        self.get_selected_idx = get_selected_idx
        self.on_select_layer = on_select_layer
        self.on_before_change = on_before_change
        self.on_layer_changed = on_layer_changed
        self.on_tool_click = on_tool_click
        self.on_brush_stroke = on_brush_stroke
        self.on_edit_text_layer = on_edit_text_layer
        self.get_brush_preview = get_brush_preview
        self.on_brush_size_delta = on_brush_size_delta
        self.get_selection = get_selection
        self.on_selection_changed = on_selection_changed
        self.on_clone_stroke = on_clone_stroke
        self.on_clone_source_set = on_clone_source_set
        self.on_zoom_synced = on_zoom_synced
        self.on_context_action = on_context_action
        self.on_gradient_draw = on_gradient_draw
        self.on_fill_click = on_fill_click

        self._preview_pil: Image.Image | None = None
        self._preview_photo: ImageTk.PhotoImage | None = None
        self._preview_rect: tuple[int, int, int, int] = (0, 0, 1, 1)
        self._active_tool: str = "select"
        self._zoom_factor: float | None = None
        self._show_grid: bool = False
        self._show_print_guides: bool = False
        self._bypass_color_layer_id: str | None = None
        self._grad_start_rel: tuple[float, float] = (0.0, 0.0)
        self._space_pan_active: bool = False

        self._drag_mode: str | None = None
        self._drag_handle: str | None = None
        self._drag_start_box: tuple[float, float, float, float] = (0.0, 0.0, 1.0, 1.0)
        self._drag_start_font_size: int = 44
        self._drag_start_pos: tuple[float, float] = (0.5, 0.5)
        self._drag_start_mouse: tuple[float, float] = (0.5, 0.5)
        self._rot_center_px: tuple[float, float] = (0.0, 0.0)
        self._drag_snapshot_taken: bool = False
        self._handle_positions: dict[str, tuple[float, float]] = {}

        self._snap_x_active: bool = False
        self._snap_y_active: bool = False
        self._hud_text: str | None = None
        self._hud_pos: tuple[float, float] = (0.0, 0.0)

        self._stroke_points_rel: list[tuple[float, float]] = []
        self._stroke_last_px: tuple[float, float] | None = None
        self._last_hover_px: tuple[float, float] | None = None
        self._clone_source_rel: tuple[float, float] | None = None

        self._sel_start_rel: tuple[float, float] = (0.0, 0.0)
        self._sel_lasso_rel: list[tuple[float, float]] = []

        self.grid_rowconfigure(0, weight=1)
        self.grid_columnconfigure(0, weight=1)

        self.canvas = tk.Canvas(self, bg="#0b0f15", highlightthickness=0)
        self.v_scroll = ttk.Scrollbar(self, orient=tk.VERTICAL, command=self.canvas.yview)
        self.h_scroll = ttk.Scrollbar(self, orient=tk.HORIZONTAL, command=self.canvas.xview)
        self.canvas.configure(xscrollcommand=self.h_scroll.set, yscrollcommand=self.v_scroll.set)

        self.canvas.grid(row=0, column=0, sticky="nsew")
        self.v_scroll.grid(row=0, column=1, sticky="ns")
        self.h_scroll.grid(row=1, column=0, sticky="ew")

        self.canvas.bind("<Configure>", lambda _e: self.refresh())
        self.canvas.bind("<Motion>", self._on_motion)
        self.canvas.bind("<Leave>", lambda _e: self.canvas.delete("brush_cursor"))
        self.canvas.bind("<ButtonPress-1>", self._on_press)
        self.canvas.bind("<ButtonPress-3>", self._on_right_click)
        self.canvas.bind("<Double-Button-1>", self._on_double_click)
        self.canvas.bind("<B1-Motion>", self._on_drag)
        self.canvas.bind("<ButtonRelease-1>", self._on_release)
        self.canvas.bind("<MouseWheel>", self._on_wheel)
        self.canvas.bind("<Button-4>", lambda e: self._on_wheel(e, delta_override=120))
        self.canvas.bind("<Button-5>", lambda e: self._on_wheel(e, delta_override=-120))

    def _safe_set_cursor(self, cursor_name: str) -> None:
        try:
            self.canvas.configure(cursor=cursor_name)
        except tk.TclError:
            fallback = {
                "size_nw_se": "top_left_corner",
                "size_ne_sw": "top_right_corner",
                "size_ns": "sb_v_double_arrow",
                "size_we": "sb_h_double_arrow",
                "exchange": "hand2",
            }.get(cursor_name, "")
            try:
                self.canvas.configure(cursor=fallback)
            except tk.TclError:
                pass

    def _preview_dims(self) -> tuple[int, int]:
        return self.get_doc().scaled_size(max_side=800)

    def set_space_pan(self, active: bool) -> None:
        self._space_pan_active = active
        if active:
            self._safe_set_cursor("fleur")
        else:
            self.set_tool(self._active_tool)

    def set_tool(self, tool: str) -> None:
        self._active_tool = tool
        self.canvas.delete("brush_cursor")
        if self._space_pan_active:
            self._safe_set_cursor("fleur")
        elif tool != "select":
            self._safe_set_cursor("crosshair")
        else:
            self._safe_set_cursor("")

    def set_zoom(self, zoom_label: str) -> None:
        if zoom_label == "Einpassen":
            self._zoom_factor = None
        else:
            try:
                pct = max(25.0, min(300.0, float(zoom_label.rstrip("%").strip())))
                self._zoom_factor = pct / 100.0
            except ValueError:
                self._zoom_factor = None
        self.refresh()

    def set_zoom_percent(self, percent: float | None) -> None:
        if percent is None:
            self._zoom_factor = None
        else:
            self._zoom_factor = max(0.25, min(3.0, float(percent) / 100.0))
        self.refresh()

    def set_show_grid(self, show: bool) -> None:
        self._show_grid = show
        self.refresh()

    def set_show_print_guides(self, show: bool) -> None:
        self._show_print_guides = show
        self.refresh()

    def set_bypass_color_layer(self, layer_id: str | None) -> None:
        self._bypass_color_layer_id = layer_id
        self.refresh()

    def _event_canvas_xy(self, event: tk.Event) -> tuple[float, float]:
        return float(self.canvas.canvasx(event.x)), float(self.canvas.canvasy(event.y))

    def _canvas_to_rel(self, cx: float, cy: float) -> tuple[float, float]:
        rx0, ry0, rw, rh = self._preview_rect
        return (cx - rx0) / max(float(rw), 1.0), (cy - ry0) / max(float(rh), 1.0)

    def _rel_to_canvas(self, rx: float, ry: float) -> tuple[float, float]:
        rx0, ry0, rw, rh = self._preview_rect
        return (rx0 + rx * rw, ry0 + ry * rh)

    def layer_box_rel(self, lay: Layer) -> tuple[float, float, float, float]:
        pw, ph = self._preview_dims()
        return LayerEngine.get_layer_rect_rel(self.get_doc(), lay, target_width=pw, target_height=ph)

    def _hit_handle(self, px: float, py: float, radius_px: float = 11.0) -> str | None:
        for name, (hx, hy) in self._handle_positions.items():
            rad = radius_px + 2.0 if name == "rot" else radius_px
            if abs(px - hx) <= rad and abs(py - hy) <= rad:
                return name
        return None

    def _hit_test(self, rel_x: float, rel_y: float) -> int | None:
        pw, ph = self._preview_dims()
        return LayerEngine.hit_test_layers(self.get_doc(), rel_x, rel_y, target_width=pw, target_height=ph)

    def _on_right_click(self, event: tk.Event) -> None:
        if self._preview_pil is None or not self.on_context_action:
            return
        cx, cy = self._event_canvas_xy(event)
        rel_x, rel_y = self._canvas_to_rel(cx, cy)
        if 0.0 <= rel_x <= 1.0 and 0.0 <= rel_y <= 1.0:
            hit = self._hit_test(rel_x, rel_y)
            if hit is not None:
                self.on_select_layer(hit)

        sel_idx = self.get_selected_idx()
        doc = self.get_doc()
        menu = tk.Menu(
            self,
            tearoff=False,
            bg=PALETTE["bg_card"],
            fg=PALETTE["fg_primary"],
            activebackground=PALETTE["teal"],
            activeforeground="#061316",
        )
        if sel_idx is not None and 0 <= sel_idx < len(doc.layers):
            lay = doc.layers[sel_idx]
            menu.add_command(label="↔  Frei transformieren (Strg+T)", command=lambda: self.on_context_action("transform"))
            menu.add_command(label="⧉  Ebene duplizieren (Strg+J)", command=lambda: self.on_context_action("duplicate"))
            menu.add_separator()
            menu.add_command(label="⤒  Ganz nach vorne", command=lambda: self.on_context_action("bring_front"))
            menu.add_command(label="⤓  Ganz nach hinten", command=lambda: self.on_context_action("send_back"))
            menu.add_separator()
            menu.add_command(label="🎭  Ebenenmaske hinzufügen", command=lambda: self.on_context_action("add_mask"))
            clip_lbl = "✂  Schnittmaske lösen" if lay.clipped_to_below else "↳  Schnittmaske (In Ebene darunter einpassen)"
            menu.add_command(label=clip_lbl, command=lambda: self.on_context_action("toggle_clip"))
            menu.add_command(label="⬇  Mit Ebene darunter zusammenführen (Strg+E)", command=lambda: self.on_context_action("merge_down"))
            menu.add_command(label="💾  Nur diese Ebene als PNG exportieren…", command=lambda: self.on_context_action("export_layer_png"))
            menu.add_command(label="✏  Ebene umbenennen…", command=lambda: self.on_context_action("rename"))
            lock_lbl = "🔓  Entsperren" if lay.locked else "🔒  Sperren"
            menu.add_command(label=lock_lbl, command=lambda: self.on_context_action("toggle_lock"))
            menu.add_separator()
            menu.add_command(label="🗑  Ebene löschen (Entf)", command=lambda: self.on_context_action("delete"))
        else:
            menu.add_command(label="🖼  Foto einfügen (O)", command=lambda: self.on_context_action("add_photo"))
            menu.add_command(label="T  Text hinzufügen (T)", command=lambda: self.on_context_action("add_text"))
            menu.add_command(label="⇄  Hoch / Quer tauschen", command=lambda: self.on_context_action("swap_ori"))
        try:
            menu.tk_popup(event.x_root, event.y_root)
        finally:
            menu.grab_release()

    def _draw_brush_cursor(self, cx: float, cy: float) -> None:
        self.canvas.delete("brush_cursor")
        if self._active_tool not in ("brush", "eraser", "clone") or self._preview_pil is None:
            return
        doc = self.get_doc()
        size_px, col = self.get_brush_preview() if self.get_brush_preview else (24, "#14b8a6")
        disp_w = max(1, self._preview_rect[2])
        r = max(2.0, (size_px * disp_w / max(float(doc.width), 1.0)) / 2.0)
        outline = "#f87171" if self._active_tool == "eraser" else ("#fbbf24" if self._active_tool == "clone" else col)
        self.canvas.create_oval(cx - r, cy - r, cx + r, cy + r, outline="#0b0f15", width=3, tags="brush_cursor")
        self.canvas.create_oval(cx - r, cy - r, cx + r, cy + r, outline=outline, width=1.5, tags="brush_cursor")

    def _draw_selection_overlay(self, sel: SelectionShape) -> None:
        if not sel.is_valid():
            return
        if sel.kind == "lasso" and len(sel.points) >= 3:
            coords: list[float] = []
            for rx, ry in sel.points:
                cx, cy = self._rel_to_canvas(rx, ry)
                coords.extend([cx, cy])
            self.canvas.create_polygon(coords, outline="#0b0f15", fill="", width=3, tags="sel_overlay")
            self.canvas.create_polygon(coords, outline="#38bdf8", fill="", width=1.5, dash=(5, 4), tags="sel_overlay")
        else:
            sx0, sy0, sx1, sy1 = sel.normalized_box()
            p0 = self._rel_to_canvas(sx0, sy0)
            p1 = self._rel_to_canvas(sx1, sy1)
            fn = self.canvas.create_oval if sel.kind == "ellipse" else self.canvas.create_rectangle
            fn(p0[0], p0[1], p1[0], p1[1], outline="#0b0f15", width=3, tags="sel_overlay")
            fn(p0[0], p0[1], p1[0], p1[1], outline="#38bdf8", width=1.5, dash=(5, 4), tags="sel_overlay")
        if sel.inverted:
            rx0, ry0, rw, rh = self._preview_rect
            self.canvas.create_rectangle(
                rx0 + 2, ry0 + 2, rx0 + rw - 2, ry0 + rh - 2,
                outline="#fbbf24", width=2, dash=(6, 4), tags="sel_overlay"
            )

    def _on_motion(self, event: tk.Event) -> None:
        cx, cy = self._event_canvas_xy(event)
        self._last_hover_px = (cx, cy)
        if self._space_pan_active:
            self._safe_set_cursor("fleur")
            return
        if self._active_tool in ("brush", "eraser", "clone"):
            self._draw_brush_cursor(cx, cy)
            return
        if self._drag_mode is not None or self._active_tool != "select":
            return
        handle = self._hit_handle(cx, cy)
        if handle:
            self._safe_set_cursor(HANDLE_CURSORS.get(handle, ""))
            return
        self._safe_set_cursor("")

    def _on_double_click(self, event: tk.Event) -> None:
        if self._active_tool != "select" or self._preview_pil is None or self._space_pan_active:
            return
        cx, cy = self._event_canvas_xy(event)
        rel_x, rel_y = self._canvas_to_rel(cx, cy)
        hit = self._hit_test(rel_x, rel_y)
        if hit is not None:
            doc = self.get_doc()
            if doc.layers[hit].kind == "text" and self.on_edit_text_layer:
                self.on_select_layer(hit)
                self.on_edit_text_layer(hit)

    def _on_press(self, event: tk.Event) -> None:
        if self._preview_pil is None:
            return

        if self._space_pan_active:
            self._drag_mode = "pan"
            self.canvas.scan_mark(event.x, event.y)
            return

        cx, cy = self._event_canvas_xy(event)
        rel_x, rel_y = self._canvas_to_rel(cx, cy)

        if self._active_tool in ("gradient_linear", "gradient_radial"):
            rx = max(0.0, min(1.0, rel_x))
            ry = max(0.0, min(1.0, rel_y))
            self._drag_mode = "gradient"
            self._grad_start_rel = (rx, ry)
            self.canvas.delete("grad_preview")
            return

        if self._active_tool == "fill_bucket":
            if 0.0 <= rel_x <= 1.0 and 0.0 <= rel_y <= 1.0 and self.on_fill_click:
                self.on_fill_click(rel_x, rel_y)
            return

        if self._active_tool in SELECTION_TOOLS:
            rx = max(0.0, min(1.0, rel_x))
            ry = max(0.0, min(1.0, rel_y))
            self._drag_mode = "select_shape"
            self._sel_start_rel = (rx, ry)
            self._sel_lasso_rel = [(rx, ry)]
            self.canvas.delete("sel_preview")
            return

        if self._active_tool == "clone":
            if not (0.0 <= rel_x <= 1.0 and 0.0 <= rel_y <= 1.0):
                return
            state = int(getattr(event, "state", 0))
            alt_held = bool(state & 0x0008 or state & 0x20000)
            if alt_held or self._clone_source_rel is None:
                self._clone_source_rel = (rel_x, rel_y)
                if self.on_clone_source_set:
                    self.on_clone_source_set(self._clone_source_rel)
                self.refresh()
                return
            self._drag_mode = "clone"
            self._stroke_points_rel = [(rel_x, rel_y)]
            self._stroke_last_px = (cx, cy)
            self._draw_brush_cursor(cx, cy)
            return

        if self._active_tool in ("brush", "eraser"):
            if not (0.0 <= rel_x <= 1.0 and 0.0 <= rel_y <= 1.0):
                return
            self._drag_mode = "stroke"
            self._stroke_points_rel = [(rel_x, rel_y)]
            self._stroke_last_px = (cx, cy)
            doc = self.get_doc()
            size_px, col = self.get_brush_preview() if self.get_brush_preview else (24, "#14b8a6")
            r = max(1.5, (size_px * self._preview_rect[2] / max(float(doc.width), 1.0)) / 2.0)
            dot_col = "#f87171" if self._active_tool == "eraser" else col
            self.canvas.create_oval(
                cx - r, cy - r, cx + r, cy + r, fill=dot_col, outline="", tags="stroke_preview"
            )
            self._draw_brush_cursor(cx, cy)
            return

        if self._active_tool != "select":
            if not (0.0 <= rel_x <= 1.0 and 0.0 <= rel_y <= 1.0):
                return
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

        sel_idx = self.get_selected_idx()
        doc = self.get_doc()
        if sel_idx is not None and 0 <= sel_idx < len(doc.layers):
            lay = doc.layers[sel_idx]
            if lay.visible and not lay.locked:
                handle = self._hit_handle(cx, cy, radius_px=11.0)
                if handle == "rot":
                    self._drag_mode = "rotate"
                    self._drag_handle = "rot"
                    self._rot_center_px = self._rel_to_canvas(lay.x_rel, lay.y_rel)
                    self._drag_snapshot_taken = False
                    self._safe_set_cursor("exchange")
                    return
                if handle is not None:
                    self._drag_mode = "resize"
                    self._drag_handle = handle
                    self._drag_start_box = self.layer_box_rel(lay)
                    self._drag_start_font_size = int(lay.font_size)
                    self._drag_snapshot_taken = False
                    self._safe_set_cursor(HANDLE_CURSORS.get(handle, ""))
                    return

        if not (0.0 <= rel_x <= 1.0 and 0.0 <= rel_y <= 1.0):
            self.on_select_layer(None)
            return

        hit = self._hit_test(rel_x, rel_y)
        if hit is not None:
            self.on_select_layer(hit)
            lay = doc.layers[hit]
            if lay.locked:
                return
            self._drag_mode = "move"
            self._drag_handle = None
            self._drag_snapshot_taken = False
            self._drag_start_pos = (lay.x_rel, lay.y_rel)
            self._drag_start_mouse = (rel_x, rel_y)
            self._safe_set_cursor("fleur")
            self.refresh()
        else:
            self.on_select_layer(None)

    def _on_drag(self, event: tk.Event) -> None:
        if self._drag_mode is None:
            return
        if self._drag_mode == "pan":
            self.canvas.scan_dragto(event.x, event.y, gain=1)
            return

        cx, cy = self._event_canvas_xy(event)
        rel_x, rel_y = self._canvas_to_rel(cx, cy)

        if self._drag_mode == "gradient":
            self.canvas.delete("grad_preview")
            p0 = self._rel_to_canvas(*self._grad_start_rel)
            self.canvas.create_line(p0[0], p0[1], cx, cy, fill="#0b0f15", width=4, tags="grad_preview")
            self.canvas.create_line(p0[0], p0[1], cx, cy, fill="#fbbf24", width=2, arrow=tk.LAST, tags="grad_preview")
            self.canvas.create_oval(p0[0] - 4, p0[1] - 4, p0[0] + 4, p0[1] + 4, fill="#14b8a6", outline="#0b0f15", tags="grad_preview")
            return

        if self._drag_mode == "gradient":
            self._drag_mode = None
            self.canvas.delete("grad_preview")
            cx, cy = self._event_canvas_xy(event)
            rx, ry = self._canvas_to_rel(cx, cy)
            end_rel = (max(0.0, min(1.0, rx)), max(0.0, min(1.0, ry)))
            mode = "radial" if self._active_tool == "gradient_radial" else "linear"
            if self.on_gradient_draw:
                self.on_gradient_draw(mode, self._grad_start_rel, end_rel)
            return

        if self._drag_mode == "select_shape":
            rx = max(0.0, min(1.0, rel_x))
            ry = max(0.0, min(1.0, rel_y))
            self.canvas.delete("sel_preview")
            if self._active_tool == "select_lasso":
                self._sel_lasso_rel.append((rx, ry))
                if len(self._sel_lasso_rel) >= 2:
                    pts: list[float] = []
                    for px_r, py_r in self._sel_lasso_rel:
                        px_c, py_c = self._rel_to_canvas(px_r, py_r)
                        pts.extend([px_c, py_c])
                    self.canvas.create_line(pts, fill="#38bdf8", width=1.5, dash=(4, 3), tags="sel_preview")
            else:
                p0 = self._rel_to_canvas(*self._sel_start_rel)
                p1 = self._rel_to_canvas(rx, ry)
                fn = self.canvas.create_oval if self._active_tool == "select_ellipse" else self.canvas.create_rectangle
                fn(p0[0], p0[1], p1[0], p1[1], outline="#38bdf8", width=1.5, dash=(5, 4), tags="sel_preview")
            return

        if self._drag_mode in ("stroke", "clone"):
            self._stroke_points_rel.append((rel_x, rel_y))
            doc = self.get_doc()
            size_px, col = self.get_brush_preview() if self.get_brush_preview else (24, "#14b8a6")
            lw = max(2, int(round(size_px * self._preview_rect[2] / max(float(doc.width), 1.0))))
            if self._stroke_last_px is not None:
                line_col = "#fbbf24" if self._drag_mode == "clone" else ("#f87171" if self._active_tool == "eraser" else col)
                self.canvas.create_line(
                    self._stroke_last_px[0], self._stroke_last_px[1], cx, cy,
                    fill=line_col, width=lw, capstyle=tk.ROUND, smooth=True, tags="stroke_preview",
                )
            self._stroke_last_px = (cx, cy)
            self._draw_brush_cursor(cx, cy)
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

        state = int(getattr(event, "state", 0))
        shift_held = bool(state & 0x0001)

        if self._drag_mode == "rotate":
            lay.rotation = compute_rotated_angle(self._rot_center_px, (cx, cy), snap_15=shift_held)
            self._hud_text = f"{lay.rotation:+.0f}°"
            self._hud_pos = (cx + 16, cy - 16)
            self.on_layer_changed()
            return

        if self._drag_mode == "resize" and self._drag_handle is not None:
            compute_resized_layer_geometry(
                lay=lay,
                handle=self._drag_handle,
                start_box=self._drag_start_box,
                start_font_size=self._drag_start_font_size,
                rel_x=rel_x,
                rel_y=rel_y,
                keep_aspect=not shift_held,
            )
            if lay.kind == "text":
                self._hud_text = f"{lay.font_size} pt"
            else:
                w_px = int(round(lay.width_rel * doc.width))
                h_px = int(round((lay.height_rel or lay.width_rel) * doc.height))
                self._hud_text = f"{w_px} × {h_px} px"
            self._hud_pos = (cx + 16, cy - 16)
            self.on_layer_changed()
            return

        if self._drag_mode == "move":
            fine_mode = bool(state & 0x0004)
            disable_snap = bool(state & 0x0008 or state & 0x20000)
            nx, ny = compute_precision_move(
                self._drag_start_pos,
                self._drag_start_mouse,
                (rel_x, rel_y),
                fine_mode=fine_mode,
                disable_snap=disable_snap,
            )
            lay.x_rel = nx
            lay.y_rel = ny
            self._snap_x_active = (not disable_snap and not fine_mode and abs(nx - 0.5) < 1e-6)
            self._snap_y_active = (not disable_snap and not fine_mode and abs(ny - 0.5) < 1e-6)
            self.on_layer_changed()

    def _on_release(self, event: tk.Event) -> None:
        self._snap_x_active = False
        self._snap_y_active = False
        self._hud_text = None

        if self._drag_mode == "pan":
            self._drag_mode = None
            return

        if self._drag_mode == "select_shape":
            self._drag_mode = None
            self.canvas.delete("sel_preview")
            cx, cy = self._event_canvas_xy(event)
            rx, ry = self._canvas_to_rel(cx, cy)
            rx = max(0.0, min(1.0, rx))
            ry = max(0.0, min(1.0, ry))
            if self._active_tool == "select_lasso":
                shape = SelectionShape(kind="lasso", points=list(self._sel_lasso_rel))
            else:
                kind = "ellipse" if self._active_tool == "select_ellipse" else "rect"
                shape = SelectionShape(kind=kind, box=(self._sel_start_rel[0], self._sel_start_rel[1], rx, ry))
            if self.on_selection_changed:
                self.on_selection_changed(shape if shape.is_valid() else None)
            self.refresh()
            return

        if self._drag_mode == "clone":
            self._drag_mode = None
            pts = list(self._stroke_points_rel)
            self._stroke_points_rel.clear()
            self._stroke_last_px = None
            self.canvas.delete("stroke_preview")
            if pts and self._clone_source_rel and self.on_clone_stroke:
                self.on_clone_stroke(self._clone_source_rel, pts)
            return

        if self._drag_mode == "stroke":
            self._drag_mode = None
            pts = list(self._stroke_points_rel)
            self._stroke_points_rel.clear()
            self._stroke_last_px = None
            self.canvas.delete("stroke_preview")
            if pts and self.on_brush_stroke:
                self.on_brush_stroke(self._active_tool, pts)
            return

        if self._drag_mode is not None:
            self._drag_mode = None
            self._drag_handle = None
            self._safe_set_cursor("")
            self.refresh()

    def _on_wheel(self, event: tk.Event, delta_override: int | None = None) -> None:
        delta = delta_override if delta_override is not None else getattr(event, "delta", 0)
        step = 1 if delta > 0 else -1

        if bool(int(getattr(event, "state", 0)) & 0x0004):
            cur = self._zoom_factor if self._zoom_factor is not None else 1.0
            new_pct = max(25, min(300, int(round(cur * 100)) + step * 10))
            self.set_zoom_percent(new_pct)
            if self.on_zoom_synced:
                self.on_zoom_synced(new_pct)
            return

        if self._active_tool in ("brush", "eraser", "clone") and self.on_brush_size_delta:
            self.on_brush_size_delta(step * 4)
            if self._last_hover_px is not None:
                self._draw_brush_cursor(*self._last_hover_px)
            return

        idx = self.get_selected_idx()
        doc = self.get_doc()
        if idx is None or not (0 <= idx < len(doc.layers)):
            return
        lay = doc.layers[idx]
        if lay.locked:
            return
        self.on_before_change()
        shift_held = bool(getattr(event, "state", 0) & 0x0001)
        if shift_held:
            lay.rotation = max(-180.0, min(180.0, lay.rotation + step * 3.0))
        elif lay.kind == "text":
            lay.font_size = max(12, min(260, int(lay.font_size) + step * 4))
        else:
            lay.width_rel = max(0.06, min(1.5, lay.width_rel + step * 0.03))
            if lay.height_rel is not None:
                lay.height_rel = max(0.05, min(1.5, lay.height_rel + step * 0.03))
        self.on_layer_changed()

    def refresh(self) -> None:
        self.canvas.delete("all")
        self._handle_positions.clear()
        cw = max(self.canvas.winfo_width(), 420)
        ch = max(self.canvas.winfo_height(), 320)
        doc = self.get_doc()

        if not doc.layers and doc.bg_texture == "none" and not doc.bg_transparent and not doc.bg_image_path:
            self.canvas.configure(scrollregion=(0, 0, cw, ch))
            self.canvas.create_text(
                cw / 2,
                ch / 2,
                text="Links auf 'Foto' (O), 'Form' (N) oder oben eine Vorlage wählen.",
                fill=PALETTE["fg_muted"],
                justify=tk.CENTER,
                font=("Segoe UI", 10),
            )
            return

        try:
            pw, ph = self._preview_dims()
            rendered = LayerEngine.render_image(doc, target_width=pw, target_height=ph, show_checkerboard=True, bypass_color_layer_id=self._bypass_color_layer_id)
            if self._zoom_factor is None:
                disp = rendered.copy()
                disp.thumbnail((max(80, cw - 28), max(80, ch - 44)))
            else:
                zw = max(80, int(round(rendered.width * self._zoom_factor)))
                zh = max(60, int(round(rendered.height * self._zoom_factor)))
                disp = rendered.resize((zw, zh), Image.Resampling.BILINEAR)

            self._preview_pil = disp
            self._preview_photo = ImageTk.PhotoImage(disp)

            pad = 36
            scroll_w = max(cw, disp.width + 2 * pad)
            scroll_h = max(ch, disp.height + 2 * pad)
            self.canvas.configure(scrollregion=(0, 0, scroll_w, scroll_h))

            rx0 = (scroll_w - disp.width) // 2
            ry0 = (scroll_h - disp.height) // 2
            self._preview_rect = (rx0, ry0, disp.width, disp.height)
            self.canvas.create_image(rx0, ry0, anchor=tk.NW, image=self._preview_photo)

            if self._show_grid:
                for frac in (1 / 3, 2 / 3):
                    gx = rx0 + disp.width * frac
                    gy = ry0 + disp.height * frac
                    self.canvas.create_line(gx, ry0, gx, ry0 + disp.height, fill="#475569", dash=(3, 3))
                    self.canvas.create_line(rx0, gy, rx0 + disp.width, gy, fill="#475569", dash=(3, 3))

            if self._show_print_guides:
                # 3mm Beschnitt-Sicherheitsrand (~2.5% rundum) + obere Spiral-Lochzone (~6.5%)
                bm_x = max(6.0, disp.width * 0.025)
                bm_y = max(6.0, disp.height * 0.025)
                self.canvas.create_rectangle(
                    rx0 + bm_x, ry0 + bm_y, rx0 + disp.width - bm_x, ry0 + disp.height - bm_y,
                    outline="#f87171", width=1.5, dash=(5, 4),
                )
                sp_h = max(14.0, disp.height * 0.065)
                self.canvas.create_line(
                    rx0, ry0 + sp_h, rx0 + disp.width, ry0 + sp_h,
                    fill="#fbbf24", width=1.5, dash=(4, 3),
                )
                self.canvas.create_text(
                    rx0 + bm_x + 4, ry0 + sp_h - 6, anchor=tk.SW,
                    text="Spiral-Lochzone (freihalten)", fill="#fbbf24", font=("Segoe UI", 7, "bold"),
                )

            # Sichtbare Einrast-Hilfslinien (Smart Guides bei 50%)
            if self._snap_x_active:
                mx = rx0 + disp.width / 2.0
                self.canvas.create_line(mx, ry0, mx, ry0 + disp.height, fill=PALETTE["teal_bright"], width=1.5, dash=(4, 3))
            if self._snap_y_active:
                my = ry0 + disp.height / 2.0
                self.canvas.create_line(rx0, my, rx0 + disp.width, my, fill=PALETTE["teal_bright"], width=1.5, dash=(4, 3))

            sel_idx = self.get_selected_idx()
            if sel_idx is not None and 0 <= sel_idx < len(doc.layers):
                lay = doc.layers[sel_idx]
                if lay.visible:
                    bx0, by0, bx1, by1 = self.layer_box_rel(lay)
                    px0 = rx0 + bx0 * disp.width
                    py0 = ry0 + by0 * disp.height
                    px1 = rx0 + bx1 * disp.width
                    py1 = ry0 + by1 * disp.height
                    pmx = (px0 + px1) / 2.0
                    pmy = (py0 + py1) / 2.0
                    outline_col = PALETTE["amber"] if lay.locked else PALETTE["teal_bright"]
                    self.canvas.create_rectangle(
                        px0, py0, px1, py1, outline=outline_col, width=2, dash=(6, 3)
                    )
                    handles: dict[str, tuple[float, float]] = {
                        "nw": (px0, py0),
                        "n": (pmx, py0),
                        "ne": (px1, py0),
                        "e": (px1, pmy),
                        "se": (px1, py1),
                        "s": (pmx, py1),
                        "sw": (px0, py1),
                        "w": (px0, pmy),
                    }
                    if not lay.locked:
                        rot_x, rot_y = pmx, py0 - 22.0
                        handles["rot"] = (rot_x, rot_y)
                        self.canvas.create_line(pmx, py0, rot_x, rot_y + 6, fill=outline_col, width=1.5)
                        self.canvas.create_oval(
                            rot_x - 6, rot_y - 6, rot_x + 6, rot_y + 6,
                            fill=PALETTE["coral"], outline="#061316", width=1.5,
                        )
                    self._handle_positions = handles
                    for hname, (hx, hy) in handles.items():
                        if hname == "rot":
                            continue
                        hs = 5 if len(hname) == 2 else 4
                        self.canvas.create_rectangle(
                            hx - hs, hy - hs, hx + hs, hy + hs, fill=outline_col, outline="#061316", width=1
                        )

            if self.get_selection:
                active_sel = self.get_selection()
                if active_sel is not None:
                    self._draw_selection_overlay(active_sel)

            if self._active_tool == "clone" and self._clone_source_rel is not None:
                sx, sy = self._rel_to_canvas(*self._clone_source_rel)
                self.canvas.create_oval(sx - 6, sy - 6, sx + 6, sy + 6, outline="#fbbf24", width=2)
                self.canvas.create_line(sx - 9, sy, sx + 9, sy, fill="#fbbf24", width=1.5)
                self.canvas.create_line(sx, sy - 9, sx, sy + 9, fill="#fbbf24", width=1.5)

            if self._hud_text:
                hx, hy = self._hud_pos
                self.canvas.create_rectangle(
                    hx - 4, hy - 11, hx + len(self._hud_text) * 7 + 8, hy + 11,
                    fill="#111827", outline=PALETTE["teal"], width=1,
                )
                self.canvas.create_text(
                    hx + 2, hy, text=self._hud_text, anchor=tk.W,
                    fill=PALETTE["teal_bright"], font=("Consolas", 8, "bold"),
                )

            if self._active_tool in ("brush", "eraser", "clone") and self._last_hover_px is not None:
                self._draw_brush_cursor(*self._last_hover_px)
        except Exception as exc:
            self.canvas.create_text(cw / 2, ch / 2, text=str(exc), fill="#f87171")
