from __future__ import annotations

import base64

import requests

from kalenderdings.core.ai_providers.base import AIImageProvider, ImageRequest, ImageResult


class GeminiImagenProvider(AIImageProvider):
    """Nativer Google Gemini / Imagen Provider über Google AI Studio API-Key."""

    name = "gemini"

    def __init__(
        self,
        api_key: str,
        model: str = "imagen-3.0-generate-002",
        base_url: str = "https://generativelanguage.googleapis.com/v1beta",
        timeout: int = 90,
    ) -> None:
        if not api_key.strip():
            raise ValueError(
                "Google Gemini API-Key fehlt. Bitte im Zahnrad (⚙) unter 'KI-Anbieter' eintragen."
            )
        self.api_key = api_key.strip()
        self.model = model.strip() or "imagen-3.0-generate-002"
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout

    def generate(self, request: ImageRequest) -> ImageResult:
        ratio = "4:3" if request.width >= request.height else "3:4"
        url = f"{self.base_url}/models/{self.model}:predict?key={self.api_key}"
        payload = {
            "instances": [{"prompt": request.prompt}],
            "parameters": {
                "sampleCount": 1,
                "aspectRatio": ratio,
            },
        }
        resp = requests.post(url, json=payload, timeout=self.timeout)
        resp.raise_for_status()
        data = resp.json()
        preds = data.get("predictions") or []
        if not preds or "bytesBase64Encoded" not in preds[0]:
            raise RuntimeError("Google Gemini hat keine Bilddaten zurückgegeben.")
        img_bytes = base64.b64decode(preds[0]["bytesBase64Encoded"])
        return ImageResult(
            image_bytes=img_bytes,
            mime_type=preds[0].get("mimeType", "image/png"),
            provider=self.name,
            prompt_used=request.prompt,
        )
