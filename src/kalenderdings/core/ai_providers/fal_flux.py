from __future__ import annotations

import requests

from kalenderdings.core.ai_providers.base import AIImageProvider, ImageRequest, ImageResult


class FalFluxProvider(AIImageProvider):
    name = "fal_flux"

    def __init__(
        self,
        api_key: str,
        endpoint: str = "https://fal.run/fal-ai/flux/schnell",
        timeout: int = 90,
    ) -> None:
        if not api_key.strip():
            raise ValueError("fal.ai API-Key fehlt.")
        self.api_key = api_key.strip()
        self.endpoint = endpoint
        self.timeout = timeout

    def generate(self, request: ImageRequest) -> ImageResult:
        payload: dict[str, object] = {
            "prompt": request.prompt,
            "image_size": {"width": request.width, "height": request.height},
            "num_images": 1,
        }
        if request.seed is not None:
            payload["seed"] = request.seed
        resp = requests.post(
            self.endpoint,
            headers={
                "Authorization": f"Key {self.api_key}",
                "Content-Type": "application/json",
            },
            json=payload,
            timeout=self.timeout,
        )
        resp.raise_for_status()
        data = resp.json()
        image_url = data["images"][0]["url"]
        img_bytes = requests.get(image_url, timeout=self.timeout).content
        return ImageResult(
            image_bytes=img_bytes,
            mime_type="image/jpeg",
            provider=self.name,
            prompt_used=request.prompt,
        )
