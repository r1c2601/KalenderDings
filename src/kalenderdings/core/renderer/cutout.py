from __future__ import annotations

import importlib.util
from collections import deque
from io import BytesIO
from pathlib import Path

import requests
from PIL import Image, ImageChops, ImageFilter

CUTOUT_MODES: dict[str, str] = {
    "magic_wand": "Zauberstab (Offline, nativ)",
    "removebg_api": "remove.bg API (50/Monat frei, Key)",
    "local_rembg": "Lokale KI (rembg – optional)",
}


def is_local_rembg_available() -> bool:
    return importlib.util.find_spec("rembg") is not None


def magic_wand_cutout(
    image_path: Path,
    seed_points_rel: list[tuple[float, float]] | None = None,
    tolerance: int = 36,
    feather_px: int = 2,
    max_work_side: int = 1200,
) -> Image.Image:
    """Entfernt zusammenhängende Hintergrundbereiche offline (Zauberstab + weiche Kante)."""
    with Image.open(image_path) as src:
        orig = src.convert("RGBA")

    w, h = orig.size
    scale = 1.0
    if max(w, h) > max_work_side:
        scale = max_work_side / float(max(w, h))
        work = orig.resize((max(1, int(w * scale)), max(1, int(h * scale))), Image.Resampling.LANCZOS)
    else:
        work = orig.copy()

    ww, wh = work.size
    px = work.load()
    if px is None:
        return orig

    if not seed_points_rel:
        seeds = [(0, 0), (ww - 1, 0), (0, wh - 1), (ww - 1, wh - 1)]
    else:
        seeds = [
            (
                max(0, min(ww - 1, int(rx * (ww - 1)))),
                max(0, min(wh - 1, int(ry * (wh - 1)))),
            )
            for rx, ry in seed_points_rel
        ]

    tol_sq = int(tolerance) * int(tolerance) * 3
    visited = bytearray(ww * wh)
    bg_mask = bytearray(ww * wh)

    for sx, sy in seeds:
        start_idx = sy * ww + sx
        if visited[start_idx]:
            continue
        sr, sg, sb, _ = px[sx, sy]
        q: deque[tuple[int, int]] = deque([(sx, sy)])
        visited[start_idx] = 1
        while q:
            cx, cy = q.popleft()
            idx = cy * ww + cx
            bg_mask[idx] = 1
            for nx, ny in ((cx - 1, cy), (cx + 1, cy), (cx, cy - 1), (cx, cy + 1)):
                if 0 <= nx < ww and 0 <= ny < wh:
                    nidx = ny * ww + nx
                    if not visited[nidx]:
                        nr, ng, nb, _ = px[nx, ny]
                        dist_sq = (nr - sr) ** 2 + (ng - sg) ** 2 + (nb - sb) ** 2
                        if dist_sq <= tol_sq:
                            visited[nidx] = 1
                            q.append((nx, ny))

    alpha_bytes = bytes(0 if b else 255 for b in bg_mask)
    mask_img = Image.frombytes("L", (ww, wh), alpha_bytes)
    if feather_px > 0:
        mask_img = mask_img.filter(ImageFilter.GaussianBlur(radius=float(feather_px)))

    if scale != 1.0:
        mask_img = mask_img.resize((w, h), Image.Resampling.BICUBIC)

    existing_alpha = orig.getchannel("A")
    combined_alpha = ImageChops.darker(existing_alpha, mask_img)
    result = orig.copy()
    result.putalpha(combined_alpha)
    return result


def removebg_api_cutout(image_path: Path, api_key: str, timeout: int = 60) -> Image.Image:
    """Freistellung über remove.bg API (50 Bilder/Monat im Free-Tarif)."""
    if not api_key.strip():
        raise ValueError(
            "remove.bg API-Key fehlt. Bitte im Zahnrad (⚙) unter 'Collage & Freistellen' eintragen."
        )
    with image_path.open("rb") as fh:
        resp = requests.post(
            "https://api.remove.bg/v1.0/removebg",
            files={"image_file": fh},
            data={"size": "auto"},
            headers={"X-Api-Key": api_key.strip()},
            timeout=timeout,
        )
    resp.raise_for_status()
    return Image.open(BytesIO(resp.content)).convert("RGBA")


def local_rembg_cutout(image_path: Path) -> Image.Image:
    """Optionale lokale Offline-KI-Freistellung über rembg (falls installiert/eingebaut)."""
    if not is_local_rembg_available():
        raise RuntimeError(
            "Lokales rembg ist in dieser schlanken EXE nicht eingebaut. "
            "Nutze den nativen Zauberstab, remove.bg API oder baue die EXE mit "
            "'include_local_rembg' aktiviert."
        )
    import rembg  # type: ignore[import-not-found]

    raw = image_path.read_bytes()
    out = rembg.remove(raw)
    return Image.open(BytesIO(out)).convert("RGBA")
