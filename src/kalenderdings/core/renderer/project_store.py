from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from kalenderdings.core.renderer.layer_engine import Layer, LayerDocument


class StudioProjectStore:
    """Speichert und lädt Ebenen-Projekte pro Monat (oder Deckblatt = Monat 0) als JSON."""

    def __init__(self, projects_dir: Path) -> None:
        self.projects_dir = projects_dir
        self.projects_dir.mkdir(parents=True, exist_ok=True)

    def project_path(self, year: int, month: int, side: str = "front") -> Path:
        suffix = "_back" if side == "back" else ""
        return self.projects_dir / f"studio_{year}_{month:02d}{suffix}.json"

    def save(self, year: int, month: int, doc: LayerDocument, side: str = "front") -> Path:
        path = self.project_path(year, month, side=side)
        payload = self.document_to_dict(doc)
        path.write_text(
            json.dumps(payload, indent=2, ensure_ascii=False) + "\n",
            encoding="utf-8",
        )
        return path

    def delete(self, year: int, month: int, side: str = "front") -> bool:
        path = self.project_path(year, month, side=side)
        if path.exists():
            path.unlink(missing_ok=True)
            return True
        return False

    def load(self, year: int, month: int, side: str = "front") -> LayerDocument | None:
        path = self.project_path(year, month, side=side)
        if not path.exists():
            return None
        try:
            raw = json.loads(path.read_text(encoding="utf-8"))
            return self.document_from_dict(raw)
        except (OSError, json.JSONDecodeError, KeyError, TypeError, ValueError):
            return None

    @staticmethod
    def document_to_dict(doc: LayerDocument) -> dict[str, Any]:
        return {
            "width": doc.width,
            "height": doc.height,
            "bg_color": doc.bg_color,
            "bg_texture": doc.bg_texture,
            "bg_transparent": doc.bg_transparent,
            "bg_image_path": str(doc.bg_image_path) if doc.bg_image_path else None,
            "layers": [StudioProjectStore._layer_to_dict(lay) for lay in doc.layers],
        }

    @staticmethod
    def document_from_dict(data: dict[str, Any]) -> LayerDocument:
        bg_raw = data.get("bg_image_path")
        bg_path = Path(bg_raw) if bg_raw else None
        if bg_path and not bg_path.exists():
            bg_path = None
        doc = LayerDocument(
            width=int(data.get("width", 1600)),
            height=int(data.get("height", 1200)),
            bg_color=str(data.get("bg_color", "#161e2a")),
            bg_texture=str(data.get("bg_texture", "none")),
            bg_transparent=bool(data.get("bg_transparent", False)),
            bg_image_path=bg_path,
        )
        for item in data.get("layers", []):
            if isinstance(item, dict):
                doc.layers.append(StudioProjectStore._layer_from_dict(item))
        return doc

    @staticmethod
    def _layer_to_dict(lay: Layer) -> dict[str, Any]:
        return {
            "id": lay.id,
            "name": lay.name,
            "kind": lay.kind,
            "image_path": str(lay.image_path) if lay.image_path else None,
            "processed_path": str(lay.processed_path) if lay.processed_path else None,
            "mask_path": str(lay.mask_path) if lay.mask_path else None,
            "paint_path": str(lay.paint_path) if lay.paint_path else None,
            "visible": lay.visible,
            "locked": lay.locked,
            "clipped_to_below": lay.clipped_to_below,
            "opacity": lay.opacity,
            "blend_mode": lay.blend_mode,
            "x_rel": lay.x_rel,
            "y_rel": lay.y_rel,
            "width_rel": lay.width_rel,
            "height_rel": lay.height_rel,
            "rotation": lay.rotation,
            "skew_x": lay.skew_x,
            "skew_y": lay.skew_y,
            "crop_box": list(lay.crop_box),
            "crop_focus": lay.crop_focus,
            "border_px": lay.border_px,
            "border_color": lay.border_color,
            "frame_style": lay.frame_style,
            "shape": lay.shape,
            "corner_radius": lay.corner_radius,
            "feather_px": lay.feather_px,
            "fill_color": lay.fill_color,
            "fill_alpha": lay.fill_alpha,
            "shadow": lay.shadow,
            "shadow_opacity": lay.shadow_opacity,
            "shadow_blur": lay.shadow_blur,
            "shadow_dx": lay.shadow_dx,
            "shadow_dy": lay.shadow_dy,
            "shadow_color": lay.shadow_color,
            "polaroid_style": lay.polaroid_style,
            "polaroid_caption": lay.polaroid_caption,
            "flip_h": lay.flip_h,
            "flip_v": lay.flip_v,
            "brightness": lay.brightness,
            "contrast": lay.contrast,
            "saturation": lay.saturation,
            "color_filter": lay.color_filter,
            "stroke_px": lay.stroke_px,
            "stroke_color": lay.stroke_color,
            "glow_px": lay.glow_px,
            "glow_color": lay.glow_color,
            "gradient_overlay": lay.gradient_overlay,
            "gradient_color1": lay.gradient_color1,
            "gradient_color2": lay.gradient_color2,
            "gradient_opacity": lay.gradient_opacity,
            "gradient_angle": lay.gradient_angle,
            "levels_black": lay.levels_black,
            "levels_gamma": lay.levels_gamma,
            "levels_white": lay.levels_white,
            "wb_temp": lay.wb_temp,
            "wb_tint": lay.wb_tint,
            "blur_px": lay.blur_px,
            "sharpen_amount": lay.sharpen_amount,
            "text": lay.text,
            "text_color": lay.text_color,
            "font_size": lay.font_size,
            "font_family": lay.font_family,
            "text_align": lay.text_align,
        }

    @staticmethod
    def _layer_from_dict(d: dict[str, Any]) -> Layer:
        img_p = Path(d["image_path"]) if d.get("image_path") else None
        proc_p = Path(d["processed_path"]) if d.get("processed_path") else None
        if proc_p and not proc_p.exists():
            proc_p = None
        mask_p = Path(d["mask_path"]) if d.get("mask_path") else None
        if mask_p and not mask_p.exists():
            mask_p = None
        paint_p = Path(d["paint_path"]) if d.get("paint_path") else None
        if paint_p and not paint_p.exists():
            paint_p = None
        cb_raw = d.get("crop_box", [0.0, 0.0, 1.0, 1.0])
        cb = (float(cb_raw[0]), float(cb_raw[1]), float(cb_raw[2]), float(cb_raw[3]))
        return Layer(
            id=str(d.get("id", "")) or "layer",
            name=str(d.get("name", "Ebene")),
            kind=str(d.get("kind", "image")),
            image_path=img_p,
            processed_path=proc_p,
            mask_path=mask_p,
            paint_path=paint_p,
            visible=bool(d.get("visible", True)),
            locked=bool(d.get("locked", False)),
            clipped_to_below=bool(d.get("clipped_to_below", False)),
            opacity=float(d.get("opacity", 1.0)),
            blend_mode=str(d.get("blend_mode", "normal")),
            x_rel=float(d.get("x_rel", 0.5)),
            y_rel=float(d.get("y_rel", 0.5)),
            width_rel=float(d.get("width_rel", 0.45)),
            height_rel=float(d["height_rel"]) if d.get("height_rel") is not None else None,
            rotation=float(d.get("rotation", 0.0)),
            skew_x=float(d.get("skew_x", 0.0)),
            skew_y=float(d.get("skew_y", 0.0)),
            crop_box=cb,
            crop_focus=str(d.get("crop_focus", "top")),
            border_px=int(d.get("border_px", 8)),
            border_color=str(d.get("border_color", "#ffffff")),
            frame_style=str(d.get("frame_style", "solid")),
            shape=str(d.get("shape", "rect")),
            corner_radius=int(d.get("corner_radius", 0)),
            feather_px=int(d.get("feather_px", 0)),
            fill_color=str(d.get("fill_color", "#14b8a6")),
            fill_alpha=float(d.get("fill_alpha", 0.25)),
            shadow=bool(d.get("shadow", True)),
            shadow_opacity=float(d.get("shadow_opacity", 0.45)),
            shadow_blur=int(d.get("shadow_blur", 8)),
            shadow_dx=int(d.get("shadow_dx", 8)),
            shadow_dy=int(d.get("shadow_dy", 8)),
            shadow_color=str(d.get("shadow_color", "#000000")),
            polaroid_style=bool(d.get("polaroid_style", False)),
            polaroid_caption=str(d.get("polaroid_caption", "")),
            flip_h=bool(d.get("flip_h", False)),
            flip_v=bool(d.get("flip_v", False)),
            brightness=float(d.get("brightness", 1.0)),
            contrast=float(d.get("contrast", 1.0)),
            saturation=float(d.get("saturation", 1.0)),
            color_filter=str(d.get("color_filter", "none")),
            stroke_px=int(d.get("stroke_px", 0)),
            stroke_color=str(d.get("stroke_color", "#ffffff")),
            glow_px=int(d.get("glow_px", 0)),
            glow_color=str(d.get("glow_color", "#14b8a6")),
            gradient_overlay=bool(d.get("gradient_overlay", False)),
            gradient_color1=str(d.get("gradient_color1", "#14b8a6")),
            gradient_color2=str(d.get("gradient_color2", "#f97316")),
            gradient_opacity=float(d.get("gradient_opacity", 0.45)),
            gradient_angle=float(d.get("gradient_angle", 0.0)),
            levels_black=int(d.get("levels_black", 0)),
            levels_gamma=float(d.get("levels_gamma", 1.0)),
            levels_white=int(d.get("levels_white", 255)),
            wb_temp=int(d.get("wb_temp", 0)),
            wb_tint=int(d.get("wb_tint", 0)),
            blur_px=float(d.get("blur_px", 0.0)),
            sharpen_amount=int(d.get("sharpen_amount", 0)),
            text=str(d.get("text", "")),
            text_color=str(d.get("text_color", "#ffffff")),
            font_size=int(d.get("font_size", 44)),
            font_family=str(d.get("font_family", "")),
            text_align=str(d.get("text_align", "center")),
        )
