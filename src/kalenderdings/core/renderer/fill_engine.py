from __future__ import annotations

import math
from pathlib import Path

from PIL import Image, ImageChops

from kalenderdings.core.renderer.brush_engine import ensure_paint_canvas
from kalenderdings.core.renderer.selection_engine import (
    SelectionShape,
    build_selection_mask_for_layer,
)


def _hex_to_rgb(color: str) -> tuple[int, int, int]:
    c = color.strip().lstrip("#")
    if len(c) == 3:
        c = "".join(ch * 2 for ch in c)
    if len(c) != 6:
        return (20, 184, 166)
    try:
        return (int(c[0:2], 16), int(c[2:4], 16), int(c[4:6], 16))
    except ValueError:
        return (20, 184, 166)


def render_gradient_image(
    size: tuple[int, int],
    start_rel: tuple[float, float],
    end_rel: tuple[float, float],
    color1_hex: str,
    color2_hex: str,
    mode: str = "linear",  # "linear" | "radial"
    to_transparent: bool = False,
    opacity: float = 1.0,
) -> Image.Image:
    """Rendert einen glatten linearen oder radialen Verlauf entlang der gezogenen Mauslinie (schnell via Arbeitsauflösung)."""
    tw, th = max(8, int(size[0])), max(8, int(size[1]))
    # Arbeitsauflösung max 240px Kante -> blitzschnell in Pure-Python, danach butterweich BILINEAR hochskaliert
    scale = min(1.0, 240.0 / max(tw, th))
    ww = max(16, int(round(tw * scale)))
    wh = max(16, int(round(th * scale)))

    c1 = _hex_to_rgb(color1_hex)
    c2 = _hex_to_rgb(color2_hex)
    op = max(0.02, min(1.0, float(opacity)))
    a1 = int(round(255 * op))
    a2 = 0 if to_transparent else a1

    x0 = start_rel[0] * ww
    y0 = start_rel[1] * wh
    x1 = end_rel[0] * ww
    y1 = end_rel[1] * wh
    dx = x1 - x0
    dy = y1 - y0
    dist_sq = dx * dx + dy * dy
    dist = math.sqrt(dist_sq)
    if dist < 1.0:
        dist = float(max(ww, wh)) * 0.5
        dx = dist
        dy = 0.0
        dist_sq = dist * dist

    buf = bytearray(ww * wh * 4)
    dr = c2[0] - c1[0]
    dg = c2[1] - c1[1]
    db = c2[2] - c1[2]
    da = a2 - a1
    r0, g0, b0 = c1

    idx = 0
    if mode == "radial":
        inv_dist = 1.0 / dist
        for y in range(wh):
            vy = y - y0
            vy2 = vy * vy
            for x in range(ww):
                vx = x - x0
                t = math.sqrt(vx * vx + vy2) * inv_dist
                if t <= 0.0:
                    buf[idx] = r0
                    buf[idx + 1] = g0
                    buf[idx + 2] = b0
                    buf[idx + 3] = a1
                elif t >= 1.0:
                    buf[idx] = c2[0]
                    buf[idx + 1] = c2[1]
                    buf[idx + 2] = c2[2]
                    buf[idx + 3] = a2
                else:
                    buf[idx] = int(r0 + dr * t)
                    buf[idx + 1] = int(g0 + dg * t)
                    buf[idx + 2] = int(b0 + db * t)
                    buf[idx + 3] = int(a1 + da * t)
                idx += 4
    else:
        inv_d2 = 1.0 / dist_sq
        for y in range(wh):
            vy_dy = (y - y0) * dy
            for x in range(ww):
                t = ((x - x0) * dx + vy_dy) * inv_d2
                if t <= 0.0:
                    buf[idx] = r0
                    buf[idx + 1] = g0
                    buf[idx + 2] = b0
                    buf[idx + 3] = a1
                elif t >= 1.0:
                    buf[idx] = c2[0]
                    buf[idx + 1] = c2[1]
                    buf[idx + 2] = c2[2]
                    buf[idx + 3] = a2
                else:
                    buf[idx] = int(r0 + dr * t)
                    buf[idx + 1] = int(g0 + dg * t)
                    buf[idx + 2] = int(b0 + db * t)
                    buf[idx + 3] = int(a1 + da * t)
                idx += 4

    small = Image.frombytes("RGBA", (ww, wh), bytes(buf))
    if (ww, wh) != (tw, th):
        return small.resize((tw, th), Image.Resampling.BILINEAR)
    return small


def apply_fill_to_paint_layer(
    paint_path: Path,
    color_hex: str,
    opacity: float = 1.0,
    canvas_size: tuple[int, int] = (1600, 1200),
    selection: SelectionShape | None = None,
    layer_box_rel: tuple[float, float, float, float] = (0.0, 0.0, 1.0, 1.0),
    doc_width: int = 1600,
) -> Path:
    """Füllt eine Mal-Ebene mit Volltonfarbe (optional exakt begrenzt auf eine aktive Auswahl)."""
    ensure_paint_canvas(paint_path, size=canvas_size)
    with Image.open(paint_path) as src:
        canvas = src.convert("RGBA")
    rgb = _hex_to_rgb(color_hex)
    a_val = max(5, min(255, int(round(opacity * 255))))
    fill_ov = Image.new("RGBA", canvas.size, (*rgb, a_val))
    if selection is not None and selection.is_valid():
        sel_m = build_selection_mask_for_layer(
            selection, layer_box_rel, mask_size=canvas.size, doc_width=doc_width
        )
        fill_ov.putalpha(ImageChops.multiply(fill_ov.getchannel("A"), sel_m))
    out = Image.alpha_composite(canvas, fill_ov)
    out.save(paint_path, format="PNG")
    return paint_path


def apply_gradient_to_paint_layer(
    paint_path: Path,
    start_rel: tuple[float, float],
    end_rel: tuple[float, float],
    color1_hex: str,
    color2_hex: str,
    mode: str = "linear",
    to_transparent: bool = False,
    opacity: float = 1.0,
    canvas_size: tuple[int, int] = (1600, 1200),
    selection: SelectionShape | None = None,
    layer_box_rel: tuple[float, float, float, float] = (0.0, 0.0, 1.0, 1.0),
    doc_width: int = 1600,
) -> Path:
    """Zieht einen linearen oder radialen Verlauf auf eine Mal-Ebene (optional exakt begrenzt auf aktive Auswahl)."""
    ensure_paint_canvas(paint_path, size=canvas_size)
    with Image.open(paint_path) as src:
        canvas = src.convert("RGBA")
    grad_ov = render_gradient_image(
        canvas.size,
        start_rel=start_rel,
        end_rel=end_rel,
        color1_hex=color1_hex,
        color2_hex=color2_hex,
        mode=mode,
        to_transparent=to_transparent,
        opacity=opacity,
    )
    if selection is not None and selection.is_valid():
        sel_m = build_selection_mask_for_layer(
            selection, layer_box_rel, mask_size=canvas.size, doc_width=doc_width
        )
        grad_ov.putalpha(ImageChops.multiply(grad_ov.getchannel("A"), sel_m))
    out = Image.alpha_composite(canvas, grad_ov)
    out.save(paint_path, format="PNG")
    return paint_path
