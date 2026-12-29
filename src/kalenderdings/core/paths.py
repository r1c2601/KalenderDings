from __future__ import annotations

import os
import shutil
import sys
from pathlib import Path


def bundled_base_dir() -> Path:
    """Gibt den Paket-Basisordner zurück (PyInstaller _MEIPASS oder src/kalenderdings)."""
    meipass = getattr(sys, "_MEIPASS", None)
    if meipass:
        candidate = Path(meipass) / "kalenderdings"
        if candidate.exists():
            return candidate
        return Path(meipass)
    return Path(__file__).resolve().parents[1]


def resource_path(relative_path: str) -> Path:
    return bundled_base_dir() / relative_path


def get_app_data_dir() -> Path:
    """Persistenter Nutzerordner (schreibbar auch bei --onefile EXE)."""
    local_app_data = os.environ.get("LOCALAPPDATA")
    if local_app_data:
        base = Path(local_app_data) / "KalenderDings"
    else:
        base = Path.home() / ".kalenderdings"
    for sub in ("templates", "events", "cache", "images", "projects", "output"):
        (base / sub).mkdir(parents=True, exist_ok=True)
    return base


def seed_initial_data(app_data_dir: Path | None = None) -> Path:
    """Kopiert mitgelieferte Beispiel-Vorlagen/-Termine einmalig in den Nutzerordner."""
    target = app_data_dir or get_app_data_dir()
    bundled_data = resource_path("data")
    for folder_name in ("templates", "events"):
        src_dir = bundled_data / folder_name
        dst_dir = target / folder_name
        dst_dir.mkdir(parents=True, exist_ok=True)
        if src_dir.exists() and not any(dst_dir.glob("*.json")):
            for item in src_dir.glob("*.json"):
                shutil.copy2(item, dst_dir / item.name)
    return target
