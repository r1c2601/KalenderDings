from datetime import date

from kalenderdings.core.calendar_engine import CalendarEngine
from kalenderdings.core.models import CalendarTemplate, CustomEvent, PaperFormat, VacationPeriod
from kalenderdings.core.renderer.pdf_engine import PDFCalendarRenderer
from kalenderdings.core.renderer.vacation_matrix import build_vacation_matrix
from kalenderdings.core.template_manager import TemplateManager
from kalenderdings.core.vacation_provider import VacationProvider


def test_custom_event_formatting_and_matching() -> None:
    with_name = CustomEvent(name="Oma Erna", event_title="Geburtstag", day=14, month=5)
    without_name = CustomEvent(name=None, event_title="TÜV fällig", day=14, month=5)

    assert with_name.format_label() == "Oma Erna – Geburtstag"
    assert with_name.format_label(compact=True) == "Geb.: Oma Erna"
    assert without_name.format_label() == "TÜV fällig"
    assert with_name.matches_date(date(2027, 5, 14)) is True
    assert without_name.matches_date(date(2027, 5, 15)) is False


def test_template_roundtrip_and_sachsen_buss_und_bettag(tmp_path) -> None:
    mgr = TemplateManager(tmp_path)
    tpl = CalendarTemplate(
        name="Werkstatt 2027",
        paper_format=PaperFormat.A2,
        primary_state="SN",
        events_file="familie",
    )
    mgr.save_template(tpl)
    loaded = mgr.load_template("Werkstatt 2027")
    assert loaded.paper_format == PaperFormat.A2
    assert loaded.primary_state == "SN"

    engine = CalendarEngine()
    nov_entries = engine.build_month(2027, 11, loaded)
    buss_days = [e.date for e in nov_entries if e.holiday_name == "Buß- und Bettag"]
    assert buss_days == [date(2027, 11, 17)]


def test_vacation_matrix_40deg_structure() -> None:
    periods = [
        VacationPeriod(
            state="SN",
            name="Sommerferien",
            start=date(2027, 7, 12),
            end=date(2027, 8, 20),
        )
    ]
    matrix = build_vacation_matrix(2027, periods, rotation_deg=40.0)
    assert len(matrix) == 16
    assert matrix["SN"][6].vacation_names == ["Sommerferien"]
    assert matrix["SN"][7].vacation_names == ["Sommerferien"]


def test_full_pdf_render_with_matrix_and_events(tmp_path) -> None:
    tpl = CalendarTemplate(name="Test A3", paper_format=PaperFormat.A3, primary_state="SN")
    events = [
        CustomEvent(name="Oma Erna", event_title="Geburtstag", day=14, month=5),
        CustomEvent(
            name=None, event_title="TÜV fällig", day=20, month=9, year=2027, recurring=False
        ),
    ]
    vacations = VacationProvider(tmp_path / "cache").get_vacations(2027, allow_online=False)
    assert len(vacations) > 10

    engine = CalendarEngine()
    year_data = engine.build_year(
        2027, tpl, custom_events=events, vacations=vacations, compact_events=True
    )
    pdf_path = tmp_path / "kalender_2027_test.pdf"
    PDFCalendarRenderer().render_year_pdf(
        2027, tpl, year_data, pdf_path, vacations=vacations
    )
    assert pdf_path.exists()
    assert pdf_path.stat().st_size > 10_000


def test_collage_engine_all_layouts_and_bg(tmp_path) -> None:
    from PIL import Image

    from kalenderdings.core.renderer.collage_engine import (
        COLLAGE_LAYOUTS,
        CollageConfig,
        CollageEngine,
    )

    sample_paths = []
    colors = [(220, 60, 60), (60, 180, 90), (60, 110, 220), (220, 180, 50), (160, 70, 200), (80, 190, 190)]
    for i, col in enumerate(colors):
        p = tmp_path / f"img_{i}.jpg"
        Image.new("RGB", (400, 300), col).save(p)
        sample_paths.append(p)

    bg_path = tmp_path / "bg.jpg"
    Image.new("RGB", (600, 450), (240, 235, 225)).save(bg_path)

    for layout_key in COLLAGE_LAYOUTS:
        cfg = CollageConfig(
            layout=layout_key,
            width=800,
            height=600,
            bg_image_path=bg_path if layout_key == "polaroid" else None,
            crop_focus="top",
        )
        out = CollageEngine.render(sample_paths, cfg)
        assert len(out) > 2000


def test_v050_textures_cutout_layers_and_registry(tmp_path) -> None:
    from PIL import Image, ImageDraw

    from kalenderdings.core.ai_providers.registry import (
        create_provider_from_config,
        provider_status_label,
    )
    from kalenderdings.core.renderer.cutout import magic_wand_cutout
    from kalenderdings.core.renderer.layer_engine import Layer, LayerDocument, LayerEngine
    from kalenderdings.core.renderer.textures import TEXTURE_PRESETS, generate_texture
    from kalenderdings.core.settings_store import SettingsStore

    # 1. Offline-Texturen
    for key in TEXTURE_PRESETS:
        tex = generate_texture(key, 320, 240, base_color="#161e2a")
        assert tex.size == (320, 240)

    # 2. Nativer Zauberstab-Freisteller (weißer Hintergrund, roter Kreis in der Mitte)
    sample = tmp_path / "circle.png"
    im = Image.new("RGB", (200, 200), (255, 255, 255))
    ImageDraw.Draw(im).ellipse([50, 50, 150, 150], fill=(220, 40, 40))
    im.save(sample)

    cut = magic_wand_cutout(sample, tolerance=30, feather_px=1)
    assert cut.mode == "RGBA"
    assert cut.getpixel((5, 5))[3] == 0  # Ecke transparent
    assert cut.getpixel((100, 100))[3] == 255  # Motiv deckend

    # 3. LayerEngine mit Bild-Ebene, Text-Ebene, Mischmodus, Zuschnitt & Textur
    cut_path = tmp_path / "circle_cut.png"
    cut.save(cut_path)
    doc = LayerDocument(width=800, height=600, bg_color="#161e2a", bg_texture="bokeh")
    doc.layers.append(
        Layer(
            name="Kreis",
            kind="image",
            image_path=sample,
            processed_path=cut_path,
            opacity=0.9,
            blend_mode="normal",
            crop_box=(0.1, 0.1, 0.9, 0.9),
            rotation=5.0,
        )
    )
    doc.layers.append(
        Layer(name="Titel", kind="text", text="Januar 2027", y_rel=0.88, blend_mode="screen")
    )
    LayerEngine.apply_layout_preset(doc, "polaroid")
    jpg = LayerEngine.render_jpeg_bytes(doc, 600, 450)
    assert len(jpg) > 2000

    # 4. SettingsStore + Firefox-Stil KI-Registry inkl. Gemini & Custom-Anbieter
    store = SettingsStore(tmp_path / "settings.json")
    cfg = store.load()
    ids = [p["id"] for p in cfg["ai_providers"]]
    assert "pollinations" in ids
    assert "gemini" in ids
    assert "huggingface" in ids

    gemini_cfg = next(p for p in cfg["ai_providers"] if p["id"] == "gemini")
    assert "Key fehlt" in provider_status_label(gemini_cfg)
    gemini_cfg["api_key"] = "AIza_dummy_test_key"
    prov = create_provider_from_config(gemini_cfg)
    assert prov.name == "gemini"


