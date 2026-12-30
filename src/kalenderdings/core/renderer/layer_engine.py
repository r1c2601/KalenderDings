from __future__ import annotations

import math

import uuid
from collections import OrderedDict
from dataclasses import dataclass, field
from io import BytesIO
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw, ImageEnhance, ImageFilter, ImageFont, ImageOps

from kalenderdings.core.renderer.filter_lab import apply_levels_and_wb
from kalenderdings.core.renderer.font_catalog import load_font_by_name
from kalenderdings.core.renderer.textures import generate_checkerboard, generate_texture

BLEND_MODES: dict[str, str] = {
    "normal": "Normal",
    "multiply": "Multiplizieren",
    "screen": "Aufhellen (Screen)",
    "soft_light": "Weiches Licht",
}

FRAME_STYLES: dict[str, str] = {
    "none": "Kein Rahmen",
    "solid": "Klassischer Rahmen",
    "double": "Doppelrahmen / Passepartout",
    "glass": "Milchglas-Karte (Glass)",
    "polaroid": "Polaroid-Karte",
}

COLOR_FILTERS: dict[str, str] = {
    "none": "Original",
    "bw": "Schwarzweiß",
    "sepia": "Sepia (Warm)",
}

CROP_RATIOS: dict[str, float | None] = {
    "Frei": None,
    "1:1 (Quadrat)": 1.0,
    "4:3": 4.0 / 3.0,
    "3:2": 3.0 / 2.0,
    "16:9": 16.0 / 9.0,
}


@dataclass
class Layer:
    name: str
    kind: str = "image"  # "image" | "text" | "empty" | "paint"
    id: str = field(default_factory=lambda: uuid.uuid4().hex[:8])
    image_path: Path | None = None
    processed_path: Path | None = None
    mask_path: Path | None = None
    paint_path: Path | None = None
    visible: bool = True
    locked: bool = False
    clipped_to_below: bool = False
    opacity: float = 1.0
    blend_mode: str = "normal"
    x_rel: float = 0.5
    y_rel: float = 0.5
    width_rel: float = 0.45
    height_rel: float | None = None
    rotation: float = 0.0
    skew_x: float = 0.0
    skew_y: float = 0.0
    crop_box: tuple[float, float, float, float] = (0.0, 0.0, 1.0, 1.0)
    crop_focus: str = "top"
    border_px: int = 8
    border_color: str = "#ffffff"
    frame_style: str = "solid"  # none | solid | double | glass | polaroid
    shape: str = "rect"  # "rect" | "ellipse"
    corner_radius: int = 0
    feather_px: int = 0
    fill_color: str = "#14b8a6"
    fill_alpha: float = 0.25
    shadow: bool = True
    shadow_opacity: float = 0.45
    shadow_blur: int = 8
    shadow_dx: int = 8
    shadow_dy: int = 8
    shadow_color: str = "#000000"
    polaroid_style: bool = False
    polaroid_caption: str = ""
    flip_h: bool = False
    flip_v: bool = False
    brightness: float = 1.0
    contrast: float = 1.0
    saturation: float = 1.0
    color_filter: str = "none"  # none | bw | sepia
    stroke_px: int = 0
    stroke_color: str = "#ffffff"
    glow_px: int = 0
    glow_color: str = "#14b8a6"
    gradient_overlay: bool = False
    gradient_color1: str = "#14b8a6"
    gradient_color2: str = "#f97316"
    gradient_opacity: float = 0.45
    gradient_angle: float = 0.0
    levels_black: int = 0
    levels_gamma: float = 1.0
    levels_white: int = 255
    wb_temp: int = 0
    wb_tint: int = 0
    blur_px: float = 0.0
    sharpen_amount: int = 0
    text: str = ""
    text_color: str = "#ffffff"
    font_size: int = 44
    font_family: str = ""
    text_align: str = "center"  # "left" | "center" | "right"

    def active_image_path(self) -> Path | None:
        if self.processed_path and self.processed_path.exists():
            return self.processed_path
        if self.image_path and self.image_path.exists():
            return self.image_path
        return None


@dataclass
class LayerDocument:
    width: int = 1600
    height: int = 1200
    bg_color: str = "#161e2a"
    bg_texture: str = "none"
    bg_transparent: bool = False
    bg_image_path: Path | None = None
    layers: list[Layer] = field(default_factory=list)

    def scaled_size(self, max_side: int = 800) -> tuple[int, int]:
        """Berechnet proportionale Pixelmaße (z. B. für Vorschau oder Export) mit gegebener längster Kante."""
        w = max(64, int(self.width))
        h = max(64, int(self.height))
        if w >= h:
            return (max_side, max(64, int(round(max_side * h / float(w)))))
        return (max(64, int(round(max_side * w / float(h)))), max_side)


def compute_page_canvas_size(
    orientation: str = "portrait",
    month: int = 1,
    side: str = "front",
    layout_style: str = "grid",
    max_side: int = 1600,
) -> tuple[int, int]:
    """Berechnet die exakt zum Kalenderblatt (DIN A4–A0) passende Studio-Arbeitsfläche."""
    # DIN-Verhältnis 1 : sqrt(2)
    if orientation == "landscape":
        page_w, page_h = 1.4142, 1.0
    else:
        page_w, page_h = 1.0, 1.4142

    content_w = page_w * 0.88
    content_h = page_h * 0.86

    if side == "back":
        box_w, box_h = content_w, content_h
    elif month == 0:
        box_w, box_h = content_w, content_h * 0.65
    elif layout_style == "columns":
        box_w, box_h = content_w, content_h * 0.30
    else:
        box_w, box_h = content_w, content_h * 0.47

    if box_w >= box_h:
        return (max_side, max(240, int(round(max_side * (box_h / box_w)))))
    return (max(240, int(round(max_side * (box_w / box_h)))), max_side)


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


def _load_font(size: int, font_family: str = "") -> ImageFont.ImageFont | ImageFont.FreeTypeFont:
    return load_font_by_name(font_family, size)




