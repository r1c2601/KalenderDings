from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from PIL import Image

PAPER_MM: dict[str, tuple[float, float]] = {
    "A4": (210.0, 297.0),
    "A3": (297.0, 420.0),
    "A2": (420.0, 594.0),
    "A1": (594.0, 841.0),
    "A0": (841.0, 1189.0),
}


@dataclass
class DpiStatus:
    dpi: int
    level: str  # "green" | "yellow" | "red" | "none"
    label: str
    img_px: tuple[int, int] | None = None


def evaluate_print_dpi(
    image_path: Path | None,
    paper_format: str = "A3",
    orientation: str = "portrait",
    month: int = 1,
    side: str = "front",
    layout_style: str = "grid",
) -> DpiStatus:
    """Berechnet die effektive Druck-DPI des Bildes für das gewählte DIN-Format (A4–A0) & liefert eine Ampel."""
    if image_path is None or not image_path.exists():
        return DpiStatus(dpi=0, level="none", label="Druck-Check: Kein Bild auf dieser Seite")
    try:
        with Image.open(image_path) as im:
            iw, ih = im.size
    except OSError:
        return DpiStatus(dpi=0, level="none", label="Druck-Check: Bild nicht lesbar")

    w_mm, h_mm = PAPER_MM.get(paper_format.upper(), (297.0, 420.0))
    if orientation == "landscape":
        w_mm, h_mm = h_mm, w_mm

    box_w_mm = w_mm * 0.88
    box_h_mm = h_mm * 0.86
    if side == "back":
        target_w_mm, target_h_mm = box_w_mm, box_h_mm
    elif month == 0:
        target_w_mm, target_h_mm = box_w_mm, box_h_mm * 0.65
    elif layout_style == "columns":
        target_w_mm, target_h_mm = box_w_mm, box_h_mm * 0.30
    else:
        target_w_mm, target_h_mm = box_w_mm, box_h_mm * 0.47

    # Effektive DPI beim Einpassen (preserveAspectRatio)
    scale_w = (target_w_mm / 25.4) / max(1.0, float(iw))
    scale_h = (target_h_mm / 25.4) / max(1.0, float(ih))
    inch_per_px = min(scale_w, scale_h)
    dpi = int(round(1.0 / max(1e-6, inch_per_px)))

    if dpi >= 200:
        return DpiStatus(dpi=dpi, level="green", label=f"🟢 Druck {paper_format}: ~{dpi} DPI (Top)", img_px=(iw, ih))
    if dpi >= 120:
        return DpiStatus(dpi=dpi, level="yellow", label=f"🟡 Druck {paper_format}: ~{dpi} DPI (OK)", img_px=(iw, ih))
    return DpiStatus(dpi=dpi, level="red", label=f"🔴 Druck {paper_format}: ~{dpi} DPI (Gering!)", img_px=(iw, ih))
