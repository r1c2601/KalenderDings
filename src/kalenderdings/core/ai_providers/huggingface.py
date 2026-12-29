from __future__ import annotations

import requests

from kalenderdings.core.ai_providers.base import AIImageProvider, ImageRequest, ImageResult


class HuggingFaceProvider(AIImageProvider):
    """Hugging Face Inference API (z. B. FLUX.1-schnell) mit eigenem Token."""

    name = "huggingface"

    def __init__(
        self,
        api_key: str,
        endpoint: str = "https://router.huggingface.co/hf-inference/models/black-forest-labs/FLUX.1-schnell",
        timeout: int = 90,
    ) -> None:
        if not api_key.strip():
            raise ValueError(
                "Hugging Face Token fehlt. Bitte im Zahnrad (⚙) unter 'KI-Anbieter' eintragen."
            )
        self.api_key = api_key.strip()
        self.endpoint = endpoint.strip()
        self.timeout = timeout

    def generate(self, request: ImageRequest) -> ImageResult:
        resp = requests.post(
            self.endpoint,
            headers={
                "Authorization": f"Bearer {self.api_key}",
                "Content-Type": "application/json",
            },
            json={"inputs": request.prompt},
            timeout=self.timeout,
        )
        resp.raise_for_status()
        content_type = resp.headers.get("Content-Type", "image/jpeg").split(";")[0]
        return ImageResult(
            image_bytes=resp.content,
            mime_type=content_type,
            provider=self.name,
            prompt_used=request.prompt,
        )