def test_v060_project_store_and_cover_columns_pdf(tmp_path) -> None:
    from PIL import Image
    import re

    from kalenderdings.core.renderer.layer_engine import Layer, LayerDocument
    from kalenderdings.core.renderer.project_store import StudioProjectStore

    # 1. StudioProjectStore Roundtrip
    img_path = tmp_path / "photo.jpg"
    Image.new("RGB", (300, 200), (40, 120, 180)).save(img_path)

    store = StudioProjectStore(tmp_path / "projects")
    doc = LayerDocument(width=1600, height=1200, bg_color="#101820", bg_texture="wood")
    doc.layers.append(
        Layer(
            name="Foto 1",
            kind="image",
            image_path=img_path,
            x_rel=0.35,
            y_rel=0.45,
            rotation=-6.0,
            crop_box=(0.1, 0.05, 0.9, 0.95),
            polaroid_style=True,
            polaroid_caption="Sommer 2026",
        )
    )
    saved = store.save(2027, 0, doc)
    assert saved.exists()

    reloaded = store.load(2027, 0)
    assert reloaded is not None
    assert reloaded.bg_texture == "wood"
    assert len(reloaded.layers) == 1
    assert reloaded.layers[0].polaroid_caption == "Sommer 2026"
    assert reloaded.layers[0].crop_box == (0.1, 0.05, 0.9, 0.95)

    # 2. 14-Seiten-PDF mit Deckblatt (Seite 1) + 12 Monaten Spaltenkalender + 40°-Ferienmatrix
    tpl = CalendarTemplate(
        name="Familie 2027",
        paper_format=PaperFormat.A3,
        primary_state="SN",
        layout_style="columns",
        include_cover_page=True,
        cover_title="Unser Familienkalender",
        vacation_matrix_back_cover=True,
    )
    vacations = VacationProvider(tmp_path / "cache").get_vacations(2027, allow_online=False)
    year_data = CalendarEngine().build_year(2027, tpl, vacations=vacations, compact_events=True)
    pdf_path = tmp_path / "kalender_14_pages.pdf"
    PDFCalendarRenderer().render_year_pdf(
        2027, tpl, year_data, pdf_path, month_images={0: img_path}, vacations=vacations
    )
    assert pdf_path.exists()
    pdf_bytes = pdf_path.read_bytes()
    pages = re.findall(rb"/Type\s*/Page\b", pdf_bytes)
    assert len(pages) == 14


def test_v080_empty_layer_frames_filters_templates_and_assets(tmp_path) -> None:
    from PIL import Image

    from kalenderdings.core.paths import resource_path
    from kalenderdings.core.renderer.layer_engine import Layer, LayerDocument, LayerEngine
    from kalenderdings.core.renderer.studio_templates import STUDIO_TEMPLATES, apply_studio_template

    # 1. Assets vorhanden
    assert resource_path("assets/kalenderdings.ico").exists()
    assert resource_path("assets/kalenderpiep.png").exists()

    # 2. Foto + Leere Ebene + Frame/Transparenz-Effekte + Farbfilter
    photo = tmp_path / "p1.jpg"
    Image.new("RGB", (400, 300), (80, 140, 200)).save(photo)

    doc = LayerDocument(width=800, height=600, bg_color="#121a24", bg_texture="bokeh")
    doc.layers.append(
        Layer(
            name="Foto",
            kind="image",
            image_path=photo,
            frame_style="glass",
            corner_radius=16,
            feather_px=8,
            brightness=1.1,
            contrast=1.15,
            color_filter="sepia",
            flip_h=True,
        )
    )
    doc.layers.append(
        Layer(
            name="Bauchbinde",
            kind="empty",
            frame_style="double",
            fill_color="#14b8a6",
            fill_alpha=0.3,
            corner_radius=12,
        )
    )
    jpg = LayerEngine.render_jpeg_bytes(doc, 600, 450)
    assert len(jpg) > 2000

    # 3. Alle 6 Studio-Vorlagen rendern sauber
    for key in STUDIO_TEMPLATES:
        tdoc = LayerDocument(width=800, height=600)
        tdoc.layers.append(Layer(name="Foto", kind="image", image_path=photo))
        apply_studio_template(tdoc, key, title_text="TEST 2027")
        out = LayerEngine.render_jpeg_bytes(tdoc, 500, 375)
        assert len(out) > 1500


def test_v081_transparent_bg_checkerboard_png_and_pdf(tmp_path) -> None:
    from io import BytesIO
    from PIL import Image

    from kalenderdings.core.renderer.layer_engine import Layer, LayerDocument, LayerEngine
    from kalenderdings.core.renderer.project_store import StudioProjectStore

    photo = tmp_path / "p1.jpg"
    Image.new("RGB", (200, 200), (20, 180, 160)).save(photo)

    doc = LayerDocument(width=600, height=450, bg_transparent=True, bg_texture="transparent")
    doc.layers.append(Layer(name="Foto", kind="image", image_path=photo, width_rel=0.35))

    # 1. Studio-Vorschau mit Schachbrett (deckend)
    preview = LayerEngine.render_image(doc, 400, 300, show_checkerboard=True)
    assert preview.getpixel((0, 0))[3] == 255
    assert preview.getpixel((0, 0))[:3] != preview.getpixel((16, 0))[:3]  # Schachbrettwechsel

    # 2. Export als echtes transparentes RGBA-PNG
    png_bytes = LayerEngine.render_png_bytes(doc, 400, 300)
    out_im = Image.open(BytesIO(png_bytes))
    assert out_im.mode == "RGBA"
    assert out_im.getpixel((2, 2))[3] == 0  # Ecke echt transparent
    assert out_im.getpixel((200, 150))[3] == 255  # Motiv in der Mitte deckend

    # 3. ProjectStore speichert bg_transparent
    store = StudioProjectStore(tmp_path / "projects")
    store.save(2027, 1, doc)
    reloaded = store.load(2027, 1)
    assert reloaded is not None and reloaded.bg_transparent is True

    # 4. PDF-Export mit transparentem PNG (mask="auto")
    png_path = tmp_path / "trans_collage.png"
    png_path.write_bytes(png_bytes)
    tpl = CalendarTemplate(name="Trans Test", paper_format=PaperFormat.A3, primary_state="SN")
    year_data = CalendarEngine().build_year(2027, tpl)
    pdf_path = tmp_path / "trans_test.pdf"
    PDFCalendarRenderer().render_year_pdf(
        2027, tpl, year_data, pdf_path, month_images={0: png_path, 1: png_path}
    )
    assert pdf_path.exists() and pdf_path.stat().st_size > 10_000


