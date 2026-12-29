from __future__ import annotations

import calendar
from datetime import date

from kalenderdings.core.holiday_provider import HolidayProvider
from kalenderdings.core.models import CalendarTemplate, CustomEvent, DayEntry, VacationPeriod


class CalendarEngine:
    WEEKDAYS_DE = ("Mo", "Di", "Mi", "Do", "Fr", "Sa", "So")

    def __init__(self, holiday_provider: HolidayProvider | None = None) -> None:
        self.holiday_provider = holiday_provider or HolidayProvider()

    def build_month(
        self,
        year: int,
        month: int,
        template: CalendarTemplate,
        custom_events: list[CustomEvent] | None = None,
        vacations: list[VacationPeriod] | None = None,
        compact_events: bool = False,
    ) -> list[DayEntry]:
        if not (1 <= month <= 12):
            raise ValueError(f"Ungültiger Monat: {month}")

        events = custom_events or []
        state_vacations = [
            v for v in (vacations or []) if v.state.upper() == template.primary_state.upper()
        ]
        holidays = (
            self.holiday_provider.get_holidays(year, template.primary_state)
            if template.show_holidays
            else {}
        )

        days_in_month = calendar.monthrange(year, month)[1]
        entries: list[DayEntry] = []

        for day in range(1, days_in_month + 1):
            current = date(year, month, day)
            weekday = current.weekday()
            matched_labels = [
                ev.format_label(compact=compact_events)
                for ev in events
                if ev.matches_date(current)
            ]
            vacation_name = None
            if template.show_school_holidays:
                for vp in state_vacations:
                    if vp.start <= current <= vp.end:
                        vacation_name = vp.name
                        break

            entries.append(
                DayEntry(
                    date=current,
                    weekday_short=self.WEEKDAYS_DE[weekday],
                    iso_week=current.isocalendar().week,
                    is_weekend=weekday >= 5,
                    holiday_name=holidays.get(current),
                    school_vacation_name=vacation_name,
                    custom_events=matched_labels,
                )
            )
        return entries

    def build_year(
        self,
        year: int,
        template: CalendarTemplate,
        custom_events: list[CustomEvent] | None = None,
        vacations: list[VacationPeriod] | None = None,
        compact_events: bool = False,
    ) -> dict[int, list[DayEntry]]:
        return {
            month: self.build_month(
                year=year,
                month=month,
                template=template,
                custom_events=custom_events,
                vacations=vacations,
                compact_events=compact_events,
            )
            for month in range(1, 13)
        }
