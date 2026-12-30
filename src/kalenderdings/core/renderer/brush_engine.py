from __future__ import annotations

import math
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw, ImageFilter


def _hex_to_rgb(color: str) -> tuple[int, int, int]:
    c = color.strip().lstrip("#")
    if len(c) == 3:
        c = "".join(ch * 2 for ch in c)
    if len(c) != 6:
        return (255, 255, 255)
    try:
        return (int(c[0:2], 16), int(c[2:4], 16), int(c[4:6], 16))
    except ValueError:
        return (255, 255, 255)


def ensure_white_mask(mask_path: Path, size: tuple[int, int] = (1024, 1024)) -> Path:
    mask_path.parent.mkdir(parents=True, exist_ok=True)
    if not mask_path.exists():
        Image.new("L", size, 255).save(mask_path, format="PNG")
    return mask_path


def ensure_paint_canvas(paint_path: Path, size: tuple[int, int] = (1600, 1200)) -> Path:
    paint_path.parent.mkdir(parents=True, exist_ok=True)
    if not paint_path.exists():
        Image.new("RGBA", size, (0, 0, 0, 0)).save(paint_path, format="PNG")
    return paint_path


def invert_mask(mask_path: Path) -> None:
    if not mask_path.exists():
        return
    with Image.open(mask_path) as im:
        inv = ImageChops.invert(im.convert("L"))
        inv.save(mask_path, format="PNG")


def _make_brush_tip_ellipse(
    diam_x: int, diam_y: int, hardness: float, opacity: float
) -> Image.Image:
    """Erzeugt eine präzise Pinsel-/Radiererspitze, deren weicher Rand INNERHALB des angezeigten Cursor-Kreises bleibt."""
    dx = max(2, int(diam_x))
    dy = max(2, int(diam_y))
    h = max(0.0, min(1.0, float(hardness)))
    op = max(0.02, min(1.0, float(opacity)))

    min_d = min(dx, dy)
    blur_r = (1.0 - h) * (min_d * 0.20)
    # Kern leicht einziehen, damit der GaussianBlur nicht über den sichtbaren Cursor-Kreis hinausragt!
    inset = min(blur_r * 0.85, (min_d - 2) * 0.42) if blur_r >= 0.6 else 0.0
    pad = int(math.ceil(blur_r * 2.0)) + 2
    w = dx + 2 * pad
    hh = dy + 2 * pad
    tip = Image.new("L", (w, hh), 0)
    draw = ImageDraw.Draw(tip)
    x0 = pad + inset
    y0 = pad + inset
    x1 = pad + dx - 1 - inset
    y1 = pad + dy - 1 - inset
    if x1 < x0 + 1:
        x0, x1 = pad, pad + dx - 1
    if y1 < y0 + 1:
        y0, y1 = pad, pad + dy - 1
    draw.ellipse([x0, y0, x1, y1], fill=int(round(255 * op)))
    if blur_r >= 0.6:
        tip = tip.filter(ImageFilter.GaussianBlur(radius=blur_r))
    return tip


def _interpolate_points(
    points: list[tuple[float, float]], spacing_px: float
) -> list[tuple[float, float]]:
    if not points:
        return []
    if len(points) == 1:
        return [points[0]]
    step = max(1.5, spacing_px)
    out: list[tuple[float, float]] = [points[0]]
    for (x0, y0), (x1, y1) in zip(points, points[1:], strict=False):
        dx = x1 - x0
        dy = y1 - y0
        dist = math.hypot(dx, dy)
        if dist < 0.5:
            continue
        n = max(1, int(dist / step))
        for i in range(1, n + 1):
            t = i / n
            out.append((x0 + dx * t, y0 + dy * t))
    return out


def apply_stroke_to_mask(
    mask_path: Path,
    points_rel: list[tuple[float, float]],
    radius_rel: float = 0.04,
    hardness: float = 0.55,
    opacity: float = 0.85,
    reveal: bool = False,
    diam_x_rel: float | None = None,
    diam_y_rel: float | None = None,
) -> Path:
    """Malt zerstörungsfrei auf eine Ebenenmaske. Mit diam_x_rel/diam_y_rel bleibt der Kreis auch auf schmalen Textfeldern exakt rund."""
    ensure_white_mask(mask_path)
    with Image.open(mask_path) as src:
        mask = src.convert("L")

    w, h = mask.size
    if diam_x_rel is not None and diam_y_rel is not None:
        dx = max(2, int(round(diam_x_rel * w)))
        dy = max(2, int(round(diam_y_rel * h)))
    else:
        d = max(4, int(round(radius_rel * 2.0 * min(w, h))))
        dx = d
        dy = d

    tip = _make_brush_tip_ellipse(dx, dy, hardness=hardness, opacity=opacity)
    tw, th = tip.size
    val = 255 if reveal else 0
    color_patch = Image.new("L", (tw, th), val)

    pts_px = [(rx * w, ry * h) for rx, ry in points_rel]
    stamps = _interpolate_points(pts_px, spacing_px=max(1.0, min(dx, dy) * 0.14))

    for cx, cy in stamps:
        ox = int(round(cx - tw / 2))
        oy = int(round(cy - th / 2))
        mask.paste(color_patch, (ox, oy), tip)

    mask.save(mask_path, format="PNG")
    return mask_path


