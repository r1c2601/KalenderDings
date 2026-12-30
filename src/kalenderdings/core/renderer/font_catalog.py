from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path

from PIL import ImageFont

DEFAULT_FONT_LABEL = "Standard (Sans)"


def _candidate_font_dirs() -> list[Path]:
    dirs: list[Path] = []
    windir = os.environ.get("WINDIR")
    if windir:
        dirs.append(Path(windir) / "Fonts")
    local_app = os.environ.get("LOCALAPPDATA")
    if local_app:
        dirs.append(Path(local_app) / "Microsoft/Windows/Fonts")
    for unix_dir in (
        Path("/usr/share/fonts"),
        Path("/usr/local/share/fonts"),
        Path.home() / ".fonts",
        Path.home() / ".local/share/fonts",
        Path("/System/Library/Fonts"),
        Path("/Library/Fonts"),
    ):
        if unix_dir.exists():
            dirs.append(unix_dir)
    return [d for d in dirs if d.exists()]


def _friendly_font_name(path: Path) -> str:
    stem = path.stem.replace("_", " ").replace("-", " ").strip()
    return " ".join(part.capitalize() if part.islower() else part for part in stem.split())


@lru_cache(maxsize=1)
def discover_system_fonts() -> dict[str, Path]:
    """Scannt System-Schriftarten (.ttf/.otf) und liefert {Anzeigename: Pfad}."""
    found: dict[str, Path] = {}
    for folder in _candidate_font_dirs():
        try:
            for ext in ("*.ttf", "*.otf"):
                for p in folder.rglob(ext):
                    if not p.is_file():
                        continue
                    label = _friendly_font_name(p)
                    if label and label not in found:
                        found[label] = p
        except OSError:
            continue
    return dict(sorted(found.items(), key=lambda kv: kv[0].lower()))


def list_font_names() -> list[str]:
    return [DEFAULT_FONT_LABEL, *discover_system_fonts().keys()]


def load_font_by_name(
    font_name: str | None, size: int
) -> ImageFont.ImageFont | ImageFont.FreeTypeFont:
    px = max(10, int(size))
    if font_name and font_name != DEFAULT_FONT_LABEL:
        fonts = discover_system_fonts()
        path = fonts.get(font_name)
        if path is None:
            low = font_name.strip().lower()
            for k, v in fonts.items():
                if k.lower() == low or v.stem.lower() == low:
                    path = v
                    break
        if path is not None and path.exists():
            try:
                return ImageFont.truetype(str(path), px)
            except OSError:
                pass
        try:
            return ImageFont.truetype(font_name, px)
        except OSError:
            pass

    for candidate in (
        "segoeui.ttf",
        "arial.ttf",
        "DejaVuSans.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    ):
        try:
            return ImageFont.truetype(candidate, px)
        except OSError:
            continue
    return ImageFont.load_default()
