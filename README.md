# KalenderDings v0.5.0

Desktop-Kalendergenerator für **A4 bis A0** im ultrachicken Darkmode – mit **Ebenen- & Collage-Studio**, zentralen **⚙-Einstellungen** (inkl. Firefox-Stil KI-Konfigurator), 3-Spalten-Termineditor, druckfertigem PDF-Export und 40°-Schulferien-Matrix.

## Neu in v0.5.0
- **Ultrachic Darkmode:** Tiefes Midnight-Obsidian mit Türkis- und Koralle-Akzenten sowie 3×4-Monats-Pills.
- **Zentrales Zahnrad (`⚙`) in Hauptfenster & Studio (5 Rubriken):**
  1. **Allgemein & Pfade** (Standardwerte & Datenordner)
  2. **KI-Anbieter (Firefox-Stil):** Pollinations (frei), **Google Gemini / Imagen**, OpenAI, fal.ai, **Hugging Face**, lokales ComfyUI + **`+ Hinzufügen`** (OpenAI-kompatible API, URL-Vorlage, Browser-Brücke).
  3. **Druck & PDF** (installierte Windows-Drucker, Beschnitt, Schnittmarken, 40°-Matrix).
  4. **Collage & Freistellen:** Nativ eingebauter **Offline-Zauberstab** (schlanke EXE), optional **remove.bg API** oder optionales lokales **`rembg`**.
  5. **Kurzanleitung** direkt in der App.
- **Collage & Ebenen-Studio:** Ebenen (Sichtbar, Deckkraft, Mischmodi, Position, Größe, Drehung, Text- & Polaroid-Ebenen), interaktives **Zuschneiden**, **Zauberstab-Freistellen**, **Pipette (Colorpicker)** direkt auf der Vorschau und **Offline-Texturen** (Aquarellpapier, Leinen, Holz, Schiefer, Beton, Soft-Bokeh).

## Build als Windows-EXE
1. Inhalt des Ordners `KalenderDings/` auf GitHub hochladen.
2. Unter **Actions → Build KalenderDings EXE → Run workflow** starten (optional Haken `include_local_rembg` setzen, Standard `false` für schlanke EXE).
3. Das Artefakt `KalenderDings-Windows-EXE` herunterladen und `KalenderDings.exe` per Doppelklick starten.
