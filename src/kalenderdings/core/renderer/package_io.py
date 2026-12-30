from __future__ import annotations

import copy
import json
import uuid
import zipfile
from io import BytesIO
from pathlib import Path
from typing import Any

from kalenderdings.core.models import CalendarTemplate, CustomEvent
from kalenderdings.core.renderer.layer_engine import LayerDocument, LayerEngine
from kalenderdings.core.renderer.project_store import StudioProjectStore

KDSD_FORMAT_VERSION = 1
KDGD_FORMAT_VERSION = 1


def export_studio_flat(
    doc: LayerDocument,
    output_path: Path,
    target_width: int = 2000,
    target_height: int = 1500,
) -> Path:
    """Exportiert ein Studio-Dokument flach als .png (RGBA), .jpg, .webp oder .pdf."""
    output_path.parent.mkdir(parents=True, exist_ok=True)
    ext = output_path.suffix.lower()
    img = LayerEngine.render_image(doc, target_width=target_width, target_height=target_height, show_checkerboard=False)

    if ext == ".png":
        img.convert("RGBA").save(output_path, format="PNG", optimize=True)
    elif ext == ".webp":
        img.convert("RGBA").save(output_path, format="WEBP", quality=92)
    elif ext == ".pdf":
        img.convert("RGB").save(output_path, format="PDF", resolution=300.0)
    else:
        img.convert("RGB").save(output_path, format="JPEG", quality=95, optimize=True)
    return output_path


def _embed_asset(zf: zipfile.ZipFile, src_path: Path | None, arc_prefix: str, cache: dict[str, str]) -> str | None:
    if src_path is None or not src_path.exists():
        return None
    resolved = str(src_path.resolve())
    if resolved in cache:
        return cache[resolved]
    ext = src_path.suffix.lower() or ".png"
    arc_name = f"layers/{arc_prefix}_{len(cache):03d}{ext}"
    zf.write(src_path, arcname=arc_name)
    cache[resolved] = arc_name
    return arc_name