def test_v082_studio_constructor_signatures_match_calls() -> None:
    import ast
    import inspect
    from pathlib import Path

    from kalenderdings.gui.studio.canvas_view import StudioCanvasView
    from kalenderdings.gui.studio.ps_options_bar import PSOptionsBar
    from kalenderdings.gui.studio.ps_right_dock import PSRightDock
    from kalenderdings.gui.studio.ps_toolbar import PSToolbar

    targets = {
        "PSToolbar": PSToolbar,
        "PSOptionsBar": PSOptionsBar,
        "PSRightDock": PSRightDock,
        "StudioCanvasView": StudioCanvasView,
    }

    sw_file = Path(__file__).resolve().parents[1] / "src/kalenderdings/gui/studio/studio_window.py"
    tree = ast.parse(sw_file.read_text(encoding="utf-8"))
    found: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id in targets:
            cls = targets[node.func.id]
            found.add(node.func.id)
            sig = inspect.signature(cls.__init__)
            valid_params = set(sig.parameters.keys()) - {"self"}
            for kw in node.keywords:
                assert kw.arg in valid_params, (
                    f"{node.func.id} erhält unbekanntes Argument '{kw.arg}' (erlaubt: {sorted(valid_params)})"
                )
    assert found == set(targets.keys())


def test_v090_checkerboard_default_back_pages_and_front_matrix(tmp_path) -> None:
    import re
    from PIL import Image

    from kalenderdings.core.models import BACK_PAGE_STYLES, VACATION_MATRIX_POSITIONS
    from kalenderdings.core.renderer.layer_engine import LayerDocument
    from kalenderdings.core.renderer.project_store import StudioProjectStore
    from kalenderdings.core.settings_store import SettingsStore

    # 1. Standard-Textur für neue Studio-Blätter ist ab Start "transparent" (Schachbrett)
    cfg = SettingsStore(tmp_path / "settings.json").load()
    assert cfg["collage"]["default_texture"] == "transparent"

    # 2. ProjectStore trennt Vorder- und Rückseiten-Projekte sauber
    store = StudioProjectStore(tmp_path / "projects")
    front_doc = LayerDocument(bg_transparent=True, bg_texture="transparent")
    back_doc = LayerDocument(bg_transparent=False, bg_texture="wood")
    store.save(2027, 3, front_doc, side="front")
    store.save(2027, 3, back_doc, side="back")
    assert store.load(2027, 3, side="front").bg_transparent is True
    assert store.load(2027, 3, side="back").bg_texture == "wood"

    # 3. Duplex-PDF mit allen 6 Rückseiten-Varianten + 40°-Ferienmatrix vorne nach Deckblatt
    back_img = tmp_path / "back_photo.png"
    Image.new("RGBA", (300, 200), (20, 184, 166, 200)).save(back_img)

    styles_list = list(BACK_PAGE_STYLES.keys())
    month_styles = {str(m): styles_list[(m - 1) % len(styles_list)] for m in range(1, 13)}
    assert "after_cover" in VACATION_MATRIX_POSITIONS

    tpl = CalendarTemplate(
        name="Duplex 2027",
        paper_format=PaperFormat.A3,
        primary_state="SN",
        duplex=True,
        include_cover_page=True,
        vacation_matrix_back_cover=True,
        vacation_matrix_position="after_cover",
        back_page_style="notes_lined",
        month_back_styles=month_styles,
    )
    events = [CustomEvent(name="Oma Erna", event_title="Geburtstag", day=14, month=5)]
    vacations = VacationProvider(tmp_path / "cache").get_vacations(2027, allow_online=False)
    year_data = CalendarEngine().build_year(2027, tpl, custom_events=events, vacations=vacations, compact_events=True)

    pdf_path = tmp_path / "duplex_28_pages.pdf"
    PDFCalendarRenderer().render_year_pdf(
        2027,
        tpl,
        year_data,
        pdf_path,
        vacations=vacations,
        back_images={6: back_img, 12: back_img},
    )
    assert pdf_path.exists()
    pages = re.findall(rb"/Type\s*/Page\b", pdf_path.read_bytes())
    # Duplex: Cover(2) + Matrix-Vorne(2) + 12 Monate(24) = 28 Seiten!
    assert len(pages) == 28


def test_v090_interactive_resize_handles_for_text_frames_and_images() -> None:
    from kalenderdings.core.renderer.layer_engine import Layer
    from kalenderdings.gui.studio.canvas_view import compute_resized_layer_geometry

    txt = Layer(name="Titel", kind="text", text="Hallo 2027", x_rel=0.5, y_rel=0.5, font_size=40)
    compute_resized_layer_geometry(
        txt, handle="se", start_box=(0.3, 0.4, 0.7, 0.6), start_font_size=40, rel_x=0.9, rel_y=0.7
    )
    assert txt.font_size > 55

    frame = Layer(name="Rahmen", kind="empty", x_rel=0.5, y_rel=0.5, width_rel=0.4, height_rel=0.2)
    compute_resized_layer_geometry(
        frame, handle="e", start_box=(0.3, 0.4, 0.7, 0.6), start_font_size=44, rel_x=0.9, rel_y=0.5
    )
    assert abs(frame.width_rel - 0.6) < 0.01
    assert frame.height_rel is not None and abs(frame.height_rel - 0.2) < 0.01


