from __future__ import annotations

import json
from datetime import date
from pathlib import Path

import requests

from kalenderdings.core.models import VacationPeriod
from kalenderdings.core.paths import get_app_data_dir, resource_path


class VacationProvider:
    """Lädt Schulferien aus lokalem Cache, eingebetteten Daten oder optional ferien-api.de."""

    API_URL = "https://ferien-api.de/api/v1/holidays"

    def __init__(self, cache_dir: Path | None = None) -> None:
        self.cache_dir = cache_dir or (get_app_data_dir() / "cache")
        self.cache_dir.mkdir(parents=True, exist_ok=True)

    def get_vacations(self, year: int, allow_online: bool = False) -> list[VacationPeriod]:
        cache_file = self.cache_dir / f"vacations_{year}.json"
        if cache_file.exists():
            return self._parse_json(cache_file.read_text(encoding="utf-8"))

        bundled_file = resource_path(f"data/vacations/vacations_{year}.json")
        if bundled_file.exists():
            return self._parse_json(bundled_file.read_text(encoding="utf-8"))

        if allow_online:
            try:
                resp = requests.get(f"{self.API_URL}/{year}", timeout=8)
                resp.raise_for_status()
                raw_items = resp.json()
                normalized = []
                for item in raw_items:
                    state = str(item.get("stateCode", "")).upper()
                    name = str(item.get("name", "")).strip().title()
                    start_str = str(item.get("start", ""))[:10]
                    end_str = str(item.get("end", ""))[:10]
                    if state and name and len(start_str) == 10 and len(end_str) == 10:
                        normalized.append(
                            {
                                "state": state,
                                "name": name,
                                "start": start_str,
                                "end": end_str,
                            }
                        )
                if normalized:
                    cache_file.write_text(
                        json.dumps(normalized, indent=2, ensure_ascii=False) + "\n",
                        encoding="utf-8",
                    )
                    return self._parse_items(normalized)
            except Exception:
                pass
        return []

    @classmethod
    def _parse_json(cls, raw: str) -> list[VacationPeriod]:
        return cls._parse_items(json.loads(raw))

    @staticmethod
    def _parse_items(items: list[dict[str, str]]) -> list[VacationPeriod]:
        result: list[VacationPeriod] = []
        for item in items:
            result.append(
                VacationPeriod(
                    state=item["state"].upper(),
                    name=item["name"],
                    start=date.fromisoformat(item["start"]),
                    end=date.fromisoformat(item["end"]),
                )
            )
        return result
