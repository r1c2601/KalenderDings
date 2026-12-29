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