def test_v100_precision_move_masks_brush_fonts_and_kdsd_kdgd(tmp_path) -> None:
    from PIL import Image

    from kalenderdings.core.renderer.brush_engine import (
        apply_stroke_to_mask,
        apply_stroke_to_paint_layer,
        ensure_paint_canvas,
        ensure_white_mask,
        invert_mask,
    )
    from kalenderdings.core.renderer.font_catalog import list_font_names, load_font_by_name
    from kalenderdings.core.renderer.layer_engine import Layer, LayerDocument, LayerEngine
    from kalenderdings.core.renderer.package_io import (
        export_studio_flat,
        load_kdgd,
        load_kdsd,
        save_kdgd,
        save_kdsd,
    )
    from kalenderdings.core.renderer.project_store import StudioProjectStore
    from kalenderdings.gui.studio.canvas_view import compute_precision_move

    # 1. Präzisions-Ziehen (Strg = 1/5 Zeitlupe, Alt = kein Snap)
    nx_norm, _ = compute_precision_move((0.5, 0.5), (0.5, 0.5), (0.6, 0.6), fine_mode=False, disable_snap=False)
    nx_fine, _ = compute_precision_move((0.5, 0.5), (0.5, 0.5), (0.6, 0.6), fine_mode=True, disable_snap=False)
    assert abs((nx_norm - 0.5) - 0.1) < 1e-6
    assert abs((nx_fine - 0.5) - 0.02) < 1e-6
    nx_nosnap, _ = compute_precision_move((0.5, 0.5), (0.5, 0.5), (0.505, 0.5), fine_mode=False, disable_snap=True)
    assert abs(nx_nosnap - 0.505) < 1e-6

    # 2. System-Font-Katalog
    fonts = list_font_names()
    assert len(fonts) >= 1
    assert load_font_by_name(fonts[0], 32) is not None

    # 3. Zerstörungsfreie Ebenenmaske + Pinsel/Radierer + Mal-Ebene
    photo = tmp_path / "motiv.png"
    Image.new("RGBA", (300, 300), (20, 184, 166, 255)).save(photo)

    mask_p = tmp_path / "mask.png"
    ensure_white_mask(mask_p, size=(300, 300))
    apply_stroke_to_mask(mask_p, [(0.5, 0.5)], radius_rel=0.2, hardness=1.0, opacity=1.0, reveal=False)

    paint_p = tmp_path / "paint.png"
    ensure_paint_canvas(paint_p, size=(600, 450))
    apply_stroke_to_paint_layer(paint_p, [(0.2, 0.2), (0.8, 0.2)], color_hex="#f97316", radius_rel=0.05, hardness=0.8, opacity=1.0)

    doc = LayerDocument(width=600, height=450, bg_transparent=True, bg_texture="transparent")
    doc.layers.append(Layer(name="Foto", kind="image", image_path=photo, mask_path=mask_p, width_rel=0.6, height_rel=0.6, shadow=False, border_px=0))
    doc.layers.append(Layer(name="Mal-Ebene 1", kind="paint", paint_path=paint_p, width_rel=1.0, height_rel=1.0, shadow=False, border_px=0))
    doc.layers.append(Layer(name="Titel", kind="text", text="TEST 2027", y_rel=0.88, font_family=fonts[-1], font_size=44))

    rendered = LayerEngine.render_image(doc, 600, 450, show_checkerboard=False)
    assert rendered.getpixel((300, 225))[3] == 0
    assert rendered.getpixel((300, 90))[3] > 200

    invert_mask(mask_p)
    rendered_inv = LayerEngine.render_image(doc, 600, 450, show_checkerboard=False)
    assert rendered_inv.getpixel((300, 225))[3] > 200

    # 4. .kdsd Studio-ZIP-Container + Flach-Exporte
    kdsd_file = tmp_path / "Deckblatt_2027.kdsd"
    save_kdsd(doc, kdsd_file)
    assert kdsd_file.exists()

    for ext in (".png", ".jpg", ".webp", ".pdf"):
        fp = tmp_path / f"flat_export{ext}"
        export_studio_flat(doc, fp, target_width=400, target_height=300)
        assert fp.exists() and fp.stat().st_size > 500

    photo.unlink()
    mask_p.unlink()
    paint_p.unlink()

    reloaded_doc, prev_path = load_kdsd(kdsd_file, tmp_path / "extracted_kdsd")
    assert len(reloaded_doc.layers) == 3
    assert prev_path is not None and prev_path.exists()
    assert reloaded_doc.layers[0].image_path is not None and reloaded_doc.layers[0].image_path.exists()
    assert reloaded_doc.layers[0].mask_path is not None and reloaded_doc.layers[0].mask_path.exists()
    assert reloaded_doc.layers[1].paint_path is not None and reloaded_doc.layers[1].paint_path.exists()

    # 5. .kdgd Gesamt-Kalender-Paket Roundtrip
    app_data_a = tmp_path / "app_a"
    store_a = StudioProjectStore(app_data_a / "projects")
    store_a.save(2027, 0, reloaded_doc, side="front")

    tpl = CalendarTemplate(name="Familie 2027", paper_format=PaperFormat.A3, primary_state="SN", duplex=True)
    events = [CustomEvent(name="Oma Erna", event_title="Geburtstag", day=14, month=5)]
    kdgd_file = tmp_path / "Familienkalender_2027.kdgd"
    save_kdgd(
        output_path=kdgd_file,
        year=2027,
        template=tpl,
        events=events,
        month_images={0: prev_path},
        back_images={1: prev_path},
        project_store=store_a,
    )
    assert kdgd_file.exists()

    app_data_b = tmp_path / "app_b"
    y_out, tpl_out, ev_out, m_out, b_out = load_kdgd(kdgd_file, app_data_b)
    assert y_out == 2027
    assert tpl_out.name == "Familie 2027"
    assert len(ev_out) == 1 and ev_out[0].name == "Oma Erna"
    assert 0 in m_out and m_out[0].exists()
    assert 1 in b_out and b_out[1].exists()
    restored_studio = StudioProjectStore(app_data_b / "projects").load(2027, 0, side="front")
    assert restored_studio is not None and len(restored_studio.layers) == 3