def _apply_skew(card: Image.Image, skew_x_deg: float, skew_y_deg: float) -> Image.Image:
    """Neigt (schrägstellt) eine Ebene horizontal (skew_x) und/oder vertikal (skew_y) um ihr Zentrum."""
    sx = max(-45.0, min(45.0, float(skew_x_deg)))
    sy = max(-45.0, min(45.0, float(skew_y_deg)))
    if abs(sx) < 0.1 and abs(sy) < 0.1:
        return card
    cur = card.convert("RGBA")
    w, h = cur.size
    kx = math.tan(math.radians(sx))
    ky = math.tan(math.radians(sy))

    cx, cy = w / 2.0, h / 2.0
    corners = [(0.0, 0.0), (float(w), 0.0), (float(w), float(h)), (0.0, float(h))]
    t_corners = [
        ((x - cx) + kx * (y - cy), ky * (x - cx) + (y - cy))
        for x, y in corners
    ]
    min_x = min(p[0] for p in t_corners)
    max_x = max(p[0] for p in t_corners)
    min_y = min(p[1] for p in t_corners)
    max_y = max(p[1] for p in t_corners)
    nw = max(4, int(math.ceil(max_x - min_x)))
    nh = max(4, int(math.ceil(max_y - min_y)))
    ncx, ncy = nw / 2.0, nh / 2.0

    det = 1.0 - kx * ky
    if abs(det) < 1e-4:
        return cur
    inv_a = 1.0 / det
    inv_b = -kx / det
    inv_d = -ky / det
    inv_e = 1.0 / det
    inv_c = cx - (inv_a * ncx + inv_b * ncy)
    inv_f = cy - (inv_d * ncx + inv_e * ncy)

    return cur.transform(
        (nw, nh),
        Image.Transform.AFFINE,
        (inv_a, inv_b, inv_c, inv_d, inv_e, inv_f),
        resample=Image.Resampling.BICUBIC,
    )


def _build_angled_gradient(
    w: int, h: int, c1: tuple[int, int, int], c2: tuple[int, int, int], alpha_val: int, angle_deg: float
) -> Image.Image:
    """Erzeugt einen schnellen, glatten linearen Verlauf in beliebigem Winkel (0° = oben→unten, 90° = links→rechts)."""
    ang = float(angle_deg) % 360.0
    if abs(ang) < 0.5:
        strip = Image.new("RGBA", (1, max(2, h)), (0, 0, 0, 0))
        px = strip.load()
        for y in range(strip.height):
            t = y / max(1, strip.height - 1)
            px[0, y] = (
                int(round(c1[0] * (1.0 - t) + c2[0] * t)),
                int(round(c1[1] * (1.0 - t) + c2[1] * t)),
                int(round(c1[2] * (1.0 - t) + c2[2] * t)),
                alpha_val,
            )
        return strip.resize((w, h), Image.Resampling.BILINEAR)

    # Für beliebige Winkel: kompaktes Quadrat drehen & zentriert zuschneiden (sehr schnell!)
    side = max(128, min(320, int(math.hypot(w, h) * 0.5)))
    diag = int(math.ceil(side * 1.5))
    strip = Image.new("RGBA", (1, diag), (0, 0, 0, 0))
    px = strip.load()
    for y in range(diag):
        t = y / max(1, diag - 1)
        px[0, y] = (
            int(round(c1[0] * (1.0 - t) + c2[0] * t)),
            int(round(c1[1] * (1.0 - t) + c2[1] * t)),
            int(round(c1[2] * (1.0 - t) + c2[2] * t)),
            alpha_val,
        )
    sq = strip.resize((diag, diag), Image.Resampling.BILINEAR)
    rot = sq.rotate(-ang, resample=Image.Resampling.BILINEAR, expand=False)
    cx, cy = diag // 2, diag // 2
    half = side // 2
    cropped = rot.crop((cx - half, cy - half, cx + half, cy + half))
    return cropped.resize((w, h), Image.Resampling.BILINEAR)


