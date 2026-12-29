from __future__ import annotations

import base64
from urllib.parse import quote

import requests

from kalenderdings.core.ai_providers.base import AIImageProvider, ImageRequest, ImageResult


class CustomOpenAICompatibleProvider(AIImageProvider):
    """Benutzerdefinierter OpenAI-kompatibler Endpunkt (Cloud oder Lokal/LM Studio/LocalAI)."""

    def __init__(
        self,
        name: str,
        base_url: str,
        model: str,
        api_key: str = "",
        timeout: int = 90,
    ) -> None:
        if not base_url.strip():
            raise ValueError("Endpunkt-URL fehlt.")
        self.name = name
        self.base_url = base_url.strip()
        self.model = model.strip() or "gpt-image-1"
        self.api_key = api_key.strip()
        self.timeout = timeout

    def generate(self, request: ImageRequest) -> ImageResult:
        headers = {"Content-Type": "application/json"}
        if self.api_key:
            headers["Authorization"] = f"Bearer {self.api_key}"
        size = "1024x1024"
        resp = requests.post(
            self.base_url,
            headers=headers,
            json={"model": self.model, "prompt": request.prompt, "size": size},
            timeout=self.timeout,
        )
        resp.raise_for_status()
        item = resp.json()["data"][0]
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


class CustomURLTemplateProvider(AIImageProvider):
    """Benutzerdefinierte URL-Vorlage mit {prompt}, {width}, {height}."""

    def __init__(self, name: str, url_template: str, timeout: int = 60) -> None:
        if not url_template.strip():
            raise ValueError("URL-Vorlage fehlt.")
        self.name = name
        self.url_template = url_template.strip()
        self.timeout = timeout

    def generate(self, request: ImageRequest) -> ImageResult:
        encoded = quote(request.prompt, safe="")
        url = (
            self.url_template.replace("{prompt}", encoded)
            .replace("{width}", str(request.width))
            .replace("{height}", str(request.height))
        )
        resp = requests.get(url, timeout=self.timeout)
        resp.raise_for_status()
        content_type = resp.headers.get("Content-Type", "image/jpeg").split(";")[0]
        return ImageResult(
            image_bytes=resp.content,
            mime_type=content_type,
            provider=self.name,
            prompt_used=request.prompt,
        )
