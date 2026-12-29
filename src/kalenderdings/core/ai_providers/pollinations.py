from __future__ import annotations

from urllib.parse import quote

import requests

from kalenderdings.core.ai_providers.base import AIImageProvider, ImageRequest, ImageResult


class PollinationsProvider(AIImageProvider):
    """Kostenloser Provider ohne API-Key."""

    name = "pollinations"

    def __init__(
        self,
        base_url: str = "https://image.pollinations.ai/prompt",
        timeout: int = 60,
    ) -> None:
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout

    def generate(self, request: ImageRequest) -> ImageResult:
        encoded = quote(request.prompt, safe="")
        params = [f"width={request.width}", f"height={request.height}", "nologo=true"]
        if request.seed is not None:
            params.append(f"seed={request.seed}")
        url = f"{self.base_url}/{encoded}?{'&'.join(params)}"
        resp = requests.get(url, timeout=self.timeout)
        resp.raise_for_status()
        content_type = resp.headers.get("Content-Type", "image/jpeg").split(";")[0]
        return ImageResult(
            image_bytes=resp.content,
            mime_type=content_type,
            provider=self.name,
            prompt_used=request.prompt,
        )