def _apply_layer_styles(card: Image.Image, layer: Layer, scale: float) -> Image.Image:
    """Wendet Photoshop-Ebenenstile an: Verlaufsüberlagerung (mit Winkel), Kontur, Äußerer Schein & echter Alpha-Schlagschatten."""
    has_grad = bool(layer.gradient_overlay) and layer.gradient_opacity > 0.01
    stroke_r = max(0, int(round(layer.stroke_px * scale)))
    glow_r = max(0, int(round(layer.glow_px * scale)))
    has_shadow = bool(layer.shadow) and layer.kind != "text"
    if not has_grad and stroke_r <= 0 and glow_r <= 0 and not has_shadow:
        return card

    cur = card.convert("RGBA")

    # 1. Verlaufsüberlagerung (mit frei wählbarem Winkel)
    if has_grad:
        w, h = cur.size
        c1 = _hex_to_rgb(layer.gradient_color1)
        c2 = _hex_to_rgb(layer.gradient_color2)
        alpha_val = max(5, min(255, int(round(layer.gradient_opacity * 255))))
        grad = _build_angled_gradient(w, h, c1, c2, alpha_val, layer.gradient_angle)
        g_a = ImageChops.multiply(grad.getchannel("A"), cur.getchannel("A"))
        grad.putalpha(g_a)
        cur = Image.alpha_composite(cur, grad)

    if stroke_r <= 0 and glow_r <= 0 and not has_shadow:
        return cur

    # 2. Erweiterte Arbeitsfläche für Schatten, Schein & Kontur (symmetrisches Padding erhält exakt das Zentrum!)
    sh_dx = int(round(layer.shadow_dx * scale)) if has_shadow else 0
    sh_dy = int(round(layer.shadow_dy * scale)) if has_shadow else 0
    sh_blur = max(1, int(round(layer.shadow_blur * scale))) if has_shadow else 0
    pad_sh = (max(abs(sh_dx), abs(sh_dy)) + sh_blur * 2 + 4) if has_shadow else 0
    pad_sg = max(stroke_r + 2, int(glow_r * 2.2) + 4) if (stroke_r > 0 or glow_r > 0) else 0
    pad = max(pad_sh, pad_sg)

    nw, nh = cur.width + 2 * pad, cur.height + 2 * pad
    base_alpha = Image.new("L", (nw, nh), 0)
    base_alpha.paste(cur.getchannel("A"), (pad, pad))

    out = Image.new("RGBA", (nw, nh), (0, 0, 0, 0))

    # 2a. Echter Alpha-Schlagschatten (folgt exakt transparenten PNGs, Masken & Formen!)
    if has_shadow:
        sh_rgb = _hex_to_rgb(layer.shadow_color)
        sh_alpha = Image.new("L", (nw, nh), 0)
        sh_alpha.paste(cur.getchannel("A"), (pad + sh_dx, pad + sh_dy))
        if sh_blur >= 1:
            sh_alpha = sh_alpha.filter(ImageFilter.GaussianBlur(radius=float(sh_blur)))
        sh_op = max(0.05, min(0.95, float(layer.shadow_opacity)))
        sh_alpha = sh_alpha.point(lambda a: int(a * sh_op))
        sh_layer = Image.new("RGBA", (nw, nh), (*sh_rgb, 255))
        sh_layer.putalpha(sh_alpha)
        out = Image.alpha_composite(out, sh_layer)

    # 2b. Äußerer Schein (Outer Glow)
    if glow_r > 0:
        grgb = _hex_to_rgb(layer.glow_color)
        glow_a = base_alpha.filter(ImageFilter.MaxFilter(size=max(3, (glow_r // 2) * 2 + 1)))
        glow_a = glow_a.filter(ImageFilter.GaussianBlur(radius=max(1.5, glow_r * 0.85)))
        glow_layer = Image.new("RGBA", (nw, nh), (*grgb, 255))
        glow_layer.putalpha(glow_a)
        out = Image.alpha_composite(out, glow_layer)

    # 2c. Kontur (Stroke)
    if stroke_r > 0:
        srgb = _hex_to_rgb(layer.stroke_color)
        ksize = max(3, min(51, stroke_r * 2 + 1))
        dilated = base_alpha.filter(ImageFilter.MaxFilter(size=ksize))
        stroke_layer = Image.new("RGBA", (nw, nh), (*srgb, 255))
        stroke_layer.putalpha(dilated)
        out = Image.alpha_composite(out, stroke_layer)

    out.alpha_composite(cur, (pad, pad))
    return out


def _apply_layer_mask(card: Image.Image, mask_path: Path | None) -> Image.Image:
    if mask_path is None or not mask_path.exists():
        return card
    try:
        with Image.open(mask_path) as raw_m:
            mask = raw_m.convert("L")
        if mask.size != card.size:
            mask = mask.resize(card.size, Image.Resampling.BILINEAR)
        out = card.copy()
        existing_a = out.getchannel("A")
        out.putalpha(ImageChops.multiply(existing_a, mask))
        return out
    except OSError:
        return card


def _apply_blend(base_rgb: Image.Image, top_rgb: Image.Image, mode: str) -> Image.Image:
    if mode == "multiply":
        return ImageChops.multiply(base_rgb, top_rgb)
    if mode == "screen":
        return ImageChops.screen(base_rgb, top_rgb)
    if mode == "soft_light":
        return ImageChops.soft_light(base_rgb, top_rgb)
    return top_rgb


def _apply_color_adjustments(im: Image.Image, layer: Layer) -> Image.Image:
    alpha = im.getchannel("A")
    rgb = im.convert("RGB")
    if abs(layer.brightness - 1.0) > 0.01:
        rgb = ImageEnhance.Brightness(rgb).enhance(max(0.2, min(2.0, layer.brightness)))
    if abs(layer.contrast - 1.0) > 0.01:
        rgb = ImageEnhance.Contrast(rgb).enhance(max(0.2, min(2.0, layer.contrast)))
    if abs(layer.saturation - 1.0) > 0.01:
        rgb = ImageEnhance.Color(rgb).enhance(max(0.0, min(2.0, layer.saturation)))

    if layer.color_filter == "bw":
        rgb = ImageOps.grayscale(rgb).convert("RGB")
    elif layer.color_filter == "sepia":
        gray = ImageOps.grayscale(rgb)
        r = gray.point(lambda p: min(255, int(p * 1.08 + 18)))
        g = gray.point(lambda p: min(255, int(p * 0.96 + 8)))
        b = gray.point(lambda p: min(255, int(p * 0.78)))
        rgb = Image.merge("RGB", (r, g, b))

    out = rgb.convert("RGBA")
    out.putalpha(alpha)
    return apply_levels_and_wb(
        out,
        levels_black=layer.levels_black,
        levels_gamma=layer.levels_gamma,
        levels_white=layer.levels_white,
        wb_temp=layer.wb_temp,
        wb_tint=layer.wb_tint,
        blur_px=layer.blur_px,
        sharpen_amount=layer.sharpen_amount,
    )


def _apply_rounded_and_feather(im: Image.Image, radius_px: int, feather_px: int) -> Image.Image:
    if radius_px <= 0 and feather_px <= 0:
        return im
    w, h = im.size
    mask = Image.new("L", (w, h), 0)
    draw = ImageDraw.Draw(mask)
    inset = max(0, min(feather_px, min(w, h) // 4))
    rad = max(0, min(radius_px, min(w - 2 * inset, h - 2 * inset) // 2))
    if rad > 0:
        draw.rounded_rectangle([inset, inset, w - 1 - inset, h - 1 - inset], radius=rad, fill=255)
    else:
        draw.rectangle([inset, inset, w - 1 - inset, h - 1 - inset], fill=255)
    if feather_px > 0:
        mask = mask.filter(ImageFilter.GaussianBlur(radius=float(feather_px)))

    out = im.copy()
    existing = out.getchannel("A")
    out.putalpha(ImageChops.darker(existing, mask))
    return out



_LAYER_CACHE: OrderedDict[tuple, tuple[Image.Image, int, int]] = OrderedDict()
_LAYER_CACHE_MAX = 48


def _file_sig(p: Path | None) -> tuple[str, int] | None:
    if p is None:
        return None
    try:
        st = p.stat()
        return (str(p), st.st_mtime_ns)
    except OSError:
        return (str(p), 0)


def _layer_cache_key(layer: Layer, canvas_w: int, canvas_h: int, bypass_color: bool) -> tuple:
    return (
        canvas_w,
        canvas_h,
        bypass_color,
        layer.kind,
        _file_sig(layer.image_path),
        _file_sig(layer.processed_path),
        _file_sig(layer.mask_path),
        _file_sig(layer.paint_path),
        round(layer.width_rel, 4),
        None if layer.height_rel is None else round(layer.height_rel, 4),
        round(layer.rotation, 2),
        round(layer.skew_x, 2),
        round(layer.skew_y, 2),
        tuple(round(v, 4) for v in layer.crop_box),
        layer.crop_focus,
        layer.border_px,
        layer.border_color,
        layer.frame_style,
        layer.shape,
        layer.corner_radius,
        layer.feather_px,
        layer.fill_color,
        round(layer.fill_alpha, 3),
        layer.shadow,
        round(layer.shadow_opacity, 3),
        layer.shadow_blur,
        layer.shadow_dx,
        layer.shadow_dy,
        layer.shadow_color,
        layer.polaroid_style,
        layer.polaroid_caption,
        layer.flip_h,
        layer.flip_v,
        round(layer.brightness, 3),
        round(layer.contrast, 3),
        round(layer.saturation, 3),
        layer.color_filter,
        layer.stroke_px,
        layer.stroke_color,
        layer.glow_px,
        layer.glow_color,
        layer.gradient_overlay,
        layer.gradient_color1,
        layer.gradient_color2,
        round(layer.gradient_opacity, 3),
        round(layer.gradient_angle, 1),
        layer.levels_black,
        round(layer.levels_gamma, 2),
        layer.levels_white,
        layer.wb_temp,
        layer.wb_tint,
        round(layer.blur_px, 2),
        layer.sharpen_amount,
        layer.text,
        layer.text_color,
        layer.font_size,
        layer.font_family,
        layer.text_align,
    )


def clear_layer_cache() -> None:
    _LAYER_CACHE.clear()


class LayerEngine:
    """Rendert mehrschichtige Dokumente mit Foto-, Text- & Leer-Ebenen, Transparenzeffekten & Rahmen."""

    @staticmethod
    def apply_layout_preset(doc: LayerDocument, layout_key: str, border_px: int = 8) -> None:
        img_layers = [lay for lay in doc.layers if lay.kind == "image" and not lay.locked]
        if not img_layers:
            return

        for lay in img_layers:
            lay.polaroid_style = layout_key == "polaroid"
            lay.frame_style = "polaroid" if layout_key == "polaroid" else ("solid" if border_px > 0 else "none")
            lay.border_px = border_px
            lay.shadow = layout_key == "polaroid"

        if layout_key == "polaroid":
            count = min(len(img_layers), 5)
            presets: dict[int, list[tuple[float, float, float, float]]] = {
                1: [(0.50, 0.50, 0.42, -3.0)],
                2: [(0.32, 0.50, 0.40, -7.0), (0.68, 0.50, 0.40, 6.0)],
                3: [(0.24, 0.52, 0.36, -8.0), (0.50, 0.46, 0.36, 2.0), (0.76, 0.53, 0.36, 7.0)],
                4: [
                    (0.27, 0.32, 0.32, -7.0),
                    (0.73, 0.31, 0.32, 6.0),
                    (0.30, 0.69, 0.32, 4.0),
                    (0.71, 0.68, 0.32, -5.0),
                ],
                5: [
                    (0.22, 0.32, 0.30, -8.0),
                    (0.78, 0.31, 0.30, 7.0),
                    (0.25, 0.70, 0.30, 5.0),
                    (0.75, 0.70, 0.30, -6.0),
                    (0.50, 0.50, 0.30, 1.5),
                ],
            }
            for lay, (cx, cy, wr, rot) in zip(img_layers[:5], presets[count], strict=False):
                lay.x_rel = cx
                lay.y_rel = cy
                lay.width_rel = wr
                lay.height_rel = None
                lay.rotation = rot
            return

        if layout_key == "grid_2x2":
            slots = [
                (0.27, 0.27, 0.44, 0.44),
                (0.73, 0.27, 0.44, 0.44),
                (0.27, 0.73, 0.44, 0.44),
                (0.73, 0.73, 0.44, 0.44),
            ]
        elif layout_key == "hero_left_2_right":
            slots = [
                (0.32, 0.50, 0.56, 0.90),
                (0.78, 0.27, 0.34, 0.44),
                (0.78, 0.73, 0.34, 0.44),
            ]
        elif layout_key == "hero_top_2_bottom":
            slots = [
                (0.50, 0.31, 0.92, 0.54),
                (0.27, 0.77, 0.45, 0.36),
                (0.73, 0.77, 0.45, 0.36),
            ]
        elif layout_key == "strip_3_horizontal":
            slots = [
                (0.18, 0.50, 0.29, 0.90),
                (0.50, 0.50, 0.29, 0.90),
                (0.82, 0.50, 0.29, 0.90),
            ]
        elif layout_key == "grid_2x3":
            slots = [
                (0.18, 0.27, 0.29, 0.44),
                (0.50, 0.27, 0.29, 0.44),
                (0.82, 0.27, 0.29, 0.44),
                (0.18, 0.73, 0.29, 0.44),
                (0.50, 0.73, 0.29, 0.44),
                (0.82, 0.73, 0.29, 0.44),
            ]
        else:
            slots = [(0.50, 0.50, 0.90, 0.90)]

        for idx, lay in enumerate(img_layers):
            cx, cy, wr, hr = slots[idx % len(slots)]
            lay.x_rel = cx
            lay.y_rel = cy
            lay.width_rel = wr
            lay.height_rel = hr
            lay.rotation = 0.0

    @staticmethod
    def render_image(
        doc: LayerDocument,
        target_width: int | None = None,
        target_height: int | None = None,
        show_checkerboard: bool = False,
        bypass_color_layer_id: str | None = None,
    ) -> Image.Image:
        w = target_width or doc.width
        h = target_height or doc.height
        scale = w / max(float(doc.width), 1.0)
        is_transparent = doc.bg_transparent or doc.bg_texture == "transparent"

        if doc.bg_image_path and doc.bg_image_path.exists():
            with Image.open(doc.bg_image_path) as bg:
                canvas = ImageOps.fit(
                    bg.convert("RGB"),
                    (w, h),
                    method=Image.Resampling.LANCZOS,
                    centering=(0.5, 0.5),
                ).convert("RGBA")
        elif is_transparent:
            if show_checkerboard:
                canvas = generate_checkerboard(w, h, cell_size=max(10, int(16 * scale)))
            else:
                canvas = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        elif doc.bg_texture and doc.bg_texture != "none":
            canvas = generate_texture(doc.bg_texture, w, h, base_color=doc.bg_color)
        else:
            canvas = Image.new("RGBA", (w, h), doc.bg_color)

        last_base_alpha: Image.Image | None = None

        for layer in doc.layers:
            if not layer.visible or layer.opacity <= 0.0:
                if not layer.clipped_to_below:
                    last_base_alpha = None
                continue
            bypass = bypass_color_layer_id is not None and layer.id == bypass_color_layer_id
            rendered_layer = LayerEngine._render_single_layer_cached(layer, w, h, scale, bypass_color=bypass)
            if rendered_layer is None:
                if not layer.clipped_to_below:
                    last_base_alpha = None
                continue
            overlay, dest_x, dest_y = rendered_layer

            if layer.clipped_to_below and last_base_alpha is not None:
                canvas = LayerEngine._composite_layer(
                    canvas, overlay, dest_x, dest_y, layer.opacity, layer.blend_mode, clip_alpha=last_base_alpha
                )
            else:
                canvas = LayerEngine._composite_layer(
                    canvas, overlay, dest_x, dest_y, layer.opacity, layer.blend_mode
                )
                base_a = Image.new("L", (w, h), 0)
                base_a.paste(overlay.getchannel("A"), (dest_x, dest_y))
                last_base_alpha = base_a

        return canvas

    @staticmethod
    def _render_single_layer_cached(
        layer: Layer, canvas_w: int, canvas_h: int, scale: float, bypass_color: bool = False
    ) -> tuple[Image.Image, int, int] | None:
        key = _layer_cache_key(layer, canvas_w, canvas_h, bypass_color)
        cached = _LAYER_CACHE.get(key)
        if cached is not None:
            _LAYER_CACHE.move_to_end(key)
            card, _old_dx, _old_dy = cached
            dx = int(canvas_w * layer.x_rel - card.width / 2)
            dy = int(canvas_h * layer.y_rel - card.height / 2)
            return card, dx, dy
        res = LayerEngine._render_single_layer(layer, canvas_w, canvas_h, scale, bypass_color=bypass_color)
        if res is not None:
            _LAYER_CACHE[key] = res
            if len(_LAYER_CACHE) > _LAYER_CACHE_MAX:
                _LAYER_CACHE.popitem(last=False)
        return res

    @staticmethod
    def render_jpeg_bytes(
        doc: LayerDocument, target_width: int | None = None, target_height: int | None = None
    ) -> bytes:
        img = LayerEngine.render_image(doc, target_width, target_height, show_checkerboard=False)
        buf = BytesIO()
        img.convert("RGB").save(buf, format="JPEG", quality=95, optimize=True)
        return buf.getvalue()

    @staticmethod
    def render_png_bytes(
        doc: LayerDocument, target_width: int | None = None, target_height: int | None = None
    ) -> bytes:
        img = LayerEngine.render_image(doc, target_width, target_height, show_checkerboard=False)
        buf = BytesIO()
        img.convert("RGBA").save(buf, format="PNG", optimize=True)
        return buf.getvalue()

    @staticmethod
    def _render_single_layer(
        layer: Layer, canvas_w: int, canvas_h: int, scale: float, bypass_color: bool = False
    ) -> tuple[Image.Image, int, int] | None:
        # 0. MAL-EBENE (Transparente RGBA-Pinsel-Ebene)
        if layer.kind == "paint":
            if layer.paint_path is None or not layer.paint_path.exists():
                return None
            tw = max(24, int(canvas_w * layer.width_rel))
            th = max(24, int(canvas_h * (layer.height_rel if layer.height_rel is not None else 1.0)))
            with Image.open(layer.paint_path) as raw_p:
                card = raw_p.convert("RGBA")
            if card.size != (tw, th):
                card = card.resize((tw, th), Image.Resampling.LANCZOS)
            card = _apply_layer_mask(card, layer.mask_path)
            card = _apply_layer_styles(card, layer, scale)
            if abs(layer.skew_x) > 0.1 or abs(layer.skew_y) > 0.1:
                card = _apply_skew(card, layer.skew_x, layer.skew_y)
            if abs(layer.rotation) > 0.1:
                card = card.rotate(layer.rotation, resample=Image.Resampling.BICUBIC, expand=True)
            dx = int(canvas_w * layer.x_rel - card.width / 2)
            dy = int(canvas_h * layer.y_rel - card.height / 2)
            return card, dx, dy

        # 1. LEERE EBENE (Transparenter Frame / Bauchbinde / Glas-Karte / Farb-Overlay)
        if layer.kind == "empty":
            tw = max(24, int(canvas_w * layer.width_rel))
            th = max(24, int(canvas_h * (layer.height_rel if layer.height_rel is not None else 0.22)))
            card = Image.new("RGBA", (tw, th), (0, 0, 0, 0))
            draw = ImageDraw.Draw(card)
            rad = max(0, int(layer.corner_radius * scale))
            border = max(0, int(layer.border_px * scale))
            fill_rgb = _hex_to_rgb(layer.fill_color or layer.border_color)
            fill_a = max(0, min(255, int(layer.fill_alpha * 255)))
            border_rgb = _hex_to_rgb(layer.border_color)

            if layer.shape == "ellipse":
                if layer.frame_style == "glass":
                    draw.ellipse(
                        [0, 0, tw - 1, th - 1],
                        fill=(*fill_rgb, max(40, fill_a)),
                        outline=(255, 255, 255, 165),
                        width=max(2, border),
                    )
                elif layer.frame_style == "double":
                    if fill_a > 0:
                        draw.ellipse([0, 0, tw - 1, th - 1], fill=(*fill_rgb, fill_a))
                    bw = max(2, border)
                    draw.ellipse([0, 0, tw - 1, th - 1], outline=(*border_rgb, 240), width=bw)
                    ins = bw + max(4, int(8 * scale))
                    if tw > 2 * ins + 4 and th > 2 * ins + 4:
                        draw.ellipse(
                            [ins, ins, tw - 1 - ins, th - 1 - ins],
                            outline=(*border_rgb, 180),
                            width=max(1, bw // 2),
                        )
                else:
                    if fill_a > 0:
                        draw.ellipse([0, 0, tw - 1, th - 1], fill=(*fill_rgb, fill_a))
                    if border > 0 and layer.frame_style != "none":
                        draw.ellipse([0, 0, tw - 1, th - 1], outline=(*border_rgb, 235), width=border)
            elif layer.frame_style == "glass":
                draw.rounded_rectangle(
                    [0, 0, tw - 1, th - 1],
                    radius=max(rad, int(14 * scale)),
                    fill=(*fill_rgb, max(40, fill_a)),
                    outline=(255, 255, 255, 165),
                    width=max(2, border),
                )
            elif layer.frame_style == "double":
                if fill_a > 0:
                    draw.rounded_rectangle([0, 0, tw - 1, th - 1], radius=rad, fill=(*fill_rgb, fill_a))
                bw = max(2, border)
                draw.rounded_rectangle([0, 0, tw - 1, th - 1], radius=rad, outline=(*border_rgb, 240), width=bw)
                ins = bw + max(4, int(8 * scale))
                if tw > 2 * ins + 4 and th > 2 * ins + 4:
                    draw.rounded_rectangle(
                        [ins, ins, tw - 1 - ins, th - 1 - ins],
                        radius=max(0, rad - ins // 2),
                        outline=(*border_rgb, 180),
                        width=max(1, bw // 2),
                    )
            else:
                if fill_a > 0:
                    draw.rounded_rectangle([0, 0, tw - 1, th - 1], radius=rad, fill=(*fill_rgb, fill_a))
                if border > 0 and layer.frame_style != "none":
                    draw.rounded_rectangle(
                        [0, 0, tw - 1, th - 1], radius=rad, outline=(*border_rgb, 235), width=border
                    )

            if layer.feather_px > 0:
                card = _apply_rounded_and_feather(card, 0, int(layer.feather_px * scale))
            card = _apply_layer_mask(card, layer.mask_path)
            card = _apply_layer_styles(card, layer, scale)
            if abs(layer.skew_x) > 0.1 or abs(layer.skew_y) > 0.1:
                card = _apply_skew(card, layer.skew_x, layer.skew_y)
            if abs(layer.rotation) > 0.1:
                card = card.rotate(layer.rotation, resample=Image.Resampling.BICUBIC, expand=True)
            dx = int(canvas_w * layer.x_rel - card.width / 2)
            dy = int(canvas_h * layer.y_rel - card.height / 2)
            return card, dx, dy

        # 2. TEXT-EBENE (mehrzeilig + Ausrichtung + exakter bbox-Offset -> schneidet NIE ab!)
        if layer.kind == "text":
            if not layer.text.strip():
                return None
            font = _load_font(max(12, int(layer.font_size * scale)), layer.font_family)
            align = layer.text_align if layer.text_align in ("left", "center", "right") else "center"
            spacing = max(4, int(layer.font_size * scale * 0.18))
            tmp = Image.new("RGBA", (16, 16), (0, 0, 0, 0))
            draw = ImageDraw.Draw(tmp)
            bbox = draw.multiline_textbbox((0, 0), layer.text, font=font, spacing=spacing, align=align)
            pad = max(10, int(14 * scale))
            tw = max(12, int(bbox[2] - bbox[0]) + 2 * pad)
            th = max(12, int(bbox[3] - bbox[1]) + 2 * pad)
            card = Image.new("RGBA", (tw, th), (0, 0, 0, 0))
            cdraw = ImageDraw.Draw(card)
            tx = pad - bbox[0]
            ty = pad - bbox[1]
            if layer.shadow:
                sa = max(30, min(255, int(layer.shadow_opacity * 255)))
                sh_rgb = _hex_to_rgb(layer.shadow_color)
                sx_off = int(round(layer.shadow_dx * scale * 0.5))
                sy_off = int(round(layer.shadow_dy * scale * 0.5))
                cdraw.multiline_text(
                    (tx + sx_off, ty + sy_off), layer.text, font=font, fill=(*sh_rgb, sa), spacing=spacing, align=align
                )
            cdraw.multiline_text(
                (tx, ty), layer.text, font=font, fill=layer.text_color, spacing=spacing, align=align
            )
            card = _apply_layer_mask(card, layer.mask_path)
            card = _apply_layer_styles(card, layer, scale)
            if abs(layer.skew_x) > 0.1 or abs(layer.skew_y) > 0.1:
                card = _apply_skew(card, layer.skew_x, layer.skew_y)
            if abs(layer.rotation) > 0.1:
                card = card.rotate(layer.rotation, resample=Image.Resampling.BICUBIC, expand=True)
            dx = int(canvas_w * layer.x_rel - card.width / 2)
            dy = int(canvas_h * layer.y_rel - card.height / 2)
            return card, dx, dy

        # 3. FOTO-EBENE
        path = layer.active_image_path()
        if path is None:
            return None

        with Image.open(path) as raw:
            im = raw.convert("RGBA")

        if layer.flip_h:
            im = ImageOps.mirror(im)
        if layer.flip_v:
            im = ImageOps.flip(im)

        cl, ct, cr, cb = layer.crop_box
        cl = max(0.0, min(0.95, cl))
        ct = max(0.0, min(0.95, ct))
        cr = max(cl + 0.05, min(1.0, cr))
        cb = max(ct + 0.05, min(1.0, cb))
        iw, ih = im.size
        im = im.crop((int(iw * cl), int(ih * ct), int(iw * cr), int(ih * cb)))
        if not bypass_color:
            im = _apply_color_adjustments(im, layer)

        effective_frame = "polaroid" if layer.polaroid_style else layer.frame_style
        target_w = max(24, int(canvas_w * layer.width_rel))
        if layer.height_rel is not None:
            target_h = max(24, int(canvas_h * layer.height_rel))
        elif effective_frame == "polaroid":
            target_h = int(target_w * 1.16)
        else:
            aspect = im.height / max(float(im.width), 1.0)
            target_h = max(24, int(target_w * aspect))

        focus_map = {"center": (0.5, 0.5), "top": (0.5, 0.15), "bottom": (0.5, 0.85)}
        centering = focus_map.get(layer.crop_focus, (0.5, 0.5))
        alpha_extrema = im.getchannel("A").getextrema()
        has_transparency = alpha_extrema[0] < 245
        is_cutout = (layer.processed_path is not None and layer.processed_path.exists()) or has_transparency

        rad_px = max(0, int(layer.corner_radius * scale))
        feather_px = max(0, int(layer.feather_px * scale))

        if effective_frame == "polaroid":
            side_pad = max(8, int(target_w * 0.06))
            bot_pad = max(24, int(target_h * 0.18))
            pw = max(20, target_w - 2 * side_pad)
            ph = max(20, target_h - side_pad - bot_pad)
            card = Image.new("RGBA", (target_w, target_h), layer.border_color)
            fitted = ImageOps.fit(im, (pw, ph), method=Image.Resampling.LANCZOS, centering=centering)
            card.paste(fitted, (side_pad, side_pad), fitted)
            if layer.polaroid_caption.strip():
                draw = ImageDraw.Draw(card)
                font = _load_font(max(10, int(bot_pad * 0.42)))
                bbox = draw.textbbox((0, 0), layer.polaroid_caption.strip(), font=font)
                tx = (target_w - (bbox[2] - bbox[0])) // 2
                ty = target_h - bot_pad + (bot_pad - (bbox[3] - bbox[1])) // 2 - 2
                draw.text((tx, ty), layer.polaroid_caption.strip(), font=font, fill="#1f2937")
        elif effective_frame == "glass" and not is_cutout:
            pad = max(10, int(18 * scale))
            pw = max(20, target_w - 2 * pad)
            ph = max(20, target_h - 2 * pad)
            card = Image.new("RGBA", (target_w, target_h), (0, 0, 0, 0))
            draw = ImageDraw.Draw(card)
            draw.rounded_rectangle(
                [0, 0, target_w - 1, target_h - 1],
                radius=max(rad_px, int(16 * scale)),
                fill=(255, 255, 255, 58),
                outline=(255, 255, 255, 175),
                width=max(2, int(2 * scale)),
            )
            fitted = ImageOps.fit(im, (pw, ph), method=Image.Resampling.LANCZOS, centering=centering)
            fitted = _apply_rounded_and_feather(fitted, max(4, rad_px), 0)
            card.paste(fitted, (pad, pad), fitted)
        elif effective_frame == "double" and not is_cutout:
            outer = max(6, int(max(layer.border_px, 8) * scale))
            inner = max(3, int(6 * scale))
            total_b = outer + inner
            pw = max(20, target_w - 2 * total_b)
            ph = max(20, target_h - 2 * total_b)
            card = Image.new("RGBA", (target_w, target_h), layer.border_color)
            draw = ImageDraw.Draw(card)
            draw.rectangle(
                [outer, outer, target_w - 1 - outer, target_h - 1 - outer],
                outline="#1e293b",
                width=max(1, int(2 * scale)),
            )
            fitted = ImageOps.fit(im, (pw, ph), method=Image.Resampling.LANCZOS, centering=centering)
            card.paste(fitted, (total_b, total_b), fitted)
        else:
            border = 0 if (is_cutout or effective_frame == "none") else max(0, int(layer.border_px * scale))
            inner_w = max(20, target_w - 2 * border)
            inner_h = max(20, target_h - 2 * border)
            fitted = ImageOps.fit(im, (inner_w, inner_h), method=Image.Resampling.LANCZOS, centering=centering)
            if border > 0:
                card = Image.new("RGBA", (target_w, target_h), layer.border_color)
                card.paste(fitted, (border, border), fitted)
            else:
                card = fitted

        # Abgerundete Ecken & weiche Kanten (Transparenz-Effekt)
        if not is_cutout and (rad_px > 0 or feather_px > 0):
            card = _apply_rounded_and_feather(card, rad_px, feather_px)
        card = _apply_layer_mask(card, layer.mask_path)
        card = _apply_layer_styles(card, layer, scale)



        if abs(layer.skew_x) > 0.1 or abs(layer.skew_y) > 0.1:
            card = _apply_skew(card, layer.skew_x, layer.skew_y)
        if abs(layer.rotation) > 0.1:
            card = card.rotate(layer.rotation, resample=Image.Resampling.BICUBIC, expand=True)

        dx = int(canvas_w * layer.x_rel - card.width / 2)
        dy = int(canvas_h * layer.y_rel - card.height / 2)
        return card, dx, dy

    @staticmethod
    def _composite_layer(
        canvas: Image.Image,
        overlay: Image.Image,
        dest_x: int,
        dest_y: int,
        opacity: float,
        blend_mode: str,
        clip_alpha: Image.Image | None = None,
    ) -> Image.Image:
        full_ov = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
        full_ov.paste(overlay, (dest_x, dest_y), overlay)
        if clip_alpha is not None:
            full_ov.putalpha(ImageChops.multiply(full_ov.getchannel("A"), clip_alpha))
        if opacity < 0.999:
            alpha = full_ov.getchannel("A").point(lambda a: int(a * max(0.0, min(1.0, opacity))))
            full_ov.putalpha(alpha)
        if blend_mode == "normal":
            return Image.alpha_composite(canvas, full_ov)
        blended_rgb = _apply_blend(canvas.convert("RGB"), full_ov.convert("RGB"), blend_mode)
        blended_rgba = blended_rgb.convert("RGBA")
        blended_rgba.putalpha(full_ov.getchannel("A"))
        return Image.alpha_composite(canvas, blended_rgba)

    @staticmethod
    def get_layer_rect_rel(
        doc: LayerDocument,
        layer: Layer,
        target_width: int = 800,
        target_height: int = 600,
    ) -> tuple[float, float, float, float]:
        """Liefert die exakte gerenderte Bounding-Box (x0, y0, x1, y1) einer Ebene in relativen Koordinaten [0..1]."""
        scale = target_width / max(float(doc.width), 1.0)
        res = LayerEngine._render_single_layer(layer, target_width, target_height, scale)
        if res is not None:
            card, dx, dy = res
            return (
                dx / float(target_width),
                dy / float(target_height),
                (dx + card.width) / float(target_width),
                (dy + card.height) / float(target_height),
            )
        w = max(0.06, layer.width_rel)
        h = layer.height_rel if layer.height_rel is not None else (0.22 if layer.kind == "empty" else w * 0.78)
        return (layer.x_rel - w / 2, layer.y_rel - h / 2, layer.x_rel + w / 2, layer.y_rel + h / 2)

    @staticmethod
    def hit_test_layers(
        doc: LayerDocument,
        rel_x: float,
        rel_y: float,
        target_width: int = 800,
        target_height: int = 600,
    ) -> int | None:
        """Photoshop-Auto-Auswahl: Klickt durch transparente Pixel (z. B. leeres Rahmen-Inneres oder PNG-Ecken) hindurch!"""
        px = int(round(rel_x * target_width))
        py = int(round(rel_y * target_height))
        scale = target_width / max(float(doc.width), 1.0)

        for idx in range(len(doc.layers) - 1, -1, -1):
            lay = doc.layers[idx]
            if not lay.visible or lay.opacity <= 0.01:
                continue
            res = LayerEngine._render_single_layer(lay, target_width, target_height, scale)
            if res is None:
                continue
            card, dx, dy = res
            lx = px - dx
            ly = py - dy
            if not (0 <= lx < card.width and 0 <= ly < card.height):
                continue

            # Bei Text reicht die kompakte Text-Box (damit man auch zwischen Buchstaben bequem klicken kann)
            if lay.kind == "text":
                return idx

            # Für Fotos, leere Rahmen und Mal-Ebenen: prüfe echten Alpha-Wert (inkl. kleiner 3px-Toleranz für dünne Linien)
            alpha = card.getchannel("A")
            hit_alpha = False
            rad = 4 if lay.kind == "empty" else 1
            for oy in range(max(0, ly - rad), min(card.height, ly + rad + 1)):
                for ox in range(max(0, lx - rad), min(card.width, lx + rad + 1)):
                    if alpha.getpixel((ox, oy)) > 12:
                        hit_alpha = True
                        break
                if hit_alpha:
                    break
            if hit_alpha:
                return idx
        return None

    @staticmethod
    def get_unrotated_mask_size_doc(doc: LayerDocument, layer: Layer) -> tuple[float, float]:
        """Liefert die exakte unrotierte Kartengröße (Breite, Höhe) in Dokument-Pixeln an der Stelle, wo _apply_layer_mask wirkt."""
        cw, ch = float(doc.width), float(doc.height)
        if layer.kind == "paint":
            tw = max(24.0, float(int(cw * layer.width_rel)))
            th = max(24.0, float(int(ch * (layer.height_rel if layer.height_rel is not None else 1.0))))
            return (tw, th)
        if layer.kind == "empty":
            tw = max(24.0, float(int(cw * layer.width_rel)))
            th = max(24.0, float(int(ch * (layer.height_rel if layer.height_rel is not None else 0.22))))
            return (tw, th)
        if layer.kind == "text":
            if not layer.text.strip():
                return (max(24.0, cw * 0.2), max(24.0, float(layer.font_size) * 1.4))
            font = _load_font(max(12, int(layer.font_size)), layer.font_family)
            tmp = Image.new("RGBA", (16, 16), (0, 0, 0, 0))
            draw = ImageDraw.Draw(tmp)
            align = layer.text_align if layer.text_align in ('left', 'center', 'right') else 'center'
            spacing = max(4, int(layer.font_size * 0.18))
            bbox = draw.multiline_textbbox((0, 0), layer.text, font=font, spacing=spacing, align=align)
            pad = 14
            tw = max(12.0, float(int(bbox[2] - bbox[0]) + 2 * pad))
            th = max(12.0, float(int(bbox[3] - bbox[1]) + 2 * pad))
            return (tw, th)

        # Foto-Ebene: exakte Zielgröße vor Shadow/Style/Skew/Rotation
        effective_frame = "polaroid" if layer.polaroid_style else layer.frame_style
        tw = max(24.0, float(int(cw * layer.width_rel)))
        if layer.height_rel is not None:
            th = max(24.0, float(int(ch * layer.height_rel)))
        elif effective_frame == "polaroid":
            th = max(24.0, float(int(tw * 1.16)))
        else:
            path = layer.active_image_path()
            aspect = 0.75
            if path is not None and path.exists():
                try:
                    with Image.open(path) as raw:
                        iw, ih = raw.size
                    cl, ct, cr, cb = layer.crop_box
                    crop_w = max(1.0, iw * max(0.05, min(1.0, cr) - max(0.0, cl)))
                    crop_h = max(1.0, ih * max(0.05, min(1.0, cb) - max(0.0, ct)))
                    aspect = crop_h / crop_w
                except OSError:
                    pass
            th = max(24.0, float(int(tw * aspect)))
        return (tw, th)

    @staticmethod
    def map_canvas_points_to_layer_local(
        doc: LayerDocument,
        layer: Layer,
        points_rel: list[tuple[float, float]],
    ) -> tuple[list[tuple[float, float]], float, float]:
        """Rechnet Canvas-Koordinaten [0..1] exakt (inkl. inverser Rotation & Skew!) in lokale Masken-Koordinaten [0..1] um."""
        mw, mh = LayerEngine.get_unrotated_mask_size_doc(doc, layer)
        cx_doc = doc.width * layer.x_rel
        cy_doc = doc.height * layer.y_rel

        # PIL Image.rotate(angle) dreht gegen den Uhrzeigersinn (Y nach unten):
        # Vorwärts: x' =  x*cos(a) + y*sin(a),  y' = -x*sin(a) + y*cos(a)
        # Invers:   x  =  x'*cos(a) - y'*sin(a), y  =  x'*sin(a) + y'*cos(a)
        rad = math.radians(float(layer.rotation))
        cos_a = math.cos(rad)
        sin_a = math.sin(rad)

        sx = max(-45.0, min(45.0, float(layer.skew_x)))
        sy = max(-45.0, min(45.0, float(layer.skew_y)))
        kx = math.tan(math.radians(sx)) if abs(sx) >= 0.1 else 0.0
        ky = math.tan(math.radians(sy)) if abs(sy) >= 0.1 else 0.0
        det = 1.0 - kx * ky
        use_skew = (kx != 0.0 or ky != 0.0) and abs(det) >= 1e-4

        out: list[tuple[float, float]] = []
        for rx, ry in points_rel:
            vx = rx * doc.width - cx_doc
            vy = ry * doc.height - cy_doc
            # 1. Inverse Rotation
            if abs(layer.rotation) > 0.1:
                ux = vx * cos_a - vy * sin_a
                uy = vx * sin_a + vy * cos_a
            else:
                ux, uy = vx, vy
            # 2. Inverser Skew
            if use_skew:
                lx = (ux - kx * uy) / det
                ly = (-ky * ux + uy) / det
            else:
                lx, ly = ux, uy
            # 3. Normieren auf [0..1] der unrotierten Maske
            out.append(((lx + mw / 2.0) / max(1.0, mw), (ly + mh / 2.0) / max(1.0, mh)))
        return out, mw, mh
