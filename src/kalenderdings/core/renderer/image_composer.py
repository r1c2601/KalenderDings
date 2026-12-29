from __future__ import annotations

from io import BytesIO

from PIL import Image, ImageOps


class ImageComposer:
    @staticmethod
    def fit_cover(image_bytes: bytes, target_width: int, target_height: int) -> bytes:
        with Image.open(BytesIO(image_bytes)) as img:
            converted = img.convert("RGB")
            fitted = ImageOps.fit(
                converted,
                (target_width, target_height),
                method=Image.Resampling.LANCZOS,
                centering=(0.5, 0.5),
            )
            buf = BytesIO()
            fitted.save(buf, format="JPEG", quality=95, optimize=True)
            return buf.getvalue()
