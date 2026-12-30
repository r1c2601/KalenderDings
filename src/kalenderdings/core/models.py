from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import date
from enum import Enum
from typing import Any


BACK_PAGE_STYLES: dict[str, str] = {
    "blank": "Leer / Weiß (Duplex-Schutz)",
    "notes_lined": "Notizen & Ziele (Liniert)",
    "notes_grid": "Kariert (5mm-Karo)",
    "notes_dots": "Punktraster (Bullet-Journal)",
    "summary_checklist": "Monats-Übersicht & Checkliste",
    "custom_image": "Frei gestaltbar (Foto / KI / Studio)",
}

VACATION_MATRIX_POSITIONS: dict[str, str] = {
    "after_cover": "Vorne nach Deckblatt (Sichtseite)",
    "end_front": "Vorne auf Schlussblatt (Sichtseite)",
}


class PaperFormat(str, Enum):
    A4 = "A4"
    A3 = "A3"
    A2 = "A2"
    A1 = "A1"
    A0 = "A0"


class Orientation(str, Enum):
    PORTRAIT = "portrait"
    LANDSCAPE = "landscape"


class CalendarType(str, Enum):
    SPIRAL_SINGLE = "spiral_single"
    SPIRAL_DOUBLE = "spiral_double"
    SINGLE_SHEET = "single_sheet"
    MULTI_COLUMN = "multi_column"
    SHIFT_PLAN = "shift_plan"
    PERPETUAL = "perpetual"


@dataclass
class CustomEvent:
    event_title: str
    day: int
    month: int
    name: str | None = None
    year: int | None = None
    recurring: bool = True

    def __post_init__(self) -> None:
        title = self.event_title.strip()
        if not title:
            raise ValueError("Ereignis darf nicht leer sein.")
        if not (1 <= self.month <= 12):
            raise ValueError(f"Ungültiger Monat: {self.month}")
        if not (1 <= self.day <= 31):
            raise ValueError(f"Ungültiger Tag: {self.day}")
        check_year = self.year if self.year is not None else 2024
        date(check_year, self.month, self.day)

        self.event_title = title
        if self.name is not None:
            cleaned = self.name.strip()
            self.name = cleaned if cleaned else None

    def matches_date(self, target: date) -> bool:
        if target.month != self.month or target.day != self.day:
            return False
        if self.recurring or self.year is None:
            return True
        return target.year == self.year

    def format_label(self, compact: bool = False) -> str:
        if self.name:
            if compact and self.event_title.lower().startswith("geburtstag"):
                return f"Geb.: {self.name}"
            return f"{self.name} – {self.event_title}"
        return self.event_title

    def effective_back_style(self, month: int) -> str:
        return self.month_back_styles.get(str(month), self.back_page_style)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> CustomEvent:
        return cls(
            name=data.get("name"),
            event_title=data["event_title"],
            day=int(data["day"]),
            month=int(data["month"]),
            year=data.get("year"),
            recurring=bool(data.get("recurring", True)),
        )


@dataclass
class AIStyleConfig:
    provider: str = "pollinations"
    style_preset: str = "fotorealistisch"
    base_prompt: str = ""
    negative_prompt: str = "text, watermark, border, spiral binding, cropped edges"
    aspect_lock: bool = True


@dataclass
class CalendarTemplate:
    name: str
    calendar_type: CalendarType = CalendarType.SPIRAL_SINGLE
    paper_format: PaperFormat = PaperFormat.A3
    orientation: Orientation = Orientation.PORTRAIT
    duplex: bool = False
    back_page_style: str = "notes_lined"
    month_back_styles: dict[str, str] = field(default_factory=dict)
    bleed_mm: float = 3.0
    theme: str = "classic_light"
    layout_style: str = "grid"  # "grid" | "columns"
    include_cover_page: bool = True
    cover_title: str = ""
    cover_subtitle: str = ""
    primary_state: str = "SN"
    show_holidays: bool = True
    show_school_holidays: bool = True
    vacation_matrix_back_cover: bool = True
    vacation_matrix_position: str = "after_cover"  # "after_cover" | "end_front"
    vacation_matrix_rotation_deg: float = 40.0
    events_file: str | None = None
    ai_style: AIStyleConfig = field(default_factory=AIStyleConfig)

    def __post_init__(self) -> None:
        if self.paper_format not in PaperFormat:
            raise ValueError(f"Format nicht unterstützt: {self.paper_format}")
        if self.bleed_mm < 0:
            raise ValueError("Beschnittzugabe darf nicht negativ sein.")

    def effective_back_style(self, month: int) -> str:
        return self.month_back_styles.get(str(month), self.back_page_style)

    def to_dict(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "calendar_type": self.calendar_type.value,
            "paper_format": self.paper_format.value,
            "orientation": self.orientation.value,
            "duplex": self.duplex,
            "back_page_style": self.back_page_style,
            "month_back_styles": dict(self.month_back_styles),
            "bleed_mm": self.bleed_mm,
            "theme": self.theme,
            "layout_style": self.layout_style,
            "include_cover_page": self.include_cover_page,
            "cover_title": self.cover_title,
            "cover_subtitle": self.cover_subtitle,
            "primary_state": self.primary_state,
            "show_holidays": self.show_holidays,
            "show_school_holidays": self.show_school_holidays,
            "vacation_matrix_back_cover": self.vacation_matrix_back_cover,
            "vacation_matrix_position": self.vacation_matrix_position,
            "vacation_matrix_rotation_deg": self.vacation_matrix_rotation_deg,
            "events_file": self.events_file,
            "ai_style": asdict(self.ai_style),
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> CalendarTemplate:
        ai_data = data.get("ai_style", {})
        return cls(
            name=data["name"],
            calendar_type=CalendarType(
                data.get("calendar_type", CalendarType.SPIRAL_SINGLE.value)
            ),
            paper_format=PaperFormat(data.get("paper_format", PaperFormat.A3.value)),
            orientation=Orientation(data.get("orientation", Orientation.PORTRAIT.value)),
            duplex=bool(data.get("duplex", False)),
            back_page_style=str(data.get("back_page_style", "notes_lined")),
            month_back_styles=dict(data.get("month_back_styles") or {}),
            bleed_mm=float(data.get("bleed_mm", 3.0)),
            theme=data.get("theme", "classic_light"),
            layout_style=data.get("layout_style", "grid"),
            include_cover_page=bool(data.get("include_cover_page", True)),
            cover_title=str(data.get("cover_title", "")),
            cover_subtitle=str(data.get("cover_subtitle", "")),
            primary_state=data.get("primary_state", "SN"),
            show_holidays=bool(data.get("show_holidays", True)),
            show_school_holidays=bool(data.get("show_school_holidays", True)),
            vacation_matrix_back_cover=bool(data.get("vacation_matrix_back_cover", True)),
            vacation_matrix_position=str(data.get("vacation_matrix_position", "after_cover")),
            vacation_matrix_rotation_deg=float(data.get("vacation_matrix_rotation_deg", 40.0)),
            events_file=data.get("events_file"),
            ai_style=AIStyleConfig(**ai_data),
        )


@dataclass
class DayEntry:
    date: date
    weekday_short: str
    iso_week: int
    is_weekend: bool
    holiday_name: str | None = None
    school_vacation_name: str | None = None
    custom_events: list[str] = field(default_factory=list)


@dataclass
class VacationPeriod:
    state: str
    name: str
    start: date
    end: date
