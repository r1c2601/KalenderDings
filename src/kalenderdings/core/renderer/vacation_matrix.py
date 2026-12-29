from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from kalenderdings.core.holiday_provider import BUNDESLAENDER
from kalenderdings.core.models import VacationPeriod

VACATION_COLORS: dict[str, tuple[float, float, float]] = {
    "Winter": (0.68, 0.85, 0.96),
    "Ostern": (0.76, 0.90, 0.69),
    "Pfingsten": (0.98, 0.89, 0.62),
    "Sommer": (0.97, 0.72, 0.55),
    "Herbst": (0.86, 0.74, 0.60),
    "Weihnachten": (0.84, 0.77, 0.92),
    "Sonstige": (0.86, 0.88, 0.90),
}


def classify_vacation_type(name: str) -> str:
    low = name.lower()
    if "winter" in low or "halbjahr" in low or "fasching" in low:
        return "Winter"
    if "oster" in low or "früh" in low:
        return "Ostern"
    if "pfingst" in low or "himmelfahrt" in low:
        return "Pfingsten"
    if "sommer" in low:
        return "Sommer"
    if "herbst" in low:
        return "Herbst"
    if "weihnacht" in low:
        return "Weihnachten"
    return "Sonstige"


@dataclass
class VacationMatrixCell:
    state: str
    month: int
    vacation_names: list[str]
    date_ranges: list[str]


def build_vacation_matrix(
    year: int,
    vacations: list[VacationPeriod],
    rotation_deg: float = 40.0,
) -> dict[str, list[VacationMatrixCell]]:
    """Baut die Matrix (Bundesländer vertikal, Monate 1..12 horizontal) für das hintere Deckblatt."""
    if not (15.0 <= rotation_deg <= 60.0):
        raise ValueError("Neigungswinkel für die Matrix-Köpfe sollte zwischen 15° und 60° liegen.")

    matrix: dict[str, list[VacationMatrixCell]] = {}
    for state_code in BUNDESLAENDER:
        row: list[VacationMatrixCell] = []
        state_periods = [v for v in vacations if v.state.upper() == state_code]
        for month in range(1, 13):
            month_start = date(year, month, 1)
            if month == 12:
                month_end = date(year, 12, 31)
            else:
                month_end = date.fromordinal(date(year, month + 1, 1).toordinal() - 1)

            overlapping = [
                vp for vp in state_periods if vp.start <= month_end and vp.end >= month_start
            ]
            names = sorted({vp.name for vp in overlapping})
            ranges = [
                f"{max(vp.start, month_start).day:02d}.–{min(vp.end, month_end).day:02d}."
                for vp in overlapping
            ]
            row.append(
                VacationMatrixCell(
                    state=state_code,
                    month=month,
                    vacation_names=names,
                    date_ranges=ranges,
                )
            )
        matrix[state_code] = row
    return matrix
