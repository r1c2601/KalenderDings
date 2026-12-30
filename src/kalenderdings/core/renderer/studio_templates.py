from __future__ import annotations

from kalenderdings.core.renderer.layer_engine import Layer, LayerDocument, LayerEngine

STUDIO_TEMPLATES: dict[str, str] = {
    "magazine_cover": "Magazin-Cover (Rahmen + Titel-Bauchbinde)",
    "polaroid_wall": "Polaroid-Pinnwand (Holz + Schatten)",
    "minimal_gallery": "Minimal-Galerie (Passepartout + Leinen)",
    "glass_showcase": "Milchglas-Karte (Soft-Bokeh + Glass)",
    "film_strip": "3er-Streifen (Schiefer + Vignette)",
    "banner_title": "Bauchbinde & Titel (Transparente Leiste)",
}


def apply_studio_template(doc: LayerDocument, template_key: str, title_text: str = "MOMENTE 2027") -> None:
    """Wendet eine fertige Studio-Vorlage auf das aktuelle Dokument an (behält vorhandene Fotos)."""
    # Vorhandene dekorative Vorlagen-Ebenen (empty/text) entfernen, Fotos behalten
    photos = [lay for lay in doc.layers if lay.kind == "image"]
    doc.layers = list(photos)

    if template_key == "magazine_cover":
        doc.bg_texture = "slate"
        doc.bg_color = "#131c28"
        doc.bg_image_path = None
        LayerEngine.apply_layout_preset(doc, "hero_left_2_right", border_px=6)
        for p in photos:
            p.frame_style = "solid"
            p.corner_radius = 8
        doc.layers.append(
            Layer(
                name="Deko-Rahmen",
                kind="empty",
                x_rel=0.5,
                y_rel=0.5,
                width_rel=0.95,
                height_rel=0.93,
                frame_style="double",
                border_px=4,
                border_color="#14b8a6",
                fill_alpha=0.0,
            )
        )
        doc.layers.append(
            Layer(
                name="Titel-Bauchbinde",
                kind="empty",
                x_rel=0.5,
                y_rel=0.88,
                width_rel=0.84,
                height_rel=0.13,
                frame_style="glass",
                fill_color="#0f172a",
                fill_alpha=0.55,
                corner_radius=16,
            )
        )
        doc.layers.append(
            Layer(
                name="Magazin-Titel",
                kind="text",
                text=title_text,
                x_rel=0.5,
                y_rel=0.88,
                font_size=56,
                text_color="#f8fafc",
                shadow=True,
            )
        )
    elif template_key == "polaroid_wall":
        doc.bg_texture = "wood"
        doc.bg_color = "#8b6f4e"
        doc.bg_image_path = None
        LayerEngine.apply_layout_preset(doc, "polaroid", border_px=10)
        for idx, p in enumerate(photos, start=1):
            p.polaroid_style = True
            p.frame_style = "polaroid"
            p.shadow = True
            if not p.polaroid_caption:
                p.polaroid_caption = f"Erinnerung #{idx}"
    elif template_key == "minimal_gallery":
        doc.bg_texture = "linen"
        doc.bg_color = "#ece7df"
        doc.bg_image_path = None
        LayerEngine.apply_layout_preset(doc, "grid_2x2", border_px=12)
        for p in photos:
            p.frame_style = "double"
            p.border_color = "#ffffff"
            p.shadow = True
    elif template_key == "glass_showcase":
        doc.bg_texture = "bokeh"
        doc.bg_color = "#102030"
        doc.bg_image_path = None
        LayerEngine.apply_layout_preset(doc, "hero_top_2_bottom", border_px=8)
        for p in photos:
            p.frame_style = "glass"
            p.corner_radius = 18
            p.shadow = True
    elif template_key == "film_strip":
        doc.bg_texture = "slate"
        doc.bg_color = "#111827"
        doc.bg_image_path = None
        LayerEngine.apply_layout_preset(doc, "strip_3_horizontal", border_px=4)
        for p in photos:
            p.frame_style = "solid"
            p.corner_radius = 10
            p.feather_px = 6
    elif template_key == "banner_title":
        doc.bg_texture = "watercolor"
        doc.bg_color = "#243447"
        doc.bg_image_path = None
        if photos:
            LayerEngine.apply_layout_preset(doc, "grid_2x2", border_px=8)
        doc.layers.append(
            Layer(
                name="Bauchbinde",
                kind="empty",
                x_rel=0.5,
                y_rel=0.5,
                width_rel=0.92,
                height_rel=0.18,
                frame_style="glass",
                fill_color="#14b8a6",
                fill_alpha=0.38,
                corner_radius=20,
            )
        )
        doc.layers.append(
            Layer(
                name="Banner-Text",
                kind="text",
                text=title_text,
                x_rel=0.5,
                y_rel=0.5,
                font_size=64,
                text_color="#ffffff",
                shadow=True,
            )
        )
