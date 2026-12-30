from __future__ import annotations

import re
from pathlib import Path

from kalenderdings.core.models import CustomEvent


def parse_ics_events(ics_path: Path) -> list[CustomEvent]:
    """Importiert Termine & Geburtstage aus einer Standard-.ics-Datei (Google Kalender, Outlook, Apple)."""
    raw = ics_path.read_text(encoding="utf-8", errors="replace")
    # RFC 5545 Line-Unfolding (CRLF + Space/Tab)
    unfolded = re.sub(r"\r?\n[ \t]", "", raw)

    events: list[CustomEvent] = []
    blocks = re.findall(r"BEGIN:VEVENT(.*?)END:VEVENT", unfolded, flags=re.DOTALL | re.IGNORECASE)
    for blk in blocks:
        summary = ""
        dtstart = ""
        rrule = ""
        for line in blk.splitlines():
            line = line.strip()
            if not line or ":" not in line:
                continue
            key_part, val = line.split(":", 1)
            key = key_part.split(";", 1)[0].upper()
            if key == "SUMMARY":
                summary = val.replace("\\,", ",").replace("\\;", ";").replace("\\n", " ").strip()
            elif key == "DTSTART":
                dtstart = val.strip()
            elif key == "RRULE":
                rrule = val.upper()

        if not summary or len(dtstart) < 8:
            continue
        m = re.match(r"(\d{4})(\d{2})(\d{2})", dtstart)
        if not m:
            continue
        year_num, month_num, day_num = int(m.group(1)), int(m.group(2)), int(m.group(3))
        recurring = "FREQ=YEARLY" in rrule or "geburtstag" in summary.lower() or "birthday" in summary.lower()

        # Optional Name aus "Oma Erna – Geburtstag" oder "Geburtstag Oma Erna" erkennen
        name: str | None = None
        title = summary
        if " - " in summary:
            parts = summary.split(" - ", 1)
            name, title = parts[0].strip(), parts[1].strip()
        elif " – " in summary:
            parts = summary.split(" – ", 1)
            name, title = parts[0].strip(), parts[1].strip()

        try:
            events.append(
                CustomEvent(
                    name=name,
                    event_title=title,
                    day=day_num,
                    month=month_num,
                    year=None if recurring else year_num,
                    recurring=recurring,
                )
            )
        except ValueError:
            continue
    return events
