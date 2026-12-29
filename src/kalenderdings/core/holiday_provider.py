from __future__ import annotations

from datetime import date, timedelta

BUNDESLAENDER: dict[str, str] = {
    "BW": "Baden-Württemberg",
    "BY": "Bayern",
    "BE": "Berlin",
    "BB": "Brandenburg",
    "HB": "Bremen",
    "HH": "Hamburg",
    "HE": "Hessen",
    "MV": "Mecklenburg-Vorpommern",
    "NI": "Niedersachsen",
    "NW": "Nordrhein-Westfalen",
    "RP": "Rheinland-Pfalz",
    "SL": "Saarland",
    "SN": "Sachsen",
    "ST": "Sachsen-Anhalt",
    "SH": "Schleswig-Holstein",
    "TH": "Thüringen",
}


def easter_sunday(year: int) -> date:
    """Gaußsche Osterformel für den gregorianischen Kalender."""
    a = year % 19
    b = year // 100
    c = year % 100
    d = b // 4
    e = b % 4
    f = (b + 8) // 25
    g = (b - f + 1) // 3
    h = (19 * a + b - d - g + 15) % 30
    i = c // 4
    k = c % 4
    el = (32 + 2 * e + 2 * i - h - k) % 7
    m = (a + 11 * h + 22 * el) // 451
    month = (h + el - 7 * m + 114) // 31
    day = ((h + el - 7 * m + 114) % 31) + 1
    return date(year, month, day)


class HolidayProvider:
    def get_holidays(self, year: int, state: str = "SN") -> dict[date, str]:
        state_code = state.upper()
        if state_code not in BUNDESLAENDER:
            raise ValueError(f"Unbekanntes Bundesland: {state}")

        easter = easter_sunday(year)
        holidays: dict[date, str] = {
            date(year, 1, 1): "Neujahr",
            easter - timedelta(days=2): "Karfreitag",
            easter + timedelta(days=1): "Ostermontag",
            date(year, 5, 1): "Tag der Arbeit",
            easter + timedelta(days=39): "Christi Himmelfahrt",
            easter + timedelta(days=50): "Pfingstmontag",
            date(year, 10, 3): "Tag der Deutschen Einheit",
            date(year, 12, 25): "1. Weihnachtsfeiertag",
            date(year, 12, 26): "2. Weihnachtsfeiertag",
        }

        if state_code in {"BW", "BY", "ST"}:
            holidays[date(year, 1, 6)] = "Heilige Drei Könige"
        if state_code in {"BE", "MV"}:
            holidays[date(year, 3, 8)] = "Internationaler Frauentag"
        if state_code in {"BW", "BY", "HE", "NW", "RP", "SL"}:
            holidays[easter + timedelta(days=60)] = "Fronleichnam"
        if state_code == "BY":
            holidays[date(year, 8, 15)] = "Mariä Himmelfahrt"
        if state_code == "TH":
            holidays[date(year, 9, 20)] = "Weltkindertag"
        if state_code in {"BB", "HB", "HH", "MV", "NI", "SH", "SN", "ST", "TH"}:
            holidays[date(year, 10, 31)] = "Reformationstag"
        if state_code in {"BW", "BY", "NW", "RP", "SL"}:
            holidays[date(year, 11, 1)] = "Allerheiligen"
        if state_code == "SN":
            nov_22 = date(year, 11, 22)
            offset = (nov_22.weekday() - 2) % 7
            holidays[nov_22 - timedelta(days=offset)] = "Buß- und Bettag"

        return dict(sorted(holidays.items()))