def test_v101_text_not_clipped_alpha_hit_through_frame_and_round_eraser(tmp_path) -> None:
    from PIL import Image

    from kalenderdings.core.renderer.brush_engine import apply_stroke_to_mask, ensure_white_mask
    from kalenderdings.core.renderer.layer_engine import Layer, LayerDocument, LayerEngine

    # 1. Text wird unten NICHT abgeschnitten (unterste Zeile der Text-Karte muss transparentes Padding haben!)
    doc = LayerDocument(width=800, height=600, bg_transparent=True, bg_texture="transparent")
    txt = Layer(name="Titel", kind="text", text="Kalender 2027 gypq", x_rel=0.5, y_rel=0.5, font_size=60, shadow=False)
    doc.layers.append(txt)
    res = LayerEngine._render_single_layer(txt, 800, 600, 1.0)
    assert res is not None
    card, _dx, _dy = res
    alpha = card.getchannel("A")
    # Unterste Pixelzeile muss komplett 0 (freies Padding) sein -> nichts abgeschnitten!
    bottom_row_max = max(alpha.getpixel((x, card.height - 1)) for x in range(card.width))
    assert bottom_row_max == 0

    # 2. Alpha-Hit-Test: Leerer Deko-Rahmen liegt ÜBER dem Text, Klick in der Mitte greift DURCH auf den Text!
    frame = Layer(
        name="Deko-Rahmen",
        kind="empty",
        x_rel=0.5,
        y_rel=0.5,
        width_rel=0.95,
        height_rel=0.93,
        frame_style="double",
        border_px=4,
        fill_alpha=0.0,
    )
    doc.layers.append(frame)  # liegt ÜBER dem Text!
    hit_idx = LayerEngine.hit_test_layers(doc, 0.5, 0.5, target_width=800, target_height=600)
    assert hit_idx == 0  # trifft den Text (Index 0), NICHT den transparenten Innenraum des Rahmens!

    # 3. Präziser Radierer auf schmalem Textfeld: 20px-Radierer löscht NICHT das ganze Wort!
    mask_p = tmp_path / "txt_mask.png"
    ensure_white_mask(mask_p, size=(1024, 1024))
    bx0, by0, bx1, by1 = LayerEngine.get_layer_rect_rel(doc, txt, 800, 600)
    bw = bx1 - bx0
    bh = by1 - by0
    diam_x_rel = 20.0 / (bw * 800.0)
    diam_y_rel = 20.0 / (bh * 600.0)
    # Nur ganz links (x=0.1) radieren -> rechts (x=0.85) muss vollständig erhalten (255) bleiben!
    apply_stroke_to_mask(mask_p, [(0.1, 0.5)], hardness=1.0, opacity=1.0, reveal=False, diam_x_rel=diam_x_rel, diam_y_rel=diam_y_rel)
    with Image.open(mask_p) as m_im:
        assert m_im.getpixel((int(0.1 * 1024), 512)) == 0
        assert m_im.getpixel((int(0.85 * 1024), 512)) == 255


def test_v110_gemini_header_selection_clone_styles_and_ai_bg_layer(tmp_path) -> None:
    from PIL import Image

    from kalenderdings.core.ai_providers.gemini import DEFAULT_GEMINI_IMAGE_MODEL, GeminiImagenProvider
    from kalenderdings.core.renderer.brush_engine import apply_clone_stamp_stroke, ensure_white_mask
    from kalenderdings.core.renderer.layer_engine import Layer, LayerDocument, LayerEngine
    from kalenderdings.core.renderer.project_store import StudioProjectStore
    from kalenderdings.core.renderer.selection_engine import SelectionShape, apply_selection_to_mask
    from kalenderdings.core.settings_store import SettingsStore

    st = SettingsStore(tmp_path / "settings.json")
    cfg = st.load()
    assert cfg["default_provider"] == "pollinations"
    gem = next(p for p in cfg["ai_providers"] if p["id"] == "gemini")
    assert gem["model"] == DEFAULT_GEMINI_IMAGE_MODEL
    prov = GeminiImagenProvider(api_key="test-key", model="imagen-3.0-generate-002")
    assert prov.model == DEFAULT_GEMINI_IMAGE_MODEL

    mask_p = tmp_path / "sel_mask.png"
    ensure_white_mask(mask_p, size=(512, 512))
    sel = SelectionShape(kind="ellipse", box=(0.25, 0.25, 0.75, 0.75), feather_px=2)
    apply_selection_to_mask(mask_p, sel, layer_box_rel=(0.0, 0.0, 1.0, 1.0), mode="keep_inside", doc_width=800)
    with Image.open(mask_p) as m_im:
        assert m_im.getpixel((256, 256)) > 240
        assert m_im.getpixel((10, 10)) == 0

    clone_img = tmp_path / "clone.png"
    im = Image.new("RGBA", (200, 200), (0, 0, 255, 255))
    for x in range(100):
        for y in range(200):
            im.putpixel((x, y), (255, 0, 0, 255))
    im.save(clone_img)
    apply_clone_stamp_stroke(
        clone_img,
        points_rel=[(0.75, 0.5)],
        offset_rel=(-0.5, 0.0),
        hardness=1.0,
        opacity=1.0,
        diam_x_rel=0.2,
        diam_y_rel=0.2,
    )
    with Image.open(clone_img) as out_c:
        r, _g, b, _a = out_c.getpixel((150, 100))
        assert r > 200 and b < 50

    doc = LayerDocument(width=600, height=450, bg_transparent=True, bg_texture="transparent")
    styled_txt = Layer(
        name="Titel",
        kind="text",
        text="STIL 2027",
        font_size=50,
        stroke_px=4,
        stroke_color="#f97316",
        glow_px=8,
        glow_color="#14b8a6",
        gradient_overlay=True,
        gradient_color1="#ffffff",
        gradient_color2="#14b8a6",
        gradient_opacity=0.6,
    )
    doc.layers.append(styled_txt)
    rendered = LayerEngine.render_image(doc, 600, 450, show_checkerboard=False)
    assert rendered.size == (600, 450)
    store = StudioProjectStore(tmp_path / "projects")
    store.save(2027, 1, doc)
    loaded = store.load(2027, 1)
    assert loaded is not None
    assert loaded.layers[0].stroke_px == 4
    assert loaded.layers[0].glow_px == 8
    assert loaded.layers[0].gradient_overlay is True


