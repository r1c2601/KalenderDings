from __future__ import annotations

from PIL import Image, ImageFilter


def apply_levels_and_wb(
    im: Image.Image,
    levels_black: int = 0,
    levels_gamma: float = 1.0,
    levels_white: int = 255,
    wb_temp: int = 0,
    wb_tint: int = 0,
    blur_px: float = 0.0,
    sharpen_amount: int = 0,
) -> Image.Image:
    """Wendet Tonwertkorrektur (Schwarz/Gamma/Weiß), Weißabgleich (Temp/Tönung), Weichzeichner & Schärfen per schneller LUT an."""
    need_levels = levels_black > 0 or levels_white < 255 or abs(levels_gamma - 1.0) > 0.01
    need_wb = wb_temp != 0 or wb_tint != 0
    need_blur = blur_px > 0.1
    need_sharp = sharpen_amount > 0

    if not (need_levels or need_wb or need_blur or need_sharp):
        return im

    cur = im.convert("RGBA")
    alpha = cur.getchannel("A")
    rgb = cur.convert("RGB")

    # 1. Tonwertkorrektur (Levels / Gradation) + Weißabgleich kombiniert in einer 256-Einträge-LUT pro Kanal
    if need_levels or need_wb:
        b_pt = max(0, min(240, int(levels_black)))
        w_pt = max(b_pt + 10, min(255, int(levels_white)))
        span = float(w_pt - b_pt)
        gamma = max(0.25, min(3.5, float(levels_gamma)))
        inv_gamma = 1.0 / gamma

        # Weißabgleich-Faktoren (sanft & natürlich)
        t_val = max(-100, min(100, int(wb_temp))) / 100.0
        g_val = max(-100, min(100, int(wb_tint))) / 100.0
        r_mult = 1.0 + t_val * 0.22 + g_val * 0.06
        g_mult = 1.0 - g_val * 0.16
        b_mult = 1.0 - t_val * 0.22 + g_val * 0.06

        def _build_lut(mult: float) -> list[int]:
            lut: list[int] = []
            for v in range(256):
                if need_levels:
                    norm = max(0.0, min(1.0, (v - b_pt) / span))
                    norm = norm ** inv_gamma
                    val = norm * 255.0
                else:
                    val = float(v)
                val *= mult
                lut.append(max(0, min(255, int(round(val)))))
            return lut

        lut_r = _build_lut(r_mult)
        lut_g = _build_lut(g_mult)
        lut_b = _build_lut(b_mult)
        rgb = rgb.point(lut_r + lut_g + lut_b)

    # 2. Weichzeichner (Gaussian Blur)
    if need_blur:
        r_blur = max(0.2, min(30.0, float(blur_px)))
        rgb = rgb.filter(ImageFilter.GaussianBlur(radius=r_blur))

    # 3. Schärfen (Unsharp Mask)
    if need_sharp:
        pct = max(10, min(300, int(sharpen_amount)))
        rgb = rgb.filter(ImageFilter.UnsharpMask(radius=1.6, percent=pct, threshold=2))

    out = rgb.convert("RGBA")
    out.putalpha(alpha)
    return out
