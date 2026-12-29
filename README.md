# KalenderDings v0.6.0

Desktop-Kalendergenerator für **A4 bis A0** im ultrachicken Darkmode – jetzt mit **interaktivem Maus-Ebenen-Studio**, **Projekt-Speicherung pro Monat**, **echtem PDF-Deckblatt (14 Seiten)** und **Spalten-/Familienkalender-Layout**.

## Neu in v0.6.0
- **Interaktive Maus-Steuerung im Ebenen-Studio (`gui/studio/`):**
  - Ebenen direkt auf der Vorschau anklicken (türkiser Auswahlrahmen) und per **Drag & Drop** verschieben (inkl. sanftem Einrasten in der Mitte).
  - **Mausrad:** Größe stufenlos anpassen • **Shift + Mausrad:** Ebene drehen • **`Strg+Z`:** Rückgängig-Verlauf.
  - Atomar aufgeteilt in `studio_window.py`, `canvas_view.py`, `layer_panel.py`, `bg_panel.py` und `crop_dialog.py`.
- **Ebenen-Projekte bleiben bearbeitbar (`core/renderer/project_store.py`):**
  - Beim Übernehmen wird neben dem druckfertigen JPG auch das komplette Ebenen-Projekt als JSON unter `%LOCALAPPDATA%\KalenderDings\projects\` gesichert und beim nächsten Öffnen exakt wiederhergestellt.
- **PDF-Ausbau (bis zu 14 Seiten):**
  - **Echtes Deckblatt (Seite 1):** Über `★ 00 DECKBLATT` im Hauptfenster mit eigenem Titel, Titelbild oder Collage gestaltbar.
  - **Zweites PDF-Layout (`Spalten- / Familienkalender`):** 1..31 vertikal als übersichtliche Zeilen mit Wochenend-/Feiertagsfarben, eigenen Terminen und 3 freien Schreibspalten.

## Build als Windows-EXE
1. Inhalt des Ordners `KalenderDings/` auf GitHub hochladen.
2. Unter **Actions → Build KalenderDings EXE → Run workflow** starten.
3. Das Artefakt `KalenderDings-Windows-EXE` herunterladen und `KalenderDings.exe` per Doppelklick starten.