def apply_stroke_to_paint_layer(
    paint_path: Path,
    points_rel: list[tuple[float, float]],
    color_hex: str = "#14b8a6",
    radius_rel: float = 0.025,
    hardness: float = 0.65,
    opacity: float = 0.90,
    erase: bool = False,
    canvas_size: tuple[int, int] = (1600, 1200),
    diam_x_rel: float | None = None,
    diam_y_rel: float | None = None,
) -> Path:
    ensure_paint_canvas(paint_path, size=canvas_size)
    with Image.open(paint_path) as src:
        canvas = src.convert("RGBA")

    w, h = canvas.size
    if diam_x_rel is not None and diam_y_rel is not None:
        dx = max(2, int(round(diam_x_rel * w)))
        dy = max(2, int(round(diam_y_rel * h)))
    else:
        d = max(4, int(round(radius_rel * 2.0 * min(w, h))))
        dx = d
        dy = d

    tip = _make_brush_tip_ellipse(dx, dy, hardness=hardness, opacity=opacity)
    tw, th = tip.size

    pts_px = [(rx * w, ry * h) for rx, ry in points_rel]
    stamps = _interpolate_points(pts_px, spacing_px=max(1.0, min(dx, dy) * 0.14))

    if erase:
        alpha = canvas.getchannel("A")
        zero_patch = Image.new("L", (tw, th), 0)
        for cx, cy in stamps:
            ox = int(round(cx - tw / 2))
            oy = int(round(cy - th / 2))
            alpha.paste(zero_patch, (ox, oy), tip)
        canvas.putalpha(alpha)
    else:
        rgb = _hex_to_rgb(color_hex)
        stroke_ov = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        dab = Image.new("RGBA", (tw, th), (*rgb, 255))
        dab.putalpha(tip)
        for cx, cy in stamps:
            ox = int(round(cx - tw / 2))
            oy = int(round(cy - th / 2))
            sub_x0 = max(0, ox)
            sub_y0 = max(0, oy)
            sub_x1 = min(w, ox + tw)
            sub_y1 = min(h, oy + th)
            if sub_x1 <= sub_x0 or sub_y1 <= sub_y0:
                continue
            crop_dab = dab.crop((sub_x0 - ox, sub_y0 - oy, sub_x1 - ox, sub_y1 - oy))
            region = stroke_ov.crop((sub_x0, sub_y0, sub_x1, sub_y1))
            stroke_ov.paste(Image.alpha_composite(region, crop_dab), (sub_x0, sub_y0))
        canvas = Image.alpha_composite(canvas, stroke_ov)

    canvas.save(paint_path, format="PNG")
    return paint_path


def apply_clone_stamp_stroke(
    image_path: Path,
    points_rel: list[tuple[float, float]],
    offset_rel: tuple[float, float],
    hardness: float = 0.45,
    opacity: float = 0.90,
    diam_x_rel: float = 0.06,
    diam_y_rel: float = 0.06,
) -> Path:
    """Kopierstempel: Überträgt Pixel von (p + offset_rel) weich auf p innerhalb derselben Bild-Ebene."""
    if not image_path.exists() or not points_rel:
        return image_path
    with Image.open(image_path) as src_im:
        orig = src_im.convert("RGBA")
    out = orig.copy()
    w, h = out.size

    dx = max(4, int(round(diam_x_rel * w)))
    dy = max(4, int(round(diam_y_rel * h)))
    tip = _make_brush_tip_ellipse(dx, dy, hardness=hardness, opacity=opacity)
    tw, th = tip.size

    off_px_x = offset_rel[0] * w
    off_px_y = offset_rel[1] * h
    pts_px = [(rx * w, ry * h) for rx, ry in points_rel]
    stamps = _interpolate_points(pts_px, spacing_px=max(2.0, min(dx, dy) * 0.22))

    for cx, cy in stamps:
        dst_x0 = int(round(cx - tw / 2))
        dst_y0 = int(round(cy - th / 2))
        src_x0 = int(round(cx + off_px_x - tw / 2))
        src_y0 = int(round(cy + off_px_y - th / 2))

        clip_l = max(0, -dst_x0, -src_x0)
        clip_t = max(0, -dst_y0, -src_y0)
        clip_r = min(tw, w - dst_x0, w - src_x0)
        clip_b = min(th, h - dst_y0, h - src_y0)
        if clip_r <= clip_l or clip_b <= clip_t:
            continue

        patch = orig.crop((src_x0 + clip_l, src_y0 + clip_t, src_x0 + clip_r, src_y0 + clip_b))
        mask_crop = tip.crop((clip_l, clip_t, clip_r, clip_b))
        out.paste(patch, (dst_x0 + clip_l, dst_y0 + clip_t), mask_crop)

    out.save(image_path, format="PNG")
    return image_path
