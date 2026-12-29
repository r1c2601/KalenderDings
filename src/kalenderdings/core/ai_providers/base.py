from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass

from kalenderdings.core.models import AIStyleConfig, Orientation, PaperFormat

STYLE_PRESETS: dict[str, str] = {
    "fotorealistisch": (
        "photorealistic editorial landscape photography, crisp natural lighting, 35mm lens"
    ),
    "aquarell": (
        "delicate watercolor painting on cold-press paper, soft pigment blooms, clean edges"
    ),
    "oelgemaelde": "classical oil painting, visible brushwork, rich depth, museum lighting",
    "illustration": (
        "modern vector-inspired editorial illustration, balanced negative space, refined palette"
    ),
    "drohne": "aerial drone landscape photography, high clarity, natural horizons",
}

ASPECT_DIMENSIONS: dict[tuple[PaperFormat, Orientation], tuple[int, int]] = {
    (PaperFormat.A4, Orientation.PORTRAIT): (1024, 1280),
    (PaperFormat.A4, Orientation.LANDSCAPE): (1280, 1024),
    (PaperFormat.A3, Orientation.PORTRAIT): (1024, 1408),
    (PaperFormat.A3, Orientation.LANDSCAPE): (1408, 1024),
    (PaperFormat.A2, Orientation.PORTRAIT): (1024, 1408),
    (PaperFormat.A2, Orientation.LANDSCAPE): (1408, 1024),
    (PaperFormat.A1, Orientation.PORTRAIT): (1024, 1408),
    (PaperFormat.A1, Orientation.LANDSCAPE): (1408, 1024),
    (PaperFormat.A0, Orientation.PORTRAIT): (1024, 1408),
    (PaperFormat.A0, Orientation.LANDSCAPE): (1408, 1024),
}


@dataclass
class ImageRequest:
    prompt: str
    negative_prompt: str = ""
    width: int = 1280
    height: int = 1024
    seed: int | None = None


@dataclass
class ImageResult:
    image_bytes: bytes
    mime_type: str
    provider: str
    prompt_used: str


def build_calendar_prompt(
    month_label: str,
    style: AIStyleConfig,
    paper_format: PaperFormat,
    orientation: Orientation,
    spiral_top: bool = True,
) -> tuple[str, str]:
    preset_desc = STYLE_PRESETS.get(style.style_preset, style.style_preset)
    parts = [f"Month: {month_label}"]
    if style.base_prompt.strip():
        parts.append(style.base_prompt.strip())
    parts.append(preset_desc)
    parts.append(f"layout format {paper_format.value} {orientation.value}")
    if spiral_top:
        parts.append("keep upper sky or top margin calm for spiral binding punch zone")
    parts.append("keep important subjects away from outer bleed edges")
    prompt = ", ".join(parts)

    neg_parts = [style.negative_prompt.strip()] if style.negative_prompt.strip() else []
    neg_parts.append("lowres, blurry, text overlay, logo")
    return prompt, ", ".join(neg_parts)


class AIImageProvider(ABC):
    name: str = "base"

    @abstractmethod
    def generate(self, request: ImageRequest) -> ImageResult:
        raise NotImplementedError
