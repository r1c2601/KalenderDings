from __future__ import annotations

import json
from pathlib import Path
from typing import Iterable

from kalenderdings.core.models import CalendarTemplate, DayEntry, Orientation, PaperFormat

MM_TO_PT = 72.0 / 25.4


class PDFCalendarRenderer:
    """Erzeugt druckfertige PDFs mit Beschnittzugabe (optional mit reportlab)."""

    def __init__(self, formats_path: Path | None = None) -> None:
        if formats_path is None:
            formats_path = Path(__file__).resolve().parents[2] / "config" / "paper_formats.json"
        self.formats = json.loads(formats_path.read_text(encoding="utf-8"))

    def page_size_pt(self, template: CalendarTemplate) -> tuple[float, float]:
        spec = self.formats[template.paper_format.value]
        w_mm = float(spec["width_mm"]) + 2.0 * template.bleed_mm
        h_mm = float(spec["height_mm"]) + 2.0 * template.bleed_mm
        if template.orientation == Orientation.LANDSCAPE:
            w_mm, h_mm = h_mm, w_mm
        return (w_mm * MM_TO_PT, h_mm * MM_TO_PT)

    def render_year_pdf(
        self,
        year: int,
        template: CalendarTemplate,
        months_data: dict[int, list[DayEntry]],
        output_path: Path,
        month_images: dict[int, Path] | None = None,
    ) -> Path:
        try:
            from reportlab.pdfgen import canvas
        except ImportError as exc:
            raise RuntimeError(
                "reportlab ist nicht installiert. Bitte mit `pip install -e .[pdf]` nachinstallieren."
            ) from exc

        output_path.parent.mkdir(parents=True, exist_ok=True)
        width_pt, height_pt = self.page_size_pt(template)
        bleed_pt = template.bleed_mm * MM_TO_PT

        c = canvas.Canvas(str(output_path), pagesize=(width_pt, height_pt))
        month_names = (
            "",
            "Januar",
            "Februar",
            "März",
            "April",
            "Mai",
            "Juni",
            "Juli",
            "August",
            "September",
            "Oktober",
            "November",
            "Dezember",
        )

        for month in range(1, 13):
            entries = months_data.get(month, [])
            self._draw_month_page(
                c=c,
                year=year,
                month=month,
                title=f"{month_names[month]} {year}",
                entries=entries,
                width_pt=width_pt,
                height_pt=height_pt,
                bleed_pt=bleed_pt,
                image_path=(month_images or {}).get(month),
            )
            c.showPage()

        if template.vacation_matrix_back_cover:
            self._draw_back_cover_matrix_hint(
                c=c,
                year=year,
                rotation_deg=template.vacation_matrix_rotation_deg,
                width_pt=width_pt,
                height_pt=height_pt,
                bleed_pt=bleed_pt,
            )
            c.showPage()

        c.save()
        return output_path

    def _draw_month_page(
        self,
        c,
        year: int,
        month: int,
        title: str,
        entries: Iterable[DayEntry],
        width_pt: float,
        height_pt: float,
        bleed_pt: float,
        image_path: Path | None,
    ) -> None:
        margin = bleed_pt + 24.0
        if image_path and image_path.exists():
            img_h = height_pt * 0.42
            c.drawImage(
                str(image_path),
                margin,
                height_pt - margin - img_h,
                width=width_pt - 2 * margin,
                height=img_h,
                preserveAspectRatio=True,
                anchor="c",
            )
        c.setFont("Helvetica-Bold", 24)
        c.drawString(margin, height_pt * 0.48, title)

        y = height_pt * 0.44
        c.setFont("Helvetica", 9)
        for entry in entries:
            if y < margin + 12:
                break
            line = f"{entry.date.strftime('%d.%m.')} ({entry.weekday_short}) KW{entry.iso_week}"
            if entry.holiday_name:
                line += f" | Feiertag: {entry.holiday_name}"
            if entry.custom_events:
                line += f" | {', '.join(entry.custom_events)}"
            c.drawString(margin, y, line)
            y -= 11.5

    def _draw_back_cover_matrix_hint(
        self,
        c,
        year: int,
        rotation_deg: float,
        width_pt: float,
        height_pt: float,
        bleed_pt: float,
    ) -> None:
        margin = bleed_pt + 32.0
        c.setFont("Helvetica-Bold", 18)
        c.drawString(margin, height_pt - margin - 20, f"Schulferien-Matrix {year} (Innenseite)")
        c.saveState()
        c.translate(margin + 120, height_pt - margin - 120)
        c.rotate(rotation_deg)
        c.setFont("Helvetica", 10)
        c.drawString(0, 0, "Monatsköpfe (40° Neigung)")
        c.restoreState()