def test_v111_zoom_rotate_handle_skew_and_page_bg_carryover(tmp_path) -> None:
    from PIL import Image

    from kalenderdings.core.renderer.layer_engine import Layer, LayerDocument, LayerEngine
    from kalenderdings.core.renderer.project_store import StudioProjectStore
    from kalenderdings.gui.studio.canvas_view import compute_rotated_angle
    from kalenderdings.gui.studio.studio_window import attach_page_background_layer

    assert abs(compute_rotated_angle((100.0, 100.0), (100.0, 20.0), snap_15=False) - 0.0) < 0.2
    assert abs(compute_rotated_angle((100.0, 100.0), (180.0, 100.0), snap_15=False) - (-90.0)) < 0.2
    snapped = compute_rotated_angle((100.0, 100.0), (120.0, 25.0), snap_15=True)
    assert abs(snapped % 15.0) < 1e-6

    doc = LayerDocument(width=600, height=450, bg_transparent=True, bg_texture="transparent")
    txt = Layer(name="Titel", kind="text", text="SCHRAEG 2027", font_size=48, skew_x=22.0, skew_y=-8.0)
    doc.layers.append(txt)
    rendered = LayerEngine.render_image(doc, 600, 450, show_checkerboard=False)
    assert rendered.size == (600, 450)

    store = StudioProjectStore(tmp_path / "projects")
    store.save(2027, 2, doc)
    loaded = store.load(2027, 2)
    assert loaded is not None
    assert abs(loaded.layers[0].skew_x - 22.0) < 0.01
    assert abs(loaded.layers[0].skew_y - (-8.0)) < 0.01

    bg_a = tmp_path / "ai_bg_1.png"
    bg_b = tmp_path / "ai_bg_2.png"
    Image.new("RGB", (400, 300), (20, 80, 120)).save(bg_a)
    Image.new("RGB", (400, 300), (160, 60, 40)).save(bg_b)

    attach_page_background_layer(doc, bg_a, lock=True)
    assert doc.layers[0].name == "Seiten-Hintergrund"
    assert doc.layers[0].locked is True
    assert doc.layers[1].name == "Titel"

    attach_page_background_layer(doc, bg_b, lock=True)
    assert len(doc.layers) == 2
    assert doc.layers[0].image_path == bg_b


