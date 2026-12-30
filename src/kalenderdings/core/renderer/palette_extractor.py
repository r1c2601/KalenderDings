from __future__ import annotations

from PIL import Image


def extract_dominant_colors(image: Image.Image, count: int = 5) -> list[str]:
    """Extrahiert bis zu `count` dominante, optisch gut getrennte Hex-Farben aus einem Bild."""
    rgb = image.convert("RGB")
    small = rgb.copy()
    small.thumbnail((120, 120), Image.Resampling.BILINEAR)
    # Median-Cut Quantisierung in Pillow (sehr schnell & zuverlässig)
    quant = small.quantize(colors=max(count * 3, 12), method=Image.Quantize.MEDIANCUT)
    pal = quant.getpalette() or []
    counts = sorted(quant.getcolors() or [], reverse=True)

    chosen: list[tuple[int, int, int]] = []
    for _cnt, idx in counts:
        if idx * 3 + 2 >= len(pal):
            continue
        col = (pal[idx * 3], pal[idx * 3 + 1], pal[idx * 3 + 2])
        # Ähnliche Duplikate überspringen, damit die Palette vielfältig bleibt
        if all(
            ((col[0] - c[0]) ** 2 + (col[1] - c[1]) ** 2 + (col[2] - c[2]) ** 2) > 900
            for c in chosen
        ):
            chosen.append(col)
        if len(chosen) >= count:
            break

    # Fallback falls Bild fast einfarbig ist
    if not chosen:
        chosen = [(20, 184, 166), (249, 115, 22), (248, 250, 252), (30, 41, 59), (245, 158, 11)]
    return [f"#{r:02x}{g:02x}{b:02x}" for r, g, b in chosen]
