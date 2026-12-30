from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw, ImageFilter

from kalenderdings.core.renderer.brush_engine import ensure_white_mask


@dataclass
class SelectionShape:
    """Repräsentiert eine Auswahl auf der Arbeitsfläche in relativen Canvas-Koordinaten [0..1]."""

    kind: str = "rect"  # "rect" | "ellipse" | "lasso"
    box: tuple[float, float, float, float] = (0.0, 0.0, 0.0, 0.0)
    points: list[tuple[float, float]] = field(default_factory=list)
    feather_px: int = 0
    inverted: bool = False

    def is_valid(self) -> bool:
        if self.kind == "lasso":
            return len(self.points) >= 3
        x0, y0, x1, y1 = self.box
        return abs(x1 - x0) >= 0.008 and abs(y1 - y0) >= 0.008

    def normalized_box(self) -> tuple[float, float, float, float]:
        x0, y0, x1, y1 = self.box
        return (min(x0, x1), min(y0, y1), max(x0, x1), max(y0, y1))


def build_selection_mask_for_layer(
    selection: SelectionShape,
    layer_box_rel: tuple[float, float, float, float],
    mask_size: tuple[int, int] = (1024, 1024),
    doc_width: int = 1600,
) -> Image.Image:
    mw, mh = mask_size
    sel_img = Image.new("L", (mw, mh), 0)
    if not selection.is_valid():
        return sel_img

    bx0, by0, bx1, by1 = layer_box_rel
    bw = max(0.005, bx1 - bx0)
    bh = max(0.005, by1 - by0)

    def _to_mask_px(rx: float, ry: float) -> tuple[float, float]:
        return ((rx - bx0) / bw * mw, (ry - by0) / bh * mh)

    draw = ImageDraw.Draw(sel_img)
    if selection.kind == "lasso":
        poly = [_to_mask_px(px, py) for px, py in selection.points]
        if len(poly) >= 3:
            draw.polygon(poly, fill=255)
    else:
        sx0, sy0, sx1, sy1 = selection.normalized_box()
        p0 = _to_mask_px(sx0, sy0)
        p1 = _to_mask_px(sx1, sy1)
        rect = [min(p0[0], p1[0]), min(p0[1], p1[1]), max(p0[0], p1[0]), max(p0[1], p1[1])]
        if selection.kind == "ellipse":
            draw.ellipse(rect, fill=255)
        else:
            draw.rectangle(rect, fill=255)

    if selection.feather_px > 0:
        radius = max(0.8, selection.feather_px * (mw / max(1.0, bw * doc_width)))
        sel_img = sel_img.filter(ImageFilter.GaussianBlur(radius=min(radius, 90.0)))

    if selection.inverted:
        sel_img = ImageChops.invert(sel_img)
    return sel_img


def apply_selection_to_mask(
    mask_path: Path,
    selection: SelectionShape,
    layer_box_rel: tuple[float, float, float, float],
    mode: str = "hide_inside",
    doc_width: int = 1600,
) -> Path:
    ensure_white_mask(mask_path, size=(1024, 1024))
    with Image.open(mask_path) as src:
        mask = src.convert("L")
    sel_l = build_selection_mask_for_layer(
        selection, layer_box_rel, mask_size=mask.size, doc_width=doc_width
    )
    if mode == "keep_inside":
        out = ImageChops.multiply(mask, sel_l)
    else:
        inv_sel = ImageChops.invert(sel_l)
        out = ImageChops.multiply(mask, inv_sel)
    out.save(mask_path, format="PNG")
    return mask_path
