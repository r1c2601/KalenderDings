from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from kalenderdings.core.holiday_provider import BUNDESLAENDER
from kalenderdings.core.models import VacationPeriod


@dataclass
class VacationMatrixCell:
    state: str
    month: int
    vacation_names: list[str]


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
            names = sorted(
                {
                    vp.name
                    for vp in state_periods
                    if vp.start <= month_end and vp.end >= month_start
                }
            )
            row.append(VacationMatrixCell(state=state_code, month=month, vacation_names=names))
        matrix[state_code] = row
    return matrix
