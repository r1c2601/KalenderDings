from __future__ import annotations

from typing import Any

from kalenderdings.core.ai_providers.base import AIImageProvider
from kalenderdings.core.ai_providers.comfyui import ComfyUIProvider
from kalenderdings.core.ai_providers.custom_provider import (
    CustomOpenAICompatibleProvider,
    CustomURLTemplateProvider,
)
from kalenderdings.core.ai_providers.fal_flux import FalFluxProvider
from kalenderdings.core.ai_providers.gemini import GeminiImagenProvider
from kalenderdings.core.ai_providers.huggingface import HuggingFaceProvider
from kalenderdings.core.ai_providers.openai_dalle import OpenAIDalleProvider
from kalenderdings.core.ai_providers.pollinations import PollinationsProvider


def create_provider_from_config(cfg: dict[str, Any]) -> AIImageProvider:
    kind = str(cfg.get("kind", "pollinations")).lower()
    api_key = str(cfg.get("api_key", ""))
    base_url = str(cfg.get("base_url", ""))
    model = str(cfg.get("model", ""))
    name = str(cfg.get("name", kind))

    if kind == "pollinations":
        return PollinationsProvider(base_url=base_url or "https://image.pollinations.ai/prompt")
    if kind == "gemini":
        return GeminiImagenProvider(
            api_key=api_key,
            model=model or "imagen-3.0-generate-002",
            base_url=base_url or "https://generativelanguage.googleapis.com/v1beta",
        )
    if kind == "openai":
        return OpenAIDalleProvider(api_key=api_key, model=model or "gpt-image-1")
    if kind == "fal_flux":
        return FalFluxProvider(
            api_key=api_key,
            endpoint=base_url or "https://fal.run/fal-ai/flux/schnell",
        )
    if kind == "huggingface":
        return HuggingFaceProvider(
            api_key=api_key,
            endpoint=base_url
            or "https://router.huggingface.co/hf-inference/models/black-forest-labs/FLUX.1-schnell",
        )
    if kind == "comfyui":
        return ComfyUIProvider(base_url=base_url or "http://127.0.0.1:8188")
    if kind == "openai_compatible":
        return CustomOpenAICompatibleProvider(
            name=name, base_url=base_url, model=model, api_key=api_key
        )
    if kind == "url_template":
        return CustomURLTemplateProvider(name=name, url_template=base_url)
    raise ValueError(f"Anbieter-Typ '{kind}' unterstützt keine direkte API-Generierung.")


def provider_status_label(cfg: dict[str, Any]) -> str:
    kind = str(cfg.get("kind", "")).lower()
    if kind in ("pollinations", "url_template"):
        return "Aktiv (Kein Key nötig)"
    if kind == "browser_bridge":
        return "Browser-Brücke"
    if kind == "comfyui":
        return f"Lokal ({cfg.get('base_url', '')})"
    if str(cfg.get("api_key", "")).strip():
        return "Aktiv (Key hinterlegt)"
    return "Inaktiv (Key fehlt)"