def test_v112_dynamic_canvas_aspect_proportional_resize_ellipse_and_shortcuts(tmp_path) -> None:
    from kalenderdings.core.renderer.layer_engine import (
        Layer,
        LayerDocument,
        LayerEngine,
        compute_page_canvas_size,
    )
    from kalenderdings.core.renderer.project_store import StudioProjectStore
    from kalenderdings.gui.studio.canvas_view import compute_resized_layer_geometry
    from kalenderdings.gui.studio.studio_dialogs import CANVAS_PRESETS, SHORTCUT_GROUPS

    bw, bh = compute_page_canvas_size(orientation="portrait", month=0, side="back", max_side=1600)
    assert bh == 1600 and bw < bh
    lw, lh = compute_page_canvas_size(orientation="landscape", month=0, side="back", max_side=1600)
    assert lw == 1600 and lh < lw
    cw, ch = compute_page_canvas_size(orientation="portrait", month=3, side="front", layout_style="columns", max_side=1600)
    assert cw == 1600 and ch < 900

    doc = LayerDocument(width=bw, height=bh, bg_transparent=True, bg_texture="transparent")
    pw, ph = doc.scaled_size(800)
    assert ph == 800 and pw < ph

    box = (0.3, 0.3, 0.7, 0.5)
    lay_prop = Layer(name="Form", kind="empty", width_rel=0.4, height_rel=0.2)
    compute_resized_layer_geometry(lay_prop, "se", box, 44, rel_x=0.9, rel_y=0.52, keep_aspect=True)
    assert lay_prop.height_rel is not None
    assert abs((lay_prop.width_rel / lay_prop.height_rel) - 2.0) < 0.05

    lay_free = Layer(name="Form", kind="empty", width_rel=0.4, height_rel=0.2)
    compute_resized_layer_geometry(lay_free, "se", box, 44, rel_x=0.9, rel_y=0.52, keep_aspect=False)
    assert lay_free.height_rel is not None
    assert abs(lay_free.width_rel - 0.6) < 0.02 and abs(lay_free.height_rel - 0.22) < 0.02

    ell = Layer(name="Ellipse 1", kind="empty", shape="ellipse", width_rel=0.5, height_rel=0.5, fill_alpha=0.8)
    doc.layers.append(ell)
    im = LayerEngine.render_image(doc, pw, ph, show_checkerboard=False)
    assert im.size == (pw, ph)
    assert im.getpixel((pw // 2, ph // 2))[3] > 100
    assert im.getpixel((2, 2))[3] == 0

    store = StudioProjectStore(tmp_path / "projects")
    store.save(2027, 4, doc)
    loaded = store.load(2027, 4)
    assert loaded is not None and loaded.layers[0].shape == "ellipse"
    assert len(SHORTCUT_GROUPS) >= 3 and len(CANVAS_PRESETS) >= 5


def test_v113_precision_eraser_on_rotated_layer_and_project_delete(tmp_path) -> None:
    from PIL import Image

    from kalenderdings.core.renderer.brush_engine import apply_stroke_to_mask, ensure_white_mask
    from kalenderdings.core.renderer.layer_engine import Layer, LayerDocument, LayerEngine
    from kalenderdings.core.renderer.project_store import StudioProjectStore

    # 1. Gedrehte (45°) Bild-Ebene mit Schatten: Klick auf einen konkreten Punkt im Canvas muss EXAKT dort radieren!
    photo = tmp_path / "sq.png"
    Image.new("RGBA", (400, 400), (20, 184, 166, 255)).save(photo)

    doc = LayerDocument(width=1000, height=1000, bg_transparent=True, bg_texture="transparent")
    mask_p = tmp_path / "rot_mask.png"
    ensure_white_mask(mask_p, size=(800, 800))

    lay = Layer(
        name="Gedreht",
        kind="image",
        image_path=photo,
        mask_path=mask_p,
        x_rel=0.5,
        y_rel=0.5,
        width_rel=0.4,
        height_rel=0.4,
        rotation=45.0,
        shadow=True,
        border_px=0,
    )
    doc.layers.append(lay)

    # Zielpunkt rechts oberhalb der Mitte: (0.60, 0.40) im Canvas -> liegt auf der gedrehten Karte!
    target_pt = (0.60, 0.40)
    local_pts, mw, mh = LayerEngine.map_canvas_points_to_layer_local(doc, lay, [target_pt])
    size_px = 36
    apply_stroke_to_mask(
        mask_p,
        local_pts,
        hardness=0.85,
        opacity=1.0,
        reveal=False,
        diam_x_rel=size_px / mw,
        diam_y_rel=size_px / mh,
    )

    rendered = LayerEngine.render_image(doc, 1000, 1000, show_checkerboard=False)
    # Exakt am radierten Punkt (600, 400) muss der Alpha-Wert nahezu 0 sein!
    assert rendered.getpixel((600, 400))[3] < 20
    # Am gegenüberliegenden unberührten Punkt (400, 600) muss die Ebene voll deckend bleiben!
    assert rendered.getpixel((400, 600))[3] > 240
    # Nur 45px neben dem 36px-Radierpunkt (645, 400) darf NICHT wegradiert worden sein (kein Überstrahlen!)
    assert rendered.getpixel((645, 400))[3] > 200

    # 2. StudioProjectStore.delete() entfernt gespeicherte Projekte sauber
    store = StudioProjectStore(tmp_path / "projects")
    store.save(2027, 0, doc, side="back")
    assert store.load(2027, 0, side="back") is not None
    assert store.delete(2027, 0, side="back") is True
    assert store.load(2027, 0, side="back") is None


def test_v120_alpha_shadow_gradient_angle_filter_lab_and_video_helper(tmp_path) -> None:
    from PIL import Image, ImageDraw

    from kalenderdings.core.renderer.filter_lab import apply_levels_and_wb
    from kalenderdings.core.renderer.layer_engine import Layer, LayerDocument, LayerEngine
    from kalenderdings.core.renderer.project_store import StudioProjectStore
    from kalenderdings.core.renderer.video_frame import find_ffmpeg_binary

    # 1. Freigestellter roter Kreis (RGBA mit transparenten Ecken) + echter Alpha-Schlagschatten (dx=18, dy=18)
    cutout_png = tmp_path / "cutout_circle.png"
    im = Image.new("RGBA", (200, 200), (0, 0, 0, 0))
    ImageDraw.Draw(im).ellipse([40, 40, 160, 160], fill=(220, 40, 40, 255))
    im.save(cutout_png)

    doc = LayerDocument(width=600, height=600, bg_transparent=True, bg_texture="transparent")
    lay = Layer(
        name="Freigestellt",
        kind="image",
        image_path=cutout_png,
        x_rel=0.5,
        y_rel=0.5,
        width_rel=0.4,
        height_rel=0.4,
        shadow=True,
        shadow_dx=22,
        shadow_dy=22,
        shadow_blur=4,
        shadow_opacity=0.8,
        shadow_color="#000000",
        gradient_overlay=True,
        gradient_angle=90.0,
        gradient_color1="#14b8a6",
        gradient_color2="#f97316",
        gradient_opacity=0.5,
        levels_black=15,
        levels_gamma=1.3,
        levels_white=245,
        wb_temp=25,
        wb_tint=-10,
        blur_px=1.0,
        sharpen_amount=80,
    )
    doc.layers.append(lay)
    rendered = LayerEngine.render_image(doc, 600, 600, show_checkerboard=False)
    assert rendered.size == (600, 600)
    # Ecke des Bildes bleibt transparent (kein eckiger Kasten-Schatten!)
    assert rendered.getpixel((5, 5))[3] == 0
    # Rechts unten versetzt hinter dem Kreis muss Schatten-Alpha sichtbar sein!
    # Kreis-Radius ~72px um (300,300), Schatten-Zentrum bei (322,322) -> (375, 375) liegt im Schatten!
    assert rendered.getpixel((372, 372))[3] > 20

    # 2. Filter-Labor direkt prüfen (Warm-Weißabgleich erhöht Rot relativ zu Blau)
    neutral = Image.new("RGBA", (60, 60), (128, 128, 128, 255))
    warm = apply_levels_and_wb(neutral, wb_temp=60, levels_gamma=1.2)
    wr, wg, wb, wa = warm.getpixel((30, 30))
    assert wr > wb and wa == 255

    # 3. ProjectStore Roundtrip für alle neuen v1.2.0 Felder
    store = StudioProjectStore(tmp_path / "projects")
    store.save(2027, 5, doc)
    loaded = store.load(2027, 5)
    assert loaded is not None
    l0 = loaded.layers[0]
    assert l0.shadow_dx == 22 and l0.shadow_dy == 22 and l0.shadow_color == "#000000"
    assert abs(l0.gradient_angle - 90.0) < 0.01
    assert l0.levels_black == 15 and abs(l0.levels_gamma - 1.3) < 0.01 and l0.levels_white == 245
    assert l0.wb_temp == 25 and l0.wb_tint == -10 and abs(l0.blur_px - 1.0) < 0.01 and l0.sharpen_amount == 80

    # 4. Video-Helper läuft ohne Absturz (egal ob ffmpeg auf dem Test-System installiert ist)
    _ = find_ffmpeg_binary()


def test_v121_unclipped_banner_background_and_toolbar_a_symbol(tmp_path) -> None:
    from PIL import Image

    from kalenderdings.core.renderer.layer_engine import LayerDocument
    from kalenderdings.gui.studio.studio_window import attach_page_background_layer

    # Breites Banner (1200x400 = 3:1) auf fast quadratischem Hochkant-Deckblatt (1600x1437)
    banner = tmp_path / "wide_banner.png"
    Image.new("RGB", (1200, 400), (40, 50, 60)).save(banner)
    doc = LayerDocument(width=1600, height=1437, bg_transparent=True, bg_texture="transparent")
    lay = attach_page_background_layer(doc, banner, lock=True)
    # Muss volle Breite behalten und height_rel=None (unbeschnitten!), statt 1.0x1.0 zu erzwingen
    assert lay.width_rel == 1.0
    assert lay.height_rel is None

    # Passendes Hochkant-Bild (1000x1414) auf Hochkant-Rückseite (1131x1600) -> füllt 100%x100%
    portrait_bg = tmp_path / "portrait_bg.png"
    Image.new("RGB", (1000, 1414), (20, 90, 110)).save(portrait_bg)
    doc_back = LayerDocument(width=1131, height=1600, bg_transparent=True, bg_texture="transparent")
    lay_back = attach_page_background_layer(doc_back, portrait_bg, lock=True)
    assert lay_back.width_rel == 1.0 and lay_back.height_rel == 1.0


def test_v130_fill_gradient_invert_clip_merge_palette_dpi_ics(tmp_path) -> None:
    from PIL import Image, ImageDraw

    from kalenderdings.core.ics_importer import parse_ics_events
    from kalenderdings.core.renderer.dpi_checker import evaluate_print_dpi
    from kalenderdings.core.renderer.fill_engine import (
        apply_fill_to_paint_layer,
        apply_gradient_to_paint_layer,
    )
    from kalenderdings.core.renderer.layer_engine import Layer, LayerDocument, LayerEngine
    from kalenderdings.core.renderer.palette_extractor import extract_dominant_colors
    from kalenderdings.core.renderer.selection_engine import SelectionShape, apply_selection_to_mask

    # 1. Auswahl umkehren (Button-Workflow: Kreis aufziehen -> invertieren -> Entf lässt Kreis stehen!)
    mask_p = tmp_path / "btn_mask.png"
    sel = SelectionShape(kind="ellipse", box=(0.25, 0.25, 0.75, 0.75), inverted=True)
    apply_selection_to_mask(mask_p, sel, layer_box_rel=(0.0, 0.0, 1.0, 1.0), mode="hide_inside", doc_width=800)
    with Image.open(mask_p) as m_im:
        assert m_im.getpixel((512, 512)) > 240  # Mitte (Button) bleibt sichtbar!
        assert m_im.getpixel((10, 10)) == 0      # Außenbereich wurde ausgeblendet!

    # 2. Verlaufswerkzeug (Linear & Radial) + Fülleimer respektieren aktive Auswahl
    grad_p = tmp_path / "grad.png"
    sel_circle = SelectionShape(kind="ellipse", box=(0.2, 0.2, 0.8, 0.8), inverted=False)
    apply_gradient_to_paint_layer(
        grad_p,
        start_rel=(0.5, 0.5),
        end_rel=(0.8, 0.5),
        color1_hex="#14b8a6",
        color2_hex="#f97316",
        mode="radial",
        canvas_size=(400, 400),
        selection=sel_circle,
    )
    with Image.open(grad_p) as g_im:
        assert g_im.getpixel((200, 200))[3] > 200  # Zentrum gefüllt
        assert g_im.getpixel((10, 10))[3] == 0      # außerhalb der Kreisauswahl leer

    fill_p = tmp_path / "fill.png"
    apply_fill_to_paint_layer(fill_p, "#ff0000", canvas_size=(200, 200), selection=sel_circle)
    with Image.open(fill_p) as f_im:
        assert f_im.getpixel((100, 100))[0] > 240
        assert f_im.getpixel((5, 5))[3] == 0

    # 3. Schnittmaske (Clipping Mask): Rotes Foto geclippt auf runde Ellipse darunter -> Ecken bleiben transparent!
    red_photo = tmp_path / "red.png"
    Image.new("RGBA", (300, 300), (220, 30, 30, 255)).save(red_photo)
    doc = LayerDocument(width=400, height=400, bg_transparent=True, bg_texture="transparent")
    doc.layers.append(
        Layer(name="Kreis", kind="empty", shape="ellipse", width_rel=0.6, height_rel=0.6, fill_alpha=1.0, shadow=False)
    )
    doc.layers.append(
        Layer(
            name="Foto",
            kind="image",
            image_path=red_photo,
            width_rel=1.0,
            height_rel=1.0,
            clipped_to_below=True,
            shadow=False,
            border_px=0,
        )
    )
    # Mehrzeiliger Text
    doc.layers.append(Layer(name="Spruch", kind="text", text="Zeile 1\nZeile 2", text_align="left", font_size=32))
    out = LayerEngine.render_image(doc, 400, 400, show_checkerboard=False)
    assert out.getpixel((200, 200))[0] > 200  # Mitte rot vom geclippten Foto
    assert out.getpixel((5, 5))[3] == 0        # Ecke transparent dank Schnittmaske!

    # 4. Auto-Farbpalette liefert bis zu 5 Hex-Farben
    pal_im = Image.new("RGB", (100, 100), (20, 184, 166))
    ImageDraw.Draw(pal_im).rectangle([0, 0, 50, 100], fill=(249, 115, 22))
    colors = extract_dominant_colors(pal_im, count=5)
    assert len(colors) >= 2 and all(c.startswith("#") and len(c) == 7 for c in colors)

    # 5. Druck-Ampel (DPI-Check A4–A0)
    big_img = tmp_path / "big.jpg"
    small_img = tmp_path / "small.jpg"
    Image.new("RGB", (3200, 2400), (50, 80, 120)).save(big_img)
    Image.new("RGB", (400, 300), (50, 80, 120)).save(small_img)
    assert evaluate_print_dpi(big_img, paper_format="A3").level == "green"
    assert evaluate_print_dpi(small_img, paper_format="A0").level == "red"

    # 6. .ics Terminimport
    ics_file = tmp_path / "termine.ics"
    ics_file.write_text(
        "BEGIN:VCALENDAR\n"
        "BEGIN:VEVENT\n"
        "DTSTART;VALUE=DATE:20270514\n"
        "SUMMARY:Oma Erna - Geburtstag\n"
        "RRULE:FREQ=YEARLY\n"
        "END:VEVENT\n"
        "BEGIN:VEVENT\n"
        "DTSTART:20270920T090000Z\n"
        "SUMMARY:TÜV Termin\n"
        "END:VEVENT\n"
        "END:VCALENDAR\n",
        encoding="utf-8",
    )
    imported = parse_ics_events(ics_file)
    assert len(imported) == 2
    assert imported[0].name == "Oma Erna" and imported[0].recurring is True
    assert imported[1].event_title == "TÜV Termin" and imported[1].month == 9 and imported[1].day == 20


def test_v131_gradient_release_handler_and_cover_ai_aspect_match(tmp_path) -> None:
    import inspect
    from PIL import Image

    from kalenderdings.core.renderer.layer_engine import LayerDocument, compute_page_canvas_size
    from kalenderdings.gui.studio.canvas_view import StudioCanvasView
    from kalenderdings.gui.studio.studio_window import attach_page_background_layer

    # 1. Sicherstellen, dass on_gradient_draw wirklich in _on_release aufgerufen wird (nicht tot in _on_drag!)
    rel_src = inspect.getsource(StudioCanvasView._on_release)
    assert "on_gradient_draw" in rel_src
    drag_src = inspect.getsource(StudioCanvasView._on_drag)
    assert "on_gradient_draw" not in drag_src

    # 2. Deckblatt-KI-Bild mit compute_page_canvas_size(max_side=1280) passt 100% randlos ins Studio-Deckblatt (max_side=1600)!
    ai_w, ai_h = compute_page_canvas_size(orientation="portrait", month=0, side="front", layout_style="grid", max_side=1280)
    st_w, st_h = compute_page_canvas_size(orientation="portrait", month=0, side="front", layout_style="grid", max_side=1600)
    ai_img = tmp_path / "cover_ai.jpg"
    Image.new("RGB", (ai_w, ai_h), (30, 120, 80)).save(ai_img)
    doc = LayerDocument(width=st_w, height=st_h, bg_transparent=True, bg_texture="transparent")
    lay = attach_page_background_layer(doc, ai_img, lock=True)
    assert lay.width_rel == 1.0 and lay.height_rel == 1.0
