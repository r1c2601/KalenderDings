from __future__ import annotations

import copy
import json
from pathlib import Path
from typing import Any

from kalenderdings.core.paths import get_app_data_dir

DEFAULT_AI_PROVIDERS: list[dict[str, Any]] = [
    {
        "id": "pollinations",
        "name": "Pollinations.ai (Kostenlos)",
        "kind": "pollinations",
        "enabled": True,
        "builtin": True,
        "api_key": "",
        "base_url": "https://image.pollinations.ai/prompt",
        "model": "",
        "help_url": "https://pollinations.ai",
        "badge": "Kostenlos",
    },
    {
        "id": "gemini",
        "name": "Google Gemini / Imagen",
        "kind": "gemini",
        "enabled": True,
        "builtin": True,
        "api_key": "",
        "base_url": "https://generativelanguage.googleapis.com/v1beta",
        "model": "imagen-4.0-fast-generate-001",
        "help_url": "https://aistudio.google.com/apikey",
        "badge": "Google AI",
    },
    {
        "id": "openai_dalle",
        "name": "OpenAI (gpt-image-1)",
        "kind": "openai",
        "enabled": True,
        "builtin": True,
        "api_key": "",
        "base_url": "https://api.openai.com/v1/images/generations",
        "model": "gpt-image-1",
        "help_url": "https://platform.openai.com/api-keys",
        "badge": "OpenAI",
    },
    {
        "id": "fal_flux",
        "name": "fal.ai (Flux Schnell)",
        "kind": "fal_flux",
        "enabled": True,
        "builtin": True,
        "api_key": "",
        "base_url": "https://fal.run/fal-ai/flux/schnell",
        "model": "flux/schnell",
        "help_url": "https://fal.ai/dashboard/keys",
        "badge": "Flux",
    },
    {
        "id": "huggingface",
        "name": "Hugging Face (Flux.1)",
        "kind": "huggingface",
        "enabled": True,
        "builtin": True,
        "api_key": "",
        "base_url": "https://router.huggingface.co/hf-inference/models/black-forest-labs/FLUX.1-schnell",
        "model": "black-forest-labs/FLUX.1-schnell",
        "help_url": "https://huggingface.co/settings/tokens",
        "badge": "Open Source",
    },
    {
        "id": "comfyui",
        "name": "Lokales ComfyUI",
        "kind": "comfyui",
        "enabled": True,
        "builtin": True,
        "api_key": "",
        "base_url": "http://127.0.0.1:8188",
        "model": "",
        "help_url": "https://github.com/comfyanonymous/ComfyUI",
        "badge": "Lokal",
    },
]

DEFAULT_SETTINGS: dict[str, Any] = {
    "general": {
        "output_dir": "",
        "default_format": "A3",
        "default_orientation": "portrait",
        "default_state": "SN",
        "default_pdf_theme": "classic_light",
    },
    "default_provider": "pollinations",
    "ai_providers": DEFAULT_AI_PROVIDERS,
    "print": {
        "default_printer": "(Systemstandarddrucker)",
        "default_bleed_mm": 3.0,
        "crop_marks": True,
        "spiral_margin_mm": 16.0,
        "vacation_matrix_back_cover": True,
        "after_export_action": "open",  # open | print | none
    },
    "collage": {
        "default_layout": "grid_2x2",
        "default_gap_px": 24,
        "default_border_px": 8,
        "default_border_color": "#ffffff",
        "default_bg_color": "#161e2a",
        "default_texture": "transparent",
        "default_crop_focus": "top",
        "cutout_mode": "magic_wand",  # magic_wand | removebg_api | local_rembg
        "magic_wand_tolerance": 36,
        "magic_wand_feather": 2,
        "removebg_api_key": "",
    },
}


class SettingsStore:
    def __init__(self, settings_path: Path | None = None) -> None:
        self.path = settings_path or (get_app_data_dir() / "settings.json")

    def load(self) -> dict[str, Any]:
        merged = copy.deepcopy(DEFAULT_SETTINGS)
        if not self.path.exists():
            return merged
        try:
            raw = json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            return merged

        # Migrate legacy v0.3/v0.4 "providers" dict if present
        legacy_providers = raw.get("providers")
        if isinstance(legacy_providers, dict) and "ai_providers" not in raw:
            for item in merged["ai_providers"]:
                if item["id"] == "openai_dalle":
                    item["api_key"] = str(legacy_providers.get("openai_api_key", ""))
                elif item["id"] == "fal_flux":
                    item["api_key"] = str(legacy_providers.get("fal_api_key", ""))
                elif item["id"] == "comfyui":
                    item["base_url"] = str(
                        legacy_providers.get("comfyui_url", "http://127.0.0.1:8188")
                    )

        for section in ("general", "print", "collage"):
            if isinstance(raw.get(section), dict):
                merged[section].update(raw[section])

        if isinstance(raw.get("default_provider"), str) and raw["default_provider"]:
            merged["default_provider"] = raw["default_provider"]

        if isinstance(raw.get("ai_providers"), list) and raw["ai_providers"]:
            existing_ids = {p.get("id") for p in raw["ai_providers"] if isinstance(p, dict)}
            combined = [copy.deepcopy(p) for p in raw["ai_providers"] if isinstance(p, dict)]
            for default_p in DEFAULT_AI_PROVIDERS:
                if default_p["id"] not in existing_ids:
                    combined.append(copy.deepcopy(default_p))
            merged["ai_providers"] = combined

        for item in merged["ai_providers"]:
            if isinstance(item, dict) and item.get("id") == "gemini":
                if str(item.get("model", "")).strip() == "imagen-3.0-generate-002":
                    item["model"] = "imagen-4.0-fast-generate-001"

        return merged

    def save(self, data: dict[str, Any]) -> Path:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(
            json.dumps(data, indent=2, ensure_ascii=False) + "\n",
            encoding="utf-8",
        )
        return self.path
