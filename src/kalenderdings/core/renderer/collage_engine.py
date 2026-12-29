from __future__ import annotations

from dataclasses import dataclass
from io import BytesIO
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageOps

COLLAGE_LAYOUTS: dict[str, str] = {
    "grid_2x2": "2×2-Raster (4 Bilder)",
    "hero_left_2_right": "1 Groß links + 2 Klein rechts (3 Bilder)",
    "hero_top_2_bottom": "1 Groß oben + 2 Klein unten (3 Bilder)",
    "strip_3_horizontal": "3er-Streifen nebeneinander (3 Bilder)",
    "grid_2x3": "2×3-Raster (6 Bilder)",
    "polaroid": "Polaroid-Look (2–5 Bilder leicht gedreht)",
}

CROP_FOCUS_MAP: dict[str, tuple[float, float]] = {
    "center": (0.5, 0.5),
    "top": (0.5, 0.15),
    "bottom": (0.5, 0.85),
}


@dataclass
class CollageConfig:
    layout: str = "grid_2x2"
    width: int = 1600
    height: int = 1200
    padding_px: int = 36
    gap_px: int = 24
    border_px: int = 8
    border_color: str = "#ffffff"
    bg_color: str = "#1c2430"
    bg_image_path: Path | None = None
    crop_focus: str = "center"


