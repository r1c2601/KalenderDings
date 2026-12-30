from __future__ import annotations

import math
import random

from PIL import Image, ImageChops, ImageDraw, ImageFilter

TEXTURE_PRESETS: dict[str, str] = {
    "none": "Keine (Volltonfarbe)",
    "transparent": "Transparent (Schachbrett / Leer)",
    "watercolor": "Aquarellpapier",
    "linen": "Leinenstoff",
    "wood": "Helles Holz",
    "slate": "Dunkler Schiefer",
    "concrete": "Beton / Stein",
    "bokeh": "Soft-Bokeh",
}


def _hex_to_rgb(color: str) -> tuple[int, int, int]:
    c = color.strip().lstrip("#")
    if len(c) == 3:
        c = "".join(ch * 2 for ch in c)
    if len(c) != 6:
        return (28, 36, 48)
    try:
        return (int(c[0:2], 16), int(c[2:4], 16), int(c[4:6], 16))
    except ValueError:
        return (28, 36, 48)


def _clamp(v: float) -> int:
    return max(0, min(255, int(v)))


def generate_texture(
    texture_key: str,
    width: int,
    height: int,
    base_color: str = "#161e2a",
    seed: int = 42,
) -> Image.Image:
    """Erzeugt drucktaugliche Hintergrund-Texturen komplett offline mit Pillow."""
    rgb = _hex_to_rgb(base_color)
    base = Image.new("RGBA", (width, height), (*rgb, 255))
    if texture_key == "none" or texture_key not in TEXTURE_PRESETS:
        return base

    rng = random.Random(seed)
    # Render pattern at moderate working resolution for speed, then smooth upscale
    work_w = min(width, 640)
    work_h = max(1, int(work_w * (height / max(width, 1))))

    if texture_key == "watercolor":
        layer = Image.new("RGBA", (work_w, work_h), (*rgb, 255))
        draw = ImageDraw.Draw(layer)
        for _ in range(28):
            cx = rng.randint(-40, work_w + 40)
            cy = rng.randint(-40, work_h + 40)
            rx = rng.randint(work_w // 8, work_w // 3)
            ry = rng.randint(work_h // 8, work_h // 3)
            delta = rng.randint(-28, 34)
            col = (_clamp(rgb[0] + delta), _clamp(rgb[1] + delta + 4), _clamp(rgb[2] + delta + 8), 55)
            draw.ellipse([cx - rx, cy - ry, cx + rx, cy + ry], fill=col)
        layer = layer.filter(ImageFilter.GaussianBlur(radius=18))
        # Subtle paper grain
        grain = Image.effect_noise((work_w, work_h), 12).convert("RGB")
        blended = Image.blend(layer.convert("RGB"), grain, 0.06)
        return blended.resize((width, height), Image.Resampling.BICUBIC).convert("RGBA")

    if texture_key == "linen":
        layer = Image.new("RGB", (work_w, work_h), rgb)
        draw = ImageDraw.Draw(layer)
        step = 4
        light = (_clamp(rgb[0] + 16), _clamp(rgb[1] + 16), _clamp(rgb[2] + 16))
        dark = (_clamp(rgb[0] - 14), _clamp(rgb[1] - 14), _clamp(rgb[2] - 14))
        for y in range(0, work_h, step):
            col = light if (y // step) % 2 == 0 else dark
            draw.line([(0, y), (work_w, y)], fill=col, width=1)
        for x in range(0, work_w, step):
            col = dark if (x // step) % 2 == 0 else light
            draw.line([(x, 0), (x, work_h)], fill=col, width=1)
        noise = Image.effect_noise((work_w, work_h), 10).convert("RGB")
        out = Image.blend(layer, noise, 0.08)
        return out.resize((width, height), Image.Resampling.BICUBIC).convert("RGBA")

    if texture_key == "wood":
        # Warm wood tint blended with base color
        wood_base = (
            _clamp(rgb[0] * 0.45 + 196 * 0.55),
            _clamp(rgb[1] * 0.45 + 164 * 0.55),
            _clamp(rgb[2] * 0.45 + 124 * 0.55),
        )
        layer = Image.new("RGB", (work_w, work_h), wood_base)
        draw = ImageDraw.Draw(layer)
        for y in range(0, work_h, 2):
            wave = math.sin(y * 0.09) * 14 + math.sin(y * 0.025) * 10 + rng.uniform(-4, 4)
            col = (
                _clamp(wood_base[0] + wave),
                _clamp(wood_base[1] + wave * 0.85),
                _clamp(wood_base[2] + wave * 0.65),
            )
            draw.line([(0, y), (work_w, y)], fill=col, width=2)
        layer = layer.filter(ImageFilter.GaussianBlur(radius=1.2))
        return layer.resize((width, height), Image.Resampling.BICUBIC).convert("RGBA")

    if texture_key == "slate":
        slate_base = (
            _clamp(rgb[0] * 0.5 + 34 * 0.5),
            _clamp(rgb[1] * 0.5 + 42 * 0.5),
            _clamp(rgb[2] * 0.5 + 52 * 0.5),
        )
        layer = Image.new("RGB", (work_w, work_h), slate_base)
        draw = ImageDraw.Draw(layer)
        for _ in range(45):
            y0 = rng.randint(0, work_h)
            h_band = rng.randint(8, 36)
            d = rng.randint(-14, 14)
            col = (_clamp(slate_base[0] + d), _clamp(slate_base[1] + d), _clamp(slate_base[2] + d + 2))
            draw.polygon(
                [(0, y0), (work_w, y0 + rng.randint(-12, 12)), (work_w, y0 + h_band), (0, y0 + h_band)],
                fill=col,
            )
        noise = Image.effect_noise((work_w, work_h), 18).convert("RGB")
        out = Image.blend(layer.filter(ImageFilter.GaussianBlur(radius=2)), noise, 0.12)
        return out.resize((width, height), Image.Resampling.BICUBIC).convert("RGBA")

    if texture_key == "concrete":
        conc = (
            _clamp(rgb[0] * 0.35 + 150 * 0.65),
            _clamp(rgb[1] * 0.35 + 152 * 0.65),
            _clamp(rgb[2] * 0.35 + 154 * 0.65),
        )
        layer = Image.new("RGB", (work_w, work_h), conc)
        n1 = Image.effect_noise((work_w, work_h), 28).convert("RGB")
        n2 = Image.effect_noise((work_w // 4, work_h // 4), 35).convert("RGB").resize(
            (work_w, work_h), Image.Resampling.BICUBIC
        )
        out = ImageChops.blend(layer, n1, 0.14)
        out = ImageChops.blend(out, n2, 0.18)
        return out.resize((width, height), Image.Resampling.BICUBIC).convert("RGBA")

    if texture_key == "bokeh":
        layer = Image.new("RGBA", (work_w, work_h), (*rgb, 255))
        overlay = Image.new("RGBA", (work_w, work_h), (0, 0, 0, 0))
        draw = ImageDraw.Draw(overlay)
        accents = [
            (_clamp(rgb[0] + 75), _clamp(rgb[1] + 95), _clamp(rgb[2] + 90)),
            (_clamp(rgb[0] + 110), _clamp(rgb[1] + 70), _clamp(rgb[2] + 40)),
            (_clamp(rgb[0] + 45), _clamp(rgb[1] + 110), _clamp(rgb[2] + 120)),
        ]
        for _ in range(36):
            cx = rng.randint(0, work_w)
            cy = rng.randint(0, work_h)
            r = rng.randint(14, max(24, work_w // 9))
            ac = rng.choice(accents)
            alpha = rng.randint(24, 72)
            draw.ellipse([cx - r, cy - r, cx + r, cy + r], fill=(*ac, alpha))
        overlay = overlay.filter(ImageFilter.GaussianBlur(radius=8))
        combined = Image.alpha_composite(layer, overlay)
        return combined.resize((width, height), Image.Resampling.BICUBIC)

    return base


def generate_checkerboard(
    width: int,
    height: int,
    cell_size: int = 16,
    light_rgb: tuple[int, int, int] = (203, 213, 225),
    dark_rgb: tuple[int, int, int] = (148, 163, 184),
) -> Image.Image:
    """Erzeugt das klassische Photoshop-Schachbrettmuster für transparente Hintergründe."""
    img = Image.new("RGBA", (width, height), (*light_rgb, 255))
    draw = ImageDraw.Draw(img)
    step = max(6, cell_size)
    for y in range(0, height, step):
        row_even = (y // step) % 2 == 0
        for x in range(0, width, step):
            col_even = (x // step) % 2 == 0
            if row_even != col_even:
                draw.rectangle([x, y, x + step - 1, y + step - 1], fill=(*dark_rgb, 255))
    return img
