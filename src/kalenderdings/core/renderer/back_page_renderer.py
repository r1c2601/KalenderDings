from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

from kalenderdings.core.models import CalendarTemplate, DayEntry

MM_TO_PT = 72.0 / 25.4

MONTH_NAMES_BACK_DE = (
    "DECKBLATT",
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


def draw_back_page(
    c,
    year: int,
    month: int,
    template: CalendarTemplate,
    entries: list[DayEntry],
    style: str,
    width_pt: float,
    height_pt: float,
    bleed_pt: float,
    image_path: Path | None,
    draw_crop_marks_fn: Callable[[object, float, float, float], None],
) -> None:
    """Rendert die Rückseite eines Kalenderblatts (leer, liniert, kariert, Punktraster, Übersicht oder frei)."""
    scale = min(width_pt, height_pt) / (297.0 * MM_TO_PT)
    is_dark = template.theme == "dark_slate"

    if style == "blank":
        c.setFillColorRGB(1.0, 1.0, 1.0)
        c.rect(0, 0, width_pt, height_pt, stroke=0, fill=1)
        draw_crop_marks_fn(c, width_pt, height_pt, bleed_pt)
        return

    c.setFillColorRGB(*(0.11, 0.14, 0.18) if is_dark else (1.0, 1.0, 1.0))
    c.rect(0, 0, width_pt, height_pt, stroke=0, fill=1)
    draw_crop_marks_fn(c, width_pt, height_pt, bleed_pt)

    margin = bleed_pt + 24.0 * scale
    spiral_pad = 16.0 * scale if "spiral" in template.calendar_type.value else 0.0
    content_w = width_pt - 2 * margin
    content_top = height_pt - margin - spiral_pad
    content_bot = margin + 10.0 * scale
    month_name = MONTH_NAMES_BACK_DE[month] if 0 <= month <= 12 else ""

    # 1. Frei gestaltbare Rückseite (eigenes Foto / KI-Bild / Studio-Projekt)
    if style == "custom_image":
        content_h = content_top - content_bot
        if image_path and image_path.exists():
            c.drawImage(
                str(image_path),
                margin,
                content_bot,
                width=content_w,
                height=content_h,
                preserveAspectRatio=True,
                anchor="c",
                mask="auto",
            )
        else:
            c.saveState()
            c.setFillColorRGB(*(0.16, 0.20, 0.25) if is_dark else (0.96, 0.97, 0.99))
            c.setStrokeColorRGB(*(0.32, 0.38, 0.46) if is_dark else (0.80, 0.83, 0.88))
            c.setLineWidth(0.8 * scale)
            c.rect(margin, content_bot, content_w, content_h, stroke=1, fill=1)
            c.setFillColorRGB(0.55, 0.59, 0.65)
            c.setFont("Helvetica", max(10.0, 12.0 * scale))
            c.drawCentredString(
                width_pt / 2,
                content_bot + content_h / 2,
                f"Freie Rückseite – {month_name} {year}",
            )
            c.restoreState()
        return

    # Kopfzeile für alle Planer-/Notiz-Rückseiten
    header_y = content_top - 18.0 * scale
    c.setFillColorRGB(*(0.95, 0.97, 0.99) if is_dark else (0.12, 0.16, 0.22))
    c.setFont("Helvetica-Bold", max(13.0, 18.0 * scale))
    subtitle_map = {
        "notes_lined": "Notizen & Ziele",
        "notes_grid": "Kariertes Notizblatt",
        "notes_dots": "Bullet-Journal / Punktraster",
        "summary_checklist": "Monats-Übersicht & Checkliste",
    }
    title_str = f"{month_name} {year} – {subtitle_map.get(style, 'Rückseite')}"
    c.drawString(margin, header_y, title_str)

    # Türkise Akzentlinie
    line_y_top = header_y - 10.0 * scale
    c.setStrokeColorRGB(0.08, 0.72, 0.65)
    c.setLineWidth(1.5 * scale)
    c.line(margin, line_y_top, margin + content_w, line_y_top)

    area_top = line_y_top - 14.0 * scale
    area_bot = content_bot
    area_h = max(40.0, area_top - area_bot)

    grid_stroke = (0.24, 0.30, 0.38) if is_dark else (0.83, 0.86, 0.90)

    # 2. Liniert (Notizen & Ziele)
    if style == "notes_lined":
        step = 20.0 * scale
        c.setStrokeColorRGB(*grid_stroke)
        c.setLineWidth(0.5 * scale)
        y = area_top - step
        while y >= area_bot:
            c.line(margin, y, margin + content_w, y)
            y -= step
        return

    # 3. Kariert (5mm-Karo)
    if style == "notes_grid":
        step = 5.0 * MM_TO_PT
        c.setStrokeColorRGB(*grid_stroke)
        c.setLineWidth(0.35)
        x = margin
        while x <= margin + content_w + 0.1:
            c.line(x, area_bot, x, area_top)
            x += step
        y = area_top
        while y >= area_bot - 0.1:
            c.line(margin, y, margin + content_w, y)
            y -= step
        return

    # 4. Punktraster (Bullet-Journal)
    if style == "notes_dots":
        step = 5.0 * MM_TO_PT
        dot_r = max(0.5, 0.7 * scale)
        c.setFillColorRGB(*(0.40, 0.48, 0.58) if is_dark else (0.68, 0.73, 0.79))
        y = area_top
        while y >= area_bot:
            x = margin
            while x <= margin + content_w:
                c.circle(x, y, dot_r, stroke=0, fill=1)
                x += step
            y -= step
        return

    # 5. Monats-Übersicht & Checkliste
    if style == "summary_checklist":
        gap = 16.0 * scale
        left_w = content_w * 0.48
        right_w = content_w - left_w - gap
        right_x = margin + left_w + gap

        # Linke Spalte: Wichtige Termine, Feiertage & Geburtstage
        c.setFillColorRGB(*(0.14, 0.18, 0.24) if is_dark else (0.97, 0.98, 0.99))
        c.setStrokeColorRGB(*grid_stroke)
        c.setLineWidth(0.6 * scale)
        c.rect(margin, area_bot, left_w, area_h, stroke=1, fill=1)

        c.setFont("Helvetica-Bold", max(9.5, 11.5 * scale))
        c.setFillColorRGB(*(0.0, 0.82, 0.71) if is_dark else (0.06, 0.46, 0.43))
        c.drawString(margin + 10.0 * scale, area_top - 18.0 * scale, "Termine, Geburtstage & Feiertage")

        highlights: list[tuple[str, str, bool]] = []
        for entry in entries:
            d_str = f"{entry.date.day:02d}.{entry.date.month:02d}. ({entry.weekday_short})"
            if entry.holiday_name:
                highlights.append((d_str, entry.holiday_name, True))
            for ev in entry.custom_events:
                highlights.append((d_str, ev, False))

        cur_y = area_top - 36.0 * scale
        row_step = 16.0 * scale
        c.setFont("Helvetica", max(8.0, 9.5 * scale))
        if not highlights:
            c.setFillColorRGB(0.52, 0.58, 0.65)
            c.drawString(margin + 10.0 * scale, cur_y, "Keine besonderen Termine eingetragen.")
        else:
            for d_str, label, is_hol in highlights:
                if cur_y < area_bot + 14.0 * scale:
                    break
                c.setFont("Helvetica-Bold", max(8.0, 9.2 * scale))
                c.setFillColorRGB(*(0.92, 0.35, 0.35) if is_hol else ((0.90, 0.94, 0.98) if is_dark else (0.14, 0.18, 0.24)))
                c.drawString(margin + 10.0 * scale, cur_y, d_str)
                c.setFont("Helvetica", max(8.0, 9.2 * scale))
                c.setFillColorRGB(*(0.95, 0.97, 0.99) if is_dark else (0.18, 0.22, 0.28))
                c.drawString(margin + 72.0 * scale, cur_y, label[:36])
                cur_y -= row_step

        # Rechte Spalte: To-do-Checkliste mit Kästchen
        c.setFillColorRGB(*(0.14, 0.18, 0.24) if is_dark else (0.97, 0.98, 0.99))
        c.setStrokeColorRGB(*grid_stroke)
        c.rect(right_x, area_bot, right_w, area_h, stroke=1, fill=1)

        c.setFont("Helvetica-Bold", max(9.5, 11.5 * scale))
        c.setFillColorRGB(*(0.0, 0.82, 0.71) if is_dark else (0.06, 0.46, 0.43))
        c.drawString(right_x + 10.0 * scale, area_top - 18.0 * scale, "Checkliste / To-dos")

        box_s = 9.0 * scale
        todo_step = 22.0 * scale
        ty = area_top - 40.0 * scale
        c.setStrokeColorRGB(*grid_stroke)
        c.setLineWidth(0.55 * scale)
        while ty >= area_bot + 14.0 * scale:
            c.rect(right_x + 10.0 * scale, ty - 1.5 * scale, box_s, box_s, stroke=1, fill=0)
            c.line(right_x + 25.0 * scale, ty - 1.5 * scale, right_x + right_w - 10.0 * scale, ty - 1.5 * scale)
            ty -= todo_step