class CollageEngine:
    """Erstellt druckfertige Foto-Collagen (offline mit Pillow, optional mit KI-Hintergrund)."""

    @staticmethod
    def render(image_paths: list[Path], config: CollageConfig) -> bytes:
        valid_paths = [p for p in image_paths if p.exists()]
        if not valid_paths:
            raise ValueError("Bitte mindestens ein gültiges Foto für die Collage auswählen.")

        canvas = CollageEngine._create_background(config)
        centering = CROP_FOCUS_MAP.get(config.crop_focus, (0.5, 0.5))

        if config.layout == "polaroid":
            CollageEngine._draw_polaroid(canvas, valid_paths[:5], config, centering)
        else:
            slots = CollageEngine._compute_slots(config)
            for idx, (x, y, w, h) in enumerate(slots):
                if idx >= len(valid_paths):
                    break
                CollageEngine._paste_slot(canvas, valid_paths[idx], x, y, w, h, config, centering)

        buf = BytesIO()
        canvas.convert("RGB").save(buf, format="JPEG", quality=95, optimize=True)
        return buf.getvalue()

    @staticmethod
    def _create_background(config: CollageConfig) -> Image.Image:
        if config.bg_image_path and config.bg_image_path.exists():
            with Image.open(config.bg_image_path) as bg:
                fitted = ImageOps.fit(
                    bg.convert("RGB"),
                    (config.width, config.height),
                    method=Image.Resampling.LANCZOS,
                    centering=(0.5, 0.5),
                )
                return fitted.convert("RGBA")
        return Image.new("RGBA", (config.width, config.height), config.bg_color)

    @staticmethod
    def _compute_slots(config: CollageConfig) -> list[tuple[int, int, int, int]]:
        pad = max(0, config.padding_px)
        gap = max(0, config.gap_px)
        avail_w = max(100, config.width - 2 * pad)
        avail_h = max(100, config.height - 2 * pad)

        layout = config.layout
        if layout == "grid_2x2":
            cw = (avail_w - gap) // 2
            ch = (avail_h - gap) // 2
            return [
                (pad, pad, cw, ch),
                (pad + cw + gap, pad, cw, ch),
                (pad, pad + ch + gap, cw, ch),
                (pad + cw + gap, pad + ch + gap, cw, ch),
            ]
        if layout == "hero_left_2_right":
            left_w = int((avail_w - gap) * 0.62)
            right_w = avail_w - gap - left_w
            rh = (avail_h - gap) // 2
            return [
                (pad, pad, left_w, avail_h),
                (pad + left_w + gap, pad, right_w, rh),
                (pad + left_w + gap, pad + rh + gap, right_w, avail_h - gap - rh),
            ]
        if layout == "hero_top_2_bottom":
            top_h = int((avail_h - gap) * 0.60)
            bot_h = avail_h - gap - top_h
            bw = (avail_w - gap) // 2
            return [
                (pad, pad, avail_w, top_h),
                (pad, pad + top_h + gap, bw, bot_h),
                (pad + bw + gap, pad + top_h + gap, avail_w - gap - bw, bot_h),
            ]
        if layout == "strip_3_horizontal":
            cw = (avail_w - 2 * gap) // 3
            return [
                (pad, pad, cw, avail_h),
                (pad + cw + gap, pad, cw, avail_h),
                (pad + 2 * (cw + gap), pad, avail_w - 2 * (cw + gap), avail_h),
            ]
        if layout == "grid_2x3":
            cw = (avail_w - 2 * gap) // 3
            ch = (avail_h - gap) // 2
            slots: list[tuple[int, int, int, int]] = []
            for r in range(2):
                for c in range(3):
                    slots.append((pad + c * (cw + gap), pad + r * (ch + gap), cw, ch))
            return slots
        # Fallback: 1 Bild
        return [(pad, pad, avail_w, avail_h)]

    @staticmethod
    def _paste_slot(
        canvas: Image.Image,
        img_path: Path,
        x: int,
        y: int,
        w: int,
        h: int,
        config: CollageConfig,
        centering: tuple[float, float],
    ) -> None:
        border = max(0, config.border_px)
        inner_w = max(20, w - 2 * border)
        inner_h = max(20, h - 2 * border)

        with Image.open(img_path) as im:
            fitted = ImageOps.fit(
                im.convert("RGB"),
                (inner_w, inner_h),
                method=Image.Resampling.LANCZOS,
                centering=centering,
            )

        if border > 0:
            draw = ImageDraw.Draw(canvas)
            draw.rectangle([x, y, x + w - 1, y + h - 1], fill=config.border_color)
        canvas.paste(fitted.convert("RGBA"), (x + border, y + border))

    @staticmethod
    def _draw_polaroid(
        canvas: Image.Image,
        img_paths: list[Path],
        config: CollageConfig,
        centering: tuple[float, float],
    ) -> None:
        count = len(img_paths)
        w, h = config.width, config.height
        card_w = int(w * (0.40 if count <= 3 else 0.32))
        card_h = int(card_w * 1.16)
        side_pad = max(12, int(card_w * 0.06))
        bot_pad = max(32, int(card_h * 0.17))
        photo_w = max(40, card_w - 2 * side_pad)
        photo_h = max(40, card_h - side_pad - bot_pad)

        presets: dict[int, list[tuple[float, float, float]]] = {
            1: [(0.50, 0.50, -3.0)],
            2: [(0.32, 0.50, -7.0), (0.68, 0.50, 6.0)],
            3: [(0.24, 0.52, -8.0), (0.50, 0.46, 2.0), (0.76, 0.53, 7.0)],
            4: [(0.27, 0.32, -7.0), (0.73, 0.31, 6.0), (0.30, 0.69, 4.0), (0.71, 0.68, -5.0)],
            5: [
                (0.22, 0.32, -8.0),
                (0.78, 0.31, 7.0),
                (0.25, 0.70, 5.0),
                (0.75, 0.70, -6.0),
                (0.50, 0.50, 1.5),
            ],
        }
        placements = presets.get(count, presets[5])

        for img_path, (cx_rel, cy_rel, angle) in zip(img_paths, placements, strict=False):
            card = Image.new("RGBA", (card_w, card_h), config.border_color)
            with Image.open(img_path) as im:
                fitted = ImageOps.fit(
                    im.convert("RGB"),
                    (photo_w, photo_h),
                    method=Image.Resampling.LANCZOS,
                    centering=centering,
                )
            card.paste(fitted.convert("RGBA"), (side_pad, side_pad))

            # Weicher Schatten
            shadow_pad = 24
            shadow = Image.new(
                "RGBA", (card_w + 2 * shadow_pad, card_h + 2 * shadow_pad), (0, 0, 0, 0)
            )
            s_draw = ImageDraw.Draw(shadow)
            s_draw.rectangle(
                [shadow_pad + 6, shadow_pad + 8, shadow_pad + card_w + 6, shadow_pad + card_h + 8],
                fill=(0, 0, 0, 110),
            )
            shadow = shadow.filter(ImageFilter.GaussianBlur(10))
            shadow.paste(card, (shadow_pad, shadow_pad), card)

            rotated = shadow.rotate(angle, resample=Image.Resampling.BICUBIC, expand=True)
            px = int(w * cx_rel - rotated.width / 2)
            py = int(h * cy_rel - rotated.height / 2)
            canvas.alpha_composite(rotated, dest=(px, py))
