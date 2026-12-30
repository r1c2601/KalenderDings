from __future__ import annotations

import json
from pathlib import Path

from kalenderdings.core.holiday_provider import BUNDESLAENDER
from kalenderdings.core.models import (
    CalendarTemplate,
    DayEntry,
    Orientation,
    VacationPeriod,
)
from kalenderdings.core.paths import resource_path
from kalenderdings.core.renderer.back_page_renderer import draw_back_page
from kalenderdings.core.renderer.vacation_matrix import (
    VACATION_COLORS,
    build_vacation_matrix,
    classify_vacation_type,
)

MM_TO_PT = 72.0 / 25.4

MONTH_NAMES_DE = (
    "",
    "JANUAR",
    "FEBRUAR",
    "MÄRZ",
    "APRIL",
    "MAI",
    "JUNI",
    "JULI",
    "AUGUST",
    "SEPTEMBER",
    "OKTOBER",
    "NOVEMBER",
    "DEZEMBER",
)

MONTH_SHORT_DE = (
    "Deckblatt",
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

WEEKDAYS_DE = ("Mo", "Di", "Mi", "Do", "Fr", "Sa", "So")


class PDFCalendarRenderer:
    """Erzeugt druckfertige PDFs: optionales Deckblatt, 12 Monate (Grid oder Spalten) + 40°-Ferienmatrix."""

    def __init__(self, formats_path: Path | None = None) -> None:
        if formats_path is None:
            formats_path = resource_path("config/paper_formats.json")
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
        vacations: list[VacationPeriod] | None = None,
        back_images: dict[int, Path] | None = None,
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
        images = month_images or {}
        b_images = back_images or {}
        is_duplex = bool(template.duplex) or template.calendar_type.value == "spiral_double"

        c = canvas.Canvas(str(output_path), pagesize=(width_pt, height_pt))
        c.setTitle(f"{template.name} ({year})")
        c.setAuthor("KalenderDings")

        # 1. Optionales Deckblatt (Seite 1 = Vorderseite)
        if template.include_cover_page:
            self._draw_cover_page(
                c=c,
                year=year,
                template=template,
                width_pt=width_pt,
                height_pt=height_pt,
                bleed_pt=bleed_pt,
                image_path=images.get(0),
            )
            c.showPage()
            if is_duplex:
                cover_back_style = template.month_back_styles.get("0", "blank")
                draw_back_page(
                    c=c,
                    year=year,
                    month=0,
                    template=template,
                    entries=[],
                    style=cover_back_style,
                    width_pt=width_pt,
                    height_pt=height_pt,
                    bleed_pt=bleed_pt,
                    image_path=b_images.get(0),
                    draw_crop_marks_fn=self._draw_crop_marks,
                )
                c.showPage()

        # 2. 40°-Schulferien-Matrix VORNE DRAUF (nach Deckblatt, auf Sichtseite)
        if template.vacation_matrix_back_cover and template.vacation_matrix_position == "after_cover":
            self._draw_vacation_matrix_page(
                c=c,
                year=year,
                template=template,
                vacations=vacations or [],
                width_pt=width_pt,
                height_pt=height_pt,
                bleed_pt=bleed_pt,
            )
            c.showPage()
            if is_duplex:
                draw_back_page(
                    c=c,
                    year=year,
                    month=0,
                    template=template,
                    entries=[],
                    style="blank",
                    width_pt=width_pt,
                    height_pt=height_pt,
                    bleed_pt=bleed_pt,
                    image_path=None,
                    draw_crop_marks_fn=self._draw_crop_marks,
                )
                c.showPage()

        # 3. 12 Monatsblätter (Vorderseite + optional gestaltete Rückseite)
        for month in range(1, 13):
            entries = months_data.get(month, [])
            if template.layout_style == "columns":
                self._draw_month_columns_page(
                    c=c,
                    year=year,
                    month=month,
                    template=template,
                    entries=entries,
                    width_pt=width_pt,
                    height_pt=height_pt,
                    bleed_pt=bleed_pt,
                    image_path=images.get(month),
                )
            else:
                self._draw_month_page(
                    c=c,
                    year=year,
                    month=month,
                    template=template,
                    entries=entries,
                    width_pt=width_pt,
                    height_pt=height_pt,
                    bleed_pt=bleed_pt,
                    image_path=images.get(month),
                )
            c.showPage()

            if is_duplex:
                b_style = template.effective_back_style(month)
                draw_back_page(
                    c=c,
                    year=year,
                    month=month,
                    template=template,
                    entries=entries,
                    style=b_style,
                    width_pt=width_pt,
                    height_pt=height_pt,
                    bleed_pt=bleed_pt,
                    image_path=b_images.get(month),
                    draw_crop_marks_fn=self._draw_crop_marks,
                )
                c.showPage()

        # 4. Alternative Position: 40°-Schulferien-Matrix VORNE auf dem Schlussblatt
        if template.vacation_matrix_back_cover and template.vacation_matrix_position != "after_cover":
            self._draw_vacation_matrix_page(
                c=c,
                year=year,
                template=template,
                vacations=vacations or [],
                width_pt=width_pt,
                height_pt=height_pt,
                bleed_pt=bleed_pt,
            )
            c.showPage()
            if is_duplex:
                draw_back_page(
                    c=c,
                    year=year,
                    month=0,
                    template=template,
                    entries=[],
                    style="blank",
                    width_pt=width_pt,
                    height_pt=height_pt,
                    bleed_pt=bleed_pt,
                    image_path=None,
                    draw_crop_marks_fn=self._draw_crop_marks,
                )
                c.showPage()

        c.save()
        return output_path

    def _draw_crop_marks(
        self,
        c,
        width_pt: float,
        height_pt: float,
        bleed_pt: float,
    ) -> None:
        if bleed_pt <= 0:
            return
        mark_len = min(bleed_pt * 0.7, 10.0)
        c.saveState()
        c.setStrokeColorRGB(0.45, 0.45, 0.45)
        c.setLineWidth(0.35)
        corners = [
            (bleed_pt, bleed_pt),
            (width_pt - bleed_pt, bleed_pt),
            (bleed_pt, height_pt - bleed_pt),
            (width_pt - bleed_pt, height_pt - bleed_pt),
        ]
        for x, y in corners:
            dx = -mark_len if x < width_pt / 2 else mark_len
            dy = -mark_len if y < height_pt / 2 else mark_len
            c.line(x, y, x + dx, y)
            c.line(x, y, x, y + dy)
        c.restoreState()

    def _draw_cover_page(
        self,
        c,
        year: int,
        template: CalendarTemplate,
        width_pt: float,
        height_pt: float,
        bleed_pt: float,
        image_path: Path | None,
    ) -> None:
        scale = min(width_pt, height_pt) / (297.0 * MM_TO_PT)
        is_dark = template.theme == "dark_slate"

        c.setFillColorRGB(*(0.10, 0.13, 0.18) if is_dark else (0.99, 0.99, 1.0))
        c.rect(0, 0, width_pt, height_pt, stroke=0, fill=1)
        self._draw_crop_marks(c, width_pt, height_pt, bleed_pt)

        margin = bleed_pt + 28.0 * scale
        spiral_pad = 18.0 * scale if "spiral" in template.calendar_type.value else 0.0
        content_w = width_pt - 2 * margin
        content_top = height_pt - margin - spiral_pad

        # Großes Titelbild (ca. 64% der Höhe)
        img_h = (content_top - margin) * 0.65
        img_y = content_top - img_h

        if image_path and image_path.exists():
            c.drawImage(
                str(image_path),
                margin,
                img_y,
                width=content_w,
                height=img_h,
                preserveAspectRatio=True,
                anchor="c",
                mask="auto",
            )
        else:
            c.saveState()
            c.setFillColorRGB(*(0.15, 0.19, 0.25) if is_dark else (0.94, 0.95, 0.97))
            c.setStrokeColorRGB(*(0.26, 0.34, 0.42) if is_dark else (0.80, 0.83, 0.88))
            c.setLineWidth(1.0 * scale)
            c.rect(margin, img_y, content_w, img_h, stroke=1, fill=1)
            c.setFillColorRGB(0.55, 0.60, 0.68)
            c.setFont("Helvetica", max(10.0, 12.0 * scale))
            c.drawCentredString(
                width_pt / 2,
                img_y + img_h / 2,
                f"Titelbild / Collage – Deckblatt {year}",
            )
            c.restoreState()

        # Akzentlinie unter dem Bild
        accent_y = img_y - 24.0 * scale
        c.setStrokeColorRGB(0.08, 0.72, 0.65)
        c.setLineWidth(2.2 * scale)
        c.line(width_pt * 0.35, accent_y, width_pt * 0.65, accent_y)

        # Große Jahreszahl & Titel
        title = template.cover_title.strip() or template.name.strip() or f"Jahreskalender {year}"
        subtitle = (
            template.cover_subtitle.strip()
            or f"Feiertage & Schulferien • {BUNDESLAENDER.get(template.primary_state.upper(), template.primary_state)}"
        )

        c.setFillColorRGB(*(0.96, 0.98, 1.0) if is_dark else (0.12, 0.16, 0.22))
        c.setFont("Helvetica-Bold", max(28.0, 44.0 * scale))
        c.drawCentredString(width_pt / 2, accent_y - 52.0 * scale, str(year))

        c.setFont("Helvetica-Bold", max(16.0, 22.0 * scale))
        c.drawCentredString(width_pt / 2, accent_y - 84.0 * scale, title)

        c.setFillColorRGB(*(0.62, 0.70, 0.78) if is_dark else (0.42, 0.48, 0.56))
        c.setFont("Helvetica", max(10.0, 12.0 * scale))
        c.drawCentredString(width_pt / 2, accent_y - 108.0 * scale, subtitle)

    def _draw_month_columns_page(
        self,
        c,
        year: int,
        month: int,
        template: CalendarTemplate,
        entries: list[DayEntry],
        width_pt: float,
        height_pt: float,
        bleed_pt: float,
        image_path: Path | None,
    ) -> None:
        """Zweites PDF-Layout: Spalten-/Familienkalender (1..31 vertikal + 3 Schreibspalten)."""
        scale = min(width_pt, height_pt) / (297.0 * MM_TO_PT)
        is_dark = template.theme == "dark_slate"

        c.setFillColorRGB(*(0.11, 0.14, 0.18) if is_dark else (1.0, 1.0, 1.0))
        c.rect(0, 0, width_pt, height_pt, stroke=0, fill=1)
        self._draw_crop_marks(c, width_pt, height_pt, bleed_pt)

        margin = bleed_pt + 20.0 * scale
        spiral_pad = 16.0 * scale if "spiral" in template.calendar_type.value else 0.0
        content_w = width_pt - 2 * margin
        content_top = height_pt - margin - spiral_pad

        # Kompakteres Bild oben (30%), damit 31 Tageszeilen bequem Platz haben
        img_h = (content_top - margin) * 0.30
        img_y = content_top - img_h

        if image_path and image_path.exists():
            c.drawImage(
                str(image_path),
                margin,
                img_y,
                width=content_w,
                height=img_h,
                preserveAspectRatio=True,
                anchor="c",
                mask="auto",
            )
        else:
            c.saveState()
            c.setFillColorRGB(*(0.16, 0.20, 0.25) if is_dark else (0.95, 0.96, 0.98))
            c.setStrokeColorRGB(*(0.32, 0.38, 0.46) if is_dark else (0.80, 0.83, 0.88))
            c.rect(margin, img_y, content_w, img_h, stroke=1, fill=1)
            c.setFillColorRGB(0.55, 0.59, 0.65)
            c.setFont("Helvetica", max(9.0, 11.0 * scale))
            c.drawCentredString(
                margin + content_w / 2,
                img_y + img_h / 2,
                f"Motiv-Bereich – {MONTH_SHORT_DE[month]} {year}",
            )
            c.restoreState()

        # Kopfzeile
        title_y = img_y - 22.0 * scale
        c.setFillColorRGB(*(0.95, 0.97, 0.99) if is_dark else (0.12, 0.16, 0.22))
        c.setFont("Helvetica-Bold", max(14.0, 20.0 * scale))
        c.drawString(margin, title_y, f"{MONTH_NAMES_DE[month]} {year}")

        state_name = BUNDESLAENDER.get(template.primary_state.upper(), template.primary_state)
        c.setFont("Helvetica", max(7.0, 8.5 * scale))
        c.setFillColorRGB(0.48, 0.53, 0.60)
        c.drawRightString(width_pt - margin, title_y + 3.0 * scale, f"Spaltenkalender • {state_name}")

        # Tabelle: Datum | Feiertag / Termine | Spalte 1 | Spalte 2 | Spalte 3
        table_top = title_y - 12.0 * scale
        table_bot = margin + 6.0 * scale
        header_h = 16.0 * scale
        row_h = (table_top - table_bot - header_h) / max(len(entries), 31)

        col_date_w = 56.0 * scale
        col_ev_w = content_w * 0.30
        free_col_w = (content_w - col_date_w - col_ev_w) / 3.0
        col_xs = [
            margin,
            margin + col_date_w,
            margin + col_date_w + col_ev_w,
            margin + col_date_w + col_ev_w + free_col_w,
            margin + col_date_w + col_ev_w + 2 * free_col_w,
        ]
        col_ws = [col_date_w, col_ev_w, free_col_w, free_col_w, free_col_w]
        headers = ("Tag", "Feiertage & Termine", "Spalte 1", "Spalte 2", "Notizen")

        # Header
        c.setFont("Helvetica-Bold", max(7.0, 8.5 * scale))
        for cx, cw, h_label in zip(col_xs, col_ws, headers, strict=False):
            c.setFillColorRGB(*(0.16, 0.21, 0.27) if is_dark else (0.93, 0.95, 0.97))
            c.setStrokeColorRGB(*(0.28, 0.34, 0.42) if is_dark else (0.80, 0.83, 0.88))
            c.rect(cx, table_top - header_h, cw, header_h, stroke=1, fill=1)
            c.setFillColorRGB(*(0.90, 0.94, 0.98) if is_dark else (0.18, 0.22, 0.28))
            c.drawString(cx + 4.0 * scale, table_top - header_h + 4.5 * scale, h_label)

        # Tageszeilen
        font_sz = max(6.0, min(8.2 * scale, row_h * 0.62))
        for idx, entry in enumerate(entries):
            y_top = table_top - header_h - idx * row_h
            y_bot = y_top - row_h

            if entry.holiday_name:
                bg = (0.30, 0.17, 0.19) if is_dark else (0.99, 0.92, 0.92)
            elif entry.is_weekend:
                bg = (0.17, 0.20, 0.25) if is_dark else (0.95, 0.96, 0.98)
            else:
                bg = (0.12, 0.15, 0.20) if is_dark else (1.0, 1.0, 1.0)

            for cx, cw in zip(col_xs, col_ws, strict=False):
                c.setFillColorRGB(*bg)
                c.setStrokeColorRGB(*(0.24, 0.29, 0.36) if is_dark else (0.86, 0.88, 0.91))
                c.setLineWidth(0.4 * scale)
                c.rect(cx, y_bot, cw, row_h, stroke=1, fill=1)

            # Ferien-Farbbalken links
            if entry.school_vacation_name:
                vtype = classify_vacation_type(entry.school_vacation_name)
                c.setFillColorRGB(*VACATION_COLORS.get(vtype, (0.85, 0.88, 0.92)))
                c.rect(margin + 0.5, y_bot + 0.5, 3.5 * scale, row_h - 1.0, stroke=0, fill=1)

            # Tag + Wochentag + KW bei Montag
            c.setFont("Helvetica-Bold", font_sz)
            if entry.holiday_name or entry.is_weekend:
                c.setFillColorRGB(0.84, 0.26, 0.26)
            elif is_dark:
                c.setFillColorRGB(0.95, 0.97, 0.99)
            else:
                c.setFillColorRGB(0.14, 0.17, 0.22)
            day_txt = f"{entry.date.day:02d} {entry.weekday_short}"
            if entry.date.weekday() == 0:
                day_txt += f"  KW{entry.iso_week:02d}"
            c.drawString(col_xs[0] + 5.5 * scale, y_bot + row_h * 0.28, day_txt)

            # Feiertage & eigene Termine
            parts = []
            if entry.holiday_name:
                parts.append(entry.holiday_name)
            parts.extend(entry.custom_events)
            if parts:
                c.setFont("Helvetica", font_sz * 0.92)
                if entry.holiday_name:
                    c.setFillColorRGB(0.80, 0.22, 0.22)
                elif is_dark:
                    c.setFillColorRGB(0.65, 0.85, 0.98)
                else:
                    c.setFillColorRGB(0.12, 0.36, 0.68)
                max_ch = max(14, int(col_ev_w / (font_sz * 0.5)))
                c.drawString(col_xs[1] + 4.0 * scale, y_bot + row_h * 0.28, " • ".join(parts)[:max_ch])

    def _draw_month_page(
        self,
        c,
        year: int,
        month: int,
        template: CalendarTemplate,
        entries: list[DayEntry],
        width_pt: float,
        height_pt: float,
        bleed_pt: float,
        image_path: Path | None,
    ) -> None:
        scale = min(width_pt, height_pt) / (297.0 * MM_TO_PT)
        is_dark = template.theme == "dark_slate"

        if is_dark:
            c.setFillColorRGB(0.11, 0.14, 0.18)
        else:
            c.setFillColorRGB(1.0, 1.0, 1.0)
        c.rect(0, 0, width_pt, height_pt, stroke=0, fill=1)

        self._draw_crop_marks(c, width_pt, height_pt, bleed_pt)

        margin = bleed_pt + 22.0 * scale
        spiral_pad = 16.0 * scale if "spiral" in template.calendar_type.value else 0.0
        content_w = width_pt - 2 * margin
        content_top = height_pt - margin - spiral_pad

        img_h = (content_top - margin) * 0.47
        img_y = content_top - img_h

        if image_path and image_path.exists():
            c.drawImage(
                str(image_path),
                margin,
                img_y,
                width=content_w,
                height=img_h,
                preserveAspectRatio=True,
                anchor="c",
                mask="auto",
            )
        else:
            c.saveState()
            if is_dark:
                c.setFillColorRGB(0.16, 0.20, 0.25)
                c.setStrokeColorRGB(0.32, 0.38, 0.46)
            else:
                c.setFillColorRGB(0.95, 0.96, 0.98)
                c.setStrokeColorRGB(0.80, 0.83, 0.88)
            c.setLineWidth(0.8 * scale)
            c.rect(margin, img_y, content_w, img_h, stroke=1, fill=1)
            c.setFillColorRGB(0.55, 0.59, 0.65)
            c.setFont("Helvetica", max(9.0, 11.0 * scale))
            c.drawCentredString(
                margin + content_w / 2,
                img_y + img_h / 2,
                f"Motiv-Bereich – {MONTH_SHORT_DE[month]} {year} ({template.paper_format.value})",
            )
            c.restoreState()

        title_y = img_y - 28.0 * scale
        if is_dark:
            c.setFillColorRGB(0.95, 0.97, 0.99)
        else:
            c.setFillColorRGB(0.12, 0.16, 0.22)
        c.setFont("Helvetica-Bold", max(16.0, 24.0 * scale))
        c.drawCentredString(width_pt / 2, title_y, f"{MONTH_NAMES_DE[month]} {year}")

        state_name = BUNDESLAENDER.get(template.primary_state.upper(), template.primary_state)
        c.setFont("Helvetica", max(7.0, 8.5 * scale))
        c.setFillColorRGB(0.48, 0.53, 0.60)
        c.drawRightString(width_pt - margin, title_y + 4.0 * scale, f"Region: {state_name}")

        grid_top = title_y - 16.0 * scale
        grid_bottom = margin + 8.0 * scale
        grid_h = grid_top - grid_bottom

        notes_w = (
            content_w * 0.18 if template.orientation == Orientation.PORTRAIT else content_w * 0.20
        )
        gap = 12.0 * scale
        cal_w = content_w - notes_w - gap
        kw_w = 28.0 * scale
        day_w = (cal_w - kw_w) / 7.0
        header_h = 18.0 * scale

        weeks: list[list[DayEntry | None]] = []
        current_week: list[DayEntry | None] = [None] * 7
        for entry in entries:
            wd = entry.date.weekday()
            if wd == 0 and any(current_week):
                weeks.append(current_week)
                current_week = [None] * 7
            current_week[wd] = entry
        if any(current_week):
            weeks.append(current_week)

        num_rows = max(len(weeks), 5)
        row_h = (grid_h - header_h) / num_rows

        c.setFont("Helvetica-Bold", max(8.0, 10.0 * scale))
        c.setFillColorRGB(0.48, 0.53, 0.60)
        c.drawCentredString(margin + kw_w / 2, grid_top - header_h * 0.7, "KW")
        for idx, wd_label in enumerate(WEEKDAYS_DE):
            x = margin + kw_w + idx * day_w
            if idx >= 5:
                c.setFillColorRGB(0.78, 0.25, 0.25)
            elif is_dark:
                c.setFillColorRGB(0.90, 0.93, 0.96)
            else:
                c.setFillColorRGB(0.18, 0.22, 0.28)
            c.drawCentredString(x + day_w / 2, grid_top - header_h * 0.7, wd_label)

        for r_idx, week_row in enumerate(weeks):
            row_top = grid_top - header_h - r_idx * row_h
            row_bottom = row_top - row_h

            first_entry = next((e for e in week_row if e is not None), None)
            if first_entry:
                c.setFont("Helvetica", max(6.5, 7.5 * scale))
                c.setFillColorRGB(0.52, 0.57, 0.63)
                c.drawCentredString(
                    margin + kw_w / 2,
                    row_bottom + row_h * 0.45,
                    f"KW {first_entry.iso_week:02d}",
                )

            for c_idx, entry in enumerate(week_row):
                x = margin + kw_w + c_idx * day_w
                if entry is None:
                    fill_rgb = (0.14, 0.17, 0.21) if is_dark else (0.98, 0.98, 0.99)
                elif entry.holiday_name:
                    fill_rgb = (0.30, 0.17, 0.19) if is_dark else (0.99, 0.92, 0.92)
                elif entry.is_weekend:
                    fill_rgb = (0.17, 0.20, 0.25) if is_dark else (0.95, 0.96, 0.98)
                else:
                    fill_rgb = (0.13, 0.16, 0.20) if is_dark else (1.0, 1.0, 1.0)

                c.setFillColorRGB(*fill_rgb)
                c.setStrokeColorRGB(*(0.26, 0.31, 0.38) if is_dark else (0.85, 0.87, 0.90))
                c.setLineWidth(0.5 * scale)
                c.rect(x, row_bottom, day_w, row_h, stroke=1, fill=1)

                if entry is None:
                    continue

                if entry.school_vacation_name:
                    vtype = classify_vacation_type(entry.school_vacation_name)
                    c.setFillColorRGB(*VACATION_COLORS.get(vtype, (0.85, 0.88, 0.92)))
                    c.rect(
                        x + 0.5, row_top - 4.0 * scale, day_w - 1.0, 3.5 * scale, stroke=0, fill=1
                    )

                num_font = max(9.0, 12.5 * scale)
                c.setFont("Helvetica-Bold", num_font)
                if entry.holiday_name or entry.is_weekend:
                    c.setFillColorRGB(0.84, 0.26, 0.26)
                elif is_dark:
                    c.setFillColorRGB(0.95, 0.97, 0.99)
                else:
                    c.setFillColorRGB(0.14, 0.17, 0.22)
                c.drawString(x + 4.0 * scale, row_top - 15.0 * scale, str(entry.date.day))

                text_y = row_top - 25.0 * scale
                line_step = max(7.0, 8.5 * scale)
                sub_font = max(5.5, 6.8 * scale)
                max_chars = max(10, int(day_w / (sub_font * 0.52)))

                if entry.holiday_name and text_y > row_bottom + 3:
                    c.setFont("Helvetica-Bold", sub_font)
                    c.setFillColorRGB(0.80, 0.22, 0.22)
                    c.drawString(x + 4.0 * scale, text_y, entry.holiday_name[:max_chars])
                    text_y -= line_step

                for ev_label in entry.custom_events:
                    if text_y <= row_bottom + 3:
                        break
                    c.setFont("Helvetica", sub_font)
                    if is_dark:
                        c.setFillColorRGB(0.65, 0.82, 0.98)
                    else:
                        c.setFillColorRGB(0.12, 0.36, 0.68)
                    c.drawString(x + 4.0 * scale, text_y, ev_label[:max_chars])
                    text_y -= line_step

        notes_x = margin + cal_w + gap
        notes_h = grid_h - header_h
        c.setFillColorRGB(*(0.14, 0.18, 0.23) if is_dark else (0.98, 0.98, 0.99))
        c.setStrokeColorRGB(*(0.28, 0.33, 0.40) if is_dark else (0.83, 0.86, 0.90))
        c.setLineWidth(0.6 * scale)
        c.rect(notes_x, grid_bottom, notes_w, notes_h, stroke=1, fill=1)

        c.setFont("Helvetica-Bold", max(8.0, 9.5 * scale))
        c.setFillColorRGB(*(0.85, 0.89, 0.94) if is_dark else (0.25, 0.30, 0.38))
        c.drawString(notes_x + 6.0 * scale, grid_top - header_h - 14.0 * scale, "Notizen:")

        line_y = grid_top - header_h - 28.0 * scale
        c.setStrokeColorRGB(*(0.25, 0.30, 0.36) if is_dark else (0.87, 0.89, 0.92))
        c.setLineWidth(0.4 * scale)
        while line_y > grid_bottom + 10.0 * scale:
            c.line(notes_x + 6.0 * scale, line_y, notes_x + notes_w - 6.0 * scale, line_y)
            line_y -= 16.0 * scale

    def _draw_vacation_matrix_page(
        self,
        c,
        year: int,
        template: CalendarTemplate,
        vacations: list[VacationPeriod],
        width_pt: float,
        height_pt: float,
        bleed_pt: float,
    ) -> None:
        scale = min(width_pt, height_pt) / (297.0 * MM_TO_PT)
        self._draw_crop_marks(c, width_pt, height_pt, bleed_pt)

        margin = bleed_pt + 26.0 * scale
        content_w = width_pt - 2 * margin
        top_y = height_pt - margin

        c.setFillColorRGB(0.12, 0.16, 0.22)
        c.setFont("Helvetica-Bold", max(14.0, 20.0 * scale))
        c.drawString(
            margin, top_y - 18.0 * scale, f"Schulferien-Übersicht {year} – Alle Bundesländer"
        )
        c.setFont("Helvetica", max(8.0, 9.5 * scale))
        c.setFillColorRGB(0.42, 0.47, 0.54)
        c.drawString(
            margin,
            top_y - 32.0 * scale,
            "Übersichtsseite vorne (Angaben nach Ferienperioden pro Monat)",
        )

        matrix = build_vacation_matrix(
            year=year,
            vacations=vacations,
            rotation_deg=template.vacation_matrix_rotation_deg,
        )
        states = list(BUNDESLAENDER.keys())

        use_short_state = (
            template.paper_format.value == "A4" and template.orientation == Orientation.PORTRAIT
        )
        label_w = (46.0 if use_short_state else 128.0) * scale
        col_w = (content_w - label_w) / 12.0
        header_space = 58.0 * scale
        legend_h = 34.0 * scale
        table_top = top_y - 46.0 * scale - header_space
        table_bottom = margin + legend_h + 10.0 * scale
        row_h = (table_top - table_bottom) / len(states)

        rot = template.vacation_matrix_rotation_deg
        c.setFont("Helvetica-Bold", max(7.5, 9.5 * scale))
        c.setFillColorRGB(0.15, 0.20, 0.28)
        for m_idx in range(1, 13):
            col_x = margin + label_w + (m_idx - 1) * col_w
            c.saveState()
            c.translate(col_x + col_w * 0.35, table_top + 6.0 * scale)
            c.rotate(rot)
            c.drawString(0, 0, MONTH_SHORT_DE[m_idx])
            c.restoreState()

        for r_idx, state_code in enumerate(states):
            y_top = table_top - r_idx * row_h
            y_bot = y_top - row_h

            bg = (0.95, 0.96, 0.98) if r_idx % 2 == 0 else (1.0, 1.0, 1.0)
            c.setFillColorRGB(*bg)
            c.setStrokeColorRGB(0.80, 0.83, 0.88)
            c.setLineWidth(0.5 * scale)
            c.rect(margin, y_bot, label_w, row_h, stroke=1, fill=1)

            state_text = (
                state_code if use_short_state else f"{BUNDESLAENDER[state_code]} ({state_code})"
            )
            c.setFillColorRGB(0.15, 0.19, 0.25)
            c.setFont("Helvetica-Bold", max(6.5, 8.2 * scale))
            c.drawString(margin + 5.0 * scale, y_bot + row_h * 0.36, state_text)

            for m_idx, cell in enumerate(matrix[state_code]):
                col_x = margin + label_w + m_idx * col_w
                if cell.vacation_names:
                    vtype = classify_vacation_type(cell.vacation_names[0])
                    fill_rgb = VACATION_COLORS.get(vtype, (0.86, 0.88, 0.90))
                else:
                    fill_rgb = bg

                c.setFillColorRGB(*fill_rgb)
                c.setStrokeColorRGB(0.80, 0.83, 0.88)
                c.rect(col_x, y_bot, col_w, row_h, stroke=1, fill=1)

                if cell.date_ranges:
                    c.setFillColorRGB(0.12, 0.15, 0.20)
                    c.setFont("Helvetica", max(5.2, 6.4 * scale))
                    label = cell.date_ranges[0]
                    c.drawCentredString(col_x + col_w / 2, y_bot + row_h * 0.36, label)

        leg_y = margin + 8.0 * scale
        cur_x = margin
        c.setFont("Helvetica", max(7.0, 8.2 * scale))
        for v_label in ("Winter", "Ostern", "Pfingsten", "Sommer", "Herbst", "Weihnachten"):
            box_s = 10.0 * scale
            c.setFillColorRGB(*VACATION_COLORS[v_label])
            c.setStrokeColorRGB(0.65, 0.68, 0.72)
            c.rect(cur_x, leg_y, box_s, box_s, stroke=1, fill=1)
            c.setFillColorRGB(0.18, 0.22, 0.28)
            c.drawString(cur_x + box_s + 4.0 * scale, leg_y + 2.0 * scale, v_label)
            cur_x += 78.0 * scale
