from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from kalenderdings.core.paths import get_app_data_dir

DEFAULT_SETTINGS: dict[str, Any] = {
    "output_dir": "",
    "default_provider": "pollinations",
    "providers": {
        "openai_api_key": "",
        "fal_api_key": "",
        "comfyui_url": "http://127.0.0.1:8188",
    },
}


class SettingsStore:
    def __init__(self, settings_path: Path | None = None) -> None:
        self.path = settings_path or (get_app_data_dir() / "settings.json")

    def load(self) -> dict[str, Any]:
        if not self.path.exists():
            return json.loads(json.dumps(DEFAULT_SETTINGS))
        try:
            raw = json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            return json.loads(json.dumps(DEFAULT_SETTINGS))
        merged = json.loads(json.dumps(DEFAULT_SETTINGS))
        merged.update({k: v for k, v in raw.items() if k != "providers"})
        if isinstance(raw.get("providers"), dict):
            merged["providers"].update(raw["providers"])
        return merged

    def save(self, data: dict[str, Any]) -> Path:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(
            json.dumps(data, indent=2, ensure_ascii=False) + "\n",
            encoding="utf-8",
        )
        return self.path