def save_kdsd(
    doc: LayerDocument,
    output_path: Path,
    preview_size: tuple[int, int] = (1200, 900),
) -> Path:
    """Speichert ein Studio-Einzelmotiv als 100% portablen ZIP-Container (*.kdsd)."""
    output_path.parent.mkdir(parents=True, exist_ok=True)
    payload = copy.deepcopy(StudioProjectStore.document_to_dict(doc))
    payload["format_version"] = KDSD_FORMAT_VERSION
    payload["kind"] = "kdsd"

    asset_cache: dict[str, str] = {}
    with zipfile.ZipFile(output_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        if doc.bg_image_path and doc.bg_image_path.exists():
            payload["bg_image_path"] = _embed_asset(zf, doc.bg_image_path, "bg", asset_cache)
        else:
            payload["bg_image_path"] = None

        for idx, (lay, lay_dict) in enumerate(zip(doc.layers, payload.get("layers", []), strict=False)):
            lay_dict["image_path"] = _embed_asset(zf, lay.image_path, f"l{idx}_img", asset_cache)
            lay_dict["processed_path"] = _embed_asset(zf, lay.processed_path, f"l{idx}_cut", asset_cache)
            lay_dict["mask_path"] = _embed_asset(zf, lay.mask_path, f"l{idx}_mask", asset_cache)
            lay_dict["paint_path"] = _embed_asset(zf, lay.paint_path, f"l{idx}_paint", asset_cache)

        zf.writestr("project.json", json.dumps(payload, indent=2, ensure_ascii=False) + "\n")

        prev_im = LayerEngine.render_image(
            doc, target_width=preview_size[0], target_height=preview_size[1], show_checkerboard=False
        )
        buf = BytesIO()
        prev_im.convert("RGBA").save(buf, format="PNG", optimize=True)
        zf.writestr("preview.png", buf.getvalue())

    return output_path


def load_kdsd(kdsd_path: Path, extract_root: Path) -> tuple[LayerDocument, Path | None]:
    if not kdsd_path.exists():
        raise FileNotFoundError(f"KDSD-Datei nicht gefunden: {kdsd_path}")

    bundle_dir = extract_root / f"kdsd_{uuid.uuid4().hex[:8]}"
    bundle_dir.mkdir(parents=True, exist_ok=True)

    with zipfile.ZipFile(kdsd_path, "r") as zf:
        raw_json = zf.read("project.json").decode("utf-8")
        data: dict[str, Any] = json.loads(raw_json)

        def _extract_rel(rel_name: str | None) -> str | None:
            if not rel_name:
                return None
            if rel_name in zf.namelist():
                dst = bundle_dir / Path(rel_name).name
                dst.write_bytes(zf.read(rel_name))
                return str(dst)
            return rel_name

        data["bg_image_path"] = _extract_rel(data.get("bg_image_path"))
        for lay_d in data.get("layers", []):
            if isinstance(lay_d, dict):
                for key in ("image_path", "processed_path", "mask_path", "paint_path"):
                    lay_d[key] = _extract_rel(lay_d.get(key))

        preview_path: Path | None = None
        if "preview.png" in zf.namelist():
            preview_path = bundle_dir / "preview.png"
            preview_path.write_bytes(zf.read("preview.png"))

    doc = StudioProjectStore.document_from_dict(data)
    return doc, preview_path


def save_kdgd(
    output_path: Path,
    year: int,
    template: CalendarTemplate,
    events: list[CustomEvent],
    month_images: dict[int, Path],
    back_images: dict[int, Path],
    project_store: StudioProjectStore | None = None,
) -> Path:
    output_path.parent.mkdir(parents=True, exist_ok=True)
    pages_meta: dict[str, Any] = {"front": {}, "back": {}, "kdsd_front": {}, "kdsd_back": {}}

    with zipfile.ZipFile(output_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        cal_payload = {
            "format_version": KDGD_FORMAT_VERSION,
            "kind": "kdgd",
            "year": int(year),
            "template": template.to_dict(),
            "pages": pages_meta,
        }
        ev_payload = {"events": [e.to_dict() for e in events]}

        for m, img_p in sorted(month_images.items()):
            if img_p and img_p.exists():
                arc = f"pages/front_{m:02d}{img_p.suffix.lower() or '.png'}"
                zf.write(img_p, arcname=arc)
                pages_meta["front"][str(m)] = arc

        for m, img_p in sorted(back_images.items()):
            if img_p and img_p.exists():
                arc = f"pages/back_{m:02d}{img_p.suffix.lower() or '.png'}"
                zf.write(img_p, arcname=arc)
                pages_meta["back"][str(m)] = arc

        if project_store is not None:
            tmp_dir = output_path.parent / f".tmp_kdgd_{uuid.uuid4().hex[:6]}"
            tmp_dir.mkdir(parents=True, exist_ok=True)
            try:
                for side in ("front", "back"):
                    target_key = "kdsd_back" if side == "back" else "kdsd_front"
                    for m in range(0, 13):
                        doc = project_store.load(year, m, side=side)
                        if doc is not None and doc.layers:
                            tmp_kdsd = tmp_dir / f"{side}_{m:02d}.kdsd"
                            save_kdsd(doc, tmp_kdsd, preview_size=(800, 600))
                            arc = f"pages/{side}_{m:02d}.kdsd"
                            zf.write(tmp_kdsd, arcname=arc)
                            pages_meta[target_key][str(m)] = arc
            finally:
                for p in tmp_dir.glob("*"):
                    p.unlink(missing_ok=True)
                tmp_dir.rmdir()

        zf.writestr("calendar.json", json.dumps(cal_payload, indent=2, ensure_ascii=False) + "\n")
        zf.writestr("events.json", json.dumps(ev_payload, indent=2, ensure_ascii=False) + "\n")

    return output_path


def load_kdgd(
    kdgd_path: Path,
    app_data_dir: Path,
) -> tuple[int, CalendarTemplate, list[CustomEvent], dict[int, Path], dict[int, Path]]:
    if not kdgd_path.exists():
        raise FileNotFoundError(f"KDGD-Datei nicht gefunden: {kdgd_path}")

    bundle_dir = app_data_dir / "images" / f"kdgd_{uuid.uuid4().hex[:8]}"
    bundle_dir.mkdir(parents=True, exist_ok=True)
    project_store = StudioProjectStore(app_data_dir / "projects")

    with zipfile.ZipFile(kdgd_path, "r") as zf:
        cal_data = json.loads(zf.read("calendar.json").decode("utf-8"))
        year = int(cal_data.get("year", 2027))
        template = CalendarTemplate.from_dict(cal_data["template"])

        events: list[CustomEvent] = []
        if "events.json" in zf.namelist():
            ev_data = json.loads(zf.read("events.json").decode("utf-8"))
            events = [CustomEvent.from_dict(item) for item in ev_data.get("events", [])]

        pages_meta = cal_data.get("pages", {})
        month_images: dict[int, Path] = {}
        back_images: dict[int, Path] = {}

        for m_str, arc in (pages_meta.get("front") or {}).items():
            if arc in zf.namelist():
                dst = bundle_dir / Path(arc).name
                dst.write_bytes(zf.read(arc))
                month_images[int(m_str)] = dst

        for m_str, arc in (pages_meta.get("back") or {}).items():
            if arc in zf.namelist():
                dst = bundle_dir / Path(arc).name
                dst.write_bytes(zf.read(arc))
                back_images[int(m_str)] = dst

        for side, meta_key in (("front", "kdsd_front"), ("back", "kdsd_back")):
            for m_str, arc in (pages_meta.get(meta_key) or {}).items():
                if arc in zf.namelist():
                    tmp_kdsd = bundle_dir / Path(arc).name
                    tmp_kdsd.write_bytes(zf.read(arc))
                    doc, _prev = load_kdsd(tmp_kdsd, bundle_dir)
                    project_store.save(year, int(m_str), doc, side=side)

    return year, template, events, month_images, back_images
