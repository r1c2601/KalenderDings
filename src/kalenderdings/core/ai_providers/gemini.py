from __future__ import annotations

import base64
from typing import Any

import requests

from kalenderdings.core.ai_providers.base import AIImageProvider, ImageRequest, ImageResult

DEFAULT_GEMINI_IMAGE_MODEL = "imagen-4.0-fast-generate-001"


def _extract_google_error(resp: requests.Response) -> str:
    """Extrahiert eine klare, gekürzte Fehlermeldung ohne API-Key."""
    try:
        data: Any = resp.json()
        if isinstance(data, dict):
            err = data.get("error")
            if isinstance(err, dict):
                msg = str(err.get("message") or "").strip()
                status = str(err.get("status") or "").strip()
                if msg:
                    return f"Google API ({resp.status_code} {status}): {msg}"
    except Exception:
        pass
    return f"Google API Fehler {resp.status_code}: {resp.reason}"


class GeminiImagenProvider(AIImageProvider):
    """Nativer Google Gemini / Imagen Provider über Google AI Studio API-Key (sichere Header-Auth)."""

    name = "gemini"

    def __init__(
        self,
        api_key: str,
        model: str = DEFAULT_GEMINI_IMAGE_MODEL,
        base_url: str = "https://generativelanguage.googleapis.com/v1beta",
        timeout: int = 90,
    ) -> None:
        if not api_key.strip():
            raise ValueError(
                "Google Gemini API-Key fehlt. Bitte im Zahnrad (⚙) unter 'KI-Anbieter' eintragen."
            )
        self.api_key = api_key.strip()
        cleaned_model = model.strip() or DEFAULT_GEMINI_IMAGE_MODEL
        if cleaned_model == "imagen-3.0-generate-002":
            cleaned_model = DEFAULT_GEMINI_IMAGE_MODEL
        self.model = cleaned_model
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout

    def generate(self, request: ImageRequest) -> ImageResult:
        headers = {
            "x-goog-api-key": self.api_key,
            "Content-Type": "application/json",
        }
        if self.model.lower().startswith("gemini"):
            url = f"{self.base_url}/models/{self.model}:generateContent"
            payload: dict[str, Any] = {
                "contents": [{"parts": [{"text": request.prompt}]}],
                "generationConfig": {"responseModalities": ["IMAGE"]},
            }
            resp = requests.post(url, headers=headers, json=payload, timeout=self.timeout)
            if not resp.ok:
                raise RuntimeError(_extract_google_error(resp))
            data = resp.json()
            for cand in data.get("candidates") or []:
                parts = (cand.get("content") or {}).get("parts") or []
                for part in parts:
                    inline = part.get("inlineData") or part.get("inline_data")
                    if isinstance(inline, dict) and inline.get("data"):
                        img_bytes = base64.b64decode(inline["data"])
                        return ImageResult(
                            image_bytes=img_bytes,
                            mime_type=str(inline.get("mimeType") or inline.get("mime_type") or "image/png"),
                            provider=self.name,
                            prompt_used=request.prompt,
                        )
            raise RuntimeError("Google Gemini hat keine Bilddaten zurückgegeben.")

        ratio = "4:3" if request.width >= request.height else "3:4"
        url = f"{self.base_url}/models/{self.model}:predict"
        payload = {
            "instances": [{"prompt": request.prompt}],
            "parameters": {
                "sampleCount": 1,
                "aspectRatio": ratio,
            },
        }
        resp = requests.post(url, headers=headers, json=payload, timeout=self.timeout)
        if not resp.ok:
            raise RuntimeError(_extract_google_error(resp))
        data = resp.json()
        preds = data.get("predictions") or []
        if not preds or "bytesBase64Encoded" not in preds[0]:
            raise RuntimeError("Google Imagen hat keine Bilddaten zurückgegeben.")
        img_bytes = base64.b64decode(preds[0]["bytesBase64Encoded"])
        return ImageResult(
            image_bytes=img_bytes,
            mime_type=preds[0].get("mimeType", "image/png"),
            provider=self.name,
            prompt_used=request.prompt,
        )
