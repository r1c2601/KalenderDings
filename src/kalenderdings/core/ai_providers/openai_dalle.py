from __future__ import annotations

import base64

import requests

from kalenderdings.core.ai_providers.base import AIImageProvider, ImageRequest, ImageResult


class OpenAIDalleProvider(AIImageProvider):
    name = "openai_dalle"

    def __init__(self, api_key: str, model: str = "gpt-image-1", timeout: int = 90) -> None:
        if not api_key.strip():
            raise ValueError("OpenAI API-Key fehlt.")
        self.api_key = api_key.strip()
        self.model = model
        self.timeout = timeout

    def generate(self, request: ImageRequest) -> ImageResult:
        size = "1536x1024" if request.width >= request.height else "1024x1536"
        resp = requests.post(
            "https://api.openai.com/v1/images/generations",
            headers={
                "Authorization": f"Bearer {self.api_key}",
                "Content-Type": "application/json",
            },
            json={
                "model": self.model,
                "prompt": request.prompt,
                "size": size,
            },
            timeout=self.timeout,
        )
        resp.raise_for_status()
        payload = resp.json()
        item = payload["data"][0]
        if "b64_json" in item:
            img_bytes = base64.b64decode(item["b64_json"])
        else:
            img_bytes = requests.get(item["url"], timeout=self.timeout).content
        return ImageResult(
            image_bytes=img_bytes,
            mime_type="image/png",
            provider=self.name,
            prompt_used=request.prompt,
        )
