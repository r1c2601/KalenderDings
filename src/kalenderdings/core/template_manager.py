from __future__ import annotations

import json
import re
from pathlib import Path

from kalenderdings.core.models import CalendarTemplate, CustomEvent


def _slugify(value: str) -> str:
    slug = re.sub(r"[^a-zA-Z0-9_-]+", "_", value.strip().lower()).strip("_")
    return slug or "unnamed"


class TemplateManager:
    def __init__(self, base_dir: Path) -> None:
        self.templates_dir = base_dir / "templates"
        self.events_dir = base_dir / "events"
        self.templates_dir.mkdir(parents=True, exist_ok=True)
        self.events_dir.mkdir(parents=True, exist_ok=True)

    def save_template(self, template: CalendarTemplate, filename: str | None = None) -> Path:
        stem = _slugify(filename or template.name)
        target = self.templates_dir / f"{stem}.json"
        target.write_text(
            json.dumps(template.to_dict(), indent=2, ensure_ascii=False) + "\n",
            encoding="utf-8",
        )
        return target

    def load_template(self, filename: str) -> CalendarTemplate:
        path = self._resolve_json_path(self.templates_dir, filename)
        data = json.loads(path.read_text(encoding="utf-8"))
        return CalendarTemplate.from_dict(data)

    def list_templates(self) -> list[str]:
        return sorted(p.stem for p in self.templates_dir.glob("*.json"))

    def delete_template(self, filename: str) -> None:
        path = self._resolve_json_path(self.templates_dir, filename)
        path.unlink(missing_ok=True)

    def save_events(self, events: list[CustomEvent], list_name: str) -> Path:
        stem = _slugify(list_name)
        target = self.events_dir / f"{stem}.json"
        payload = {
            "name": list_name,
            "events": [e.to_dict() for e in events],
        }
        target.write_text(
            json.dumps(payload, indent=2, ensure_ascii=False) + "\n",
            encoding="utf-8",
        )
        return target

    def load_events(self, list_name: str) -> list[CustomEvent]:
        path = self._resolve_json_path(self.events_dir, list_name)
        payload = json.loads(path.read_text(encoding="utf-8"))
        raw_events = payload["events"] if isinstance(payload, dict) else payload
        return [CustomEvent.from_dict(item) for item in raw_events]

    def list_event_lists(self) -> list[str]:
        return sorted(p.stem for p in self.events_dir.glob("*.json"))

    @staticmethod
    def _resolve_json_path(folder: Path, name_or_file: str) -> Path:
        candidate = Path(name_or_file)
        if candidate.suffix == ".json":
            path = folder / candidate.name
        else:
            path = folder / f"{_slugify(name_or_file)}.json"
        if not path.exists():
            raise FileNotFoundError(f"Datei nicht gefunden: {path}")
        return path
