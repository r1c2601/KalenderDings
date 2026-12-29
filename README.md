# KalenderDings

Kalendergenerator für **A4 bis A0** (Hoch- und Querformat, ein-/zweiseitig, Spiralbindung, Beschnittzugabe) als sauberes Python-Repository.

## Features
- **Formate:** A4, A3, A2, A1, A0 (A5 bewusst ausgeschlossen).
- **Vorlagen & Terminlisten:** Wiederverwendbare JSON-Vorlagen (`TemplateManager`) und 3-Spalten-Termine (`Name` optional, `Ereignis`, `Datum`, jährlich wiederkehrend).
- **Feiertage & Ferien-Matrix:** Bundesweite und bundeslandspezifische Feiertage (inkl. Buß- und Bettag in SN) sowie Datenmodell & Renderer für die **40°-Ferienmatrix** auf der Innenseite des hinteren Deckblatts.
- **KI-Bildgenerierung (BYOK + Frei):** Modularer Provider-Layer mit `Pollinations` (ohne Key), `OpenAI (DALL-E 3)`, `fal.ai (Flux)` und lokalem `ComfyUI / WebUI`, plus **Prompt-Builder** mit Safe-Zones & Stil-Konsistenz.
- **Export:** Print-Ready PDF (mit `reportlab`, inkl. Beschnitt & Schnittmarken) und Bild-Compositing/Vorschau (mit `Pillow`).

## Installation & Nutzung
```bash
python -m venv .venv
source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -e ".[pdf,dev]"
pytest
kalenderdings --help
```
