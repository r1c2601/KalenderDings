from __future__ import annotations

import requests

from kalenderdings.core.ai_providers.base import AIImageProvider, ImageRequest, ImageResult


class ComfyUIProvider(AIImageProvider):
    """Lokaler Provider (z. B. Homelab ComfyUI-Instanz)."""

    name = "comfyui"

    def __init__(self, base_url: str = "http://127.0.0.1:8188", timeout: int = 120) -> None:
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout

    def generate(self, request: ImageRequest) -> ImageResult:
        # Erwartet einen einfachen Proxy/Endpoint oder prüft Erreichbarkeit sauber.
        resp = requests.get(f"{self.base_url}/system_stats", timeout=min(self.timeout, 10))
        resp.raise_for_status()
        raise NotImplementedError(
            "ComfyUI Workflow-ID/JSON muss projektspezifisch hinterlegt werden (Server erreichbar)."
        )
