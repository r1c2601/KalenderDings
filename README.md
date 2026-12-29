# KalenderDings v0.7.0

Desktop-Kalendergenerator für **A4 bis A0** im ultrachicken Darkmode – mit **Photoshop-inspiriertem Ebenen-Studio**, zentralen **⚙-Einstellungen** (Firefox-Stil KI-Konfigurator), **14-Seiten-PDF** (Deckblatt + 12 Monate Grid/Spalten + 40°-Ferienmatrix) und 3-Spalten-Termineditor.

## Neu in v0.7.0 – Photoshop-Look & Feel im Studio
- **Schmale vertikale Photoshop-Toolbar links (`ps_toolbar.py`, 54 px):**
  - Kein breiter Dateipicker mehr – maximaler Platz für die Arbeitsfläche!
  - Werkzeuge mit Hover-Tooltips & echten Shortcuts: **`V`** Verschieben, **`O`** Fotos platzieren, **`C`** Zuschneiden, **`W`** Zauberstab, **`A`** Auto-Freistellen, **`T`** Text, **`I`** Pipette, **`↺`** Original.
  - Unten klassische **Vordergrund- & Hintergrund-Farbfelder** (direkt anklickbar).
- **Horizontale Photoshop-Optionsleiste oben (`ps_options_bar.py`):**
  - Aktives Werkzeug-Badge, 1-Klick-Layout-Presets, Rahmen/Schatten/Polaroid, `↶ Strg+Z` und `⚙`.
- **Rechtes Photoshop-Dock (`ps_right_dock.py`):**
  - Oben kompakte Tabs (**Eigenschaften**, **Hintergrund/Texturen**, **KI-BG**).
  - Unten das klassische **Ebenen-Panel** mit Mischmodus + Deckkraft-Regler direkt oben und Mini-Fussleiste (`+🖼`, `+T`, `👁`, `▲`, `▼`, `🗑`).
- **Arbeitsfläche mit 4 Eckanfassern (`canvas_view.py`):**
  - Dunkler Workspace, türkiser Auswahlrahmen mit 4 Eckanfassern, Drag & Drop, Mausrad-Größe & Shift+Rad-Drehung.

## Build als Windows-EXE
1. Inhalt des Ordners `KalenderDings/` auf GitHub hochladen.
2. Unter **Actions → Build KalenderDings EXE → Run workflow** starten.
3. Das Artefakt `KalenderDings-Windows-EXE` herunterladen und `KalenderDings.exe` per Doppelklick starten.
