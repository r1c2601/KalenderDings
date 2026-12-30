# KalenderDings v0.8.2

Desktop-Kalendergenerator für **A4 bis A0** im ultrachicken Darkmode – mit eigenem **Flieger-Tauben-Logo (`kalenderdings.ico` + `kalenderpiep.png`)**, 3-Sekunden-Splashscreen, voll maximier- & ablegbarem **Photoshop-Studio**, Transparenz-/Frame-Effekten, Studio-Vorlagen und 14-Seiten-PDF.

## Hotfix v0.8.2
- **Studio-Startfehler behoben:** Falsch übergebenes Keyword-Argument in `PSToolbar(...)` entfernt, wodurch Toolbar, Arbeitsfläche und rechtes Dock jetzt wieder vollständig erscheinen.
- **Automatische Bildschirm-Anpassung:** Hauptfenster und Studio passen ihre Startgröße jetzt automatisch an die Bildschirmauflösung/DPI-Skalierung an, sodass rechts keine Buttons mehr abgeschnitten werden.
- **Neuer Signatur-Test:** Prüft alle Studio-Konstruktor-Aufrufe automatisch in `pytest`.

## Neu in v0.8.1
- **Transparenter Hintergrund (Photoshop-Schachbrett):** Im Tab `BG / KI` über `🏁 Transp.` oder das Textur-Dropdown wählbar. Zeigt im Studio das klassische Schachbrettmuster und exportiert verlustfrei als echtes **RGBA-PNG** – sodass im Kalender-PDF die Seitenfarbe nahtlos durchscheint.

## Highlights seit v0.8.0
- **Eigene Logos nativ eingebaut:**
  - `kalenderdings.ico` (Multi-Size 16–256 px) für die Windows-EXE, Taskleiste & Fensterleiste.
  - `kalenderpiep.png` (transparentes Maskottchen) für den 3-Sekunden-Start-Splashscreen und den App-Header.
- **Voll aufspann- & ablegbares Studio-Fenster:**
  - Eigenständiges Fenster mit Minimieren (`_`), Maximieren (`□`), Vollbild (`F11`) und freiem Verschieben auf den zweiten Monitor.
- **Kompakte, beschriftete Photoshop-Toolbar links (`ps_toolbar.py`):**
  - Kleinere Tasten mit klarer Kurzbeschriftung (*Schieben, Foto, Leere, Schnitt, Stab, Auto, Text, Pipette, Reset*) + Shortcuts (`V, O, N, C, W, A, T, I`) + Farbfelder.
- **Leere Ebene + Transparenz- & Frame-Effekte (`layer_engine.py`, `ps_right_dock.py`):**
  - **`+ Leere Ebene` (`N`):** Transparente Arbeits-, Rahmen- oder Bauchbinden-Ebene.
  - **Frame-Stile:** *Kein Rahmen*, *Klassisch*, *Doppelrahmen/Passepartout*, *Milchglas-Karte (Glass)*, *Polaroid*.
  - **Transparenzeffekte:** Abgerundete Ecken, weiche Kanten/Vignette (Feather), Füll-Transparenz & einstellbarer Schlagschatten.
- **Studio-Vorlagen & Komfort-Werkzeuge:**
  - 6 1-Klick-Studio-Vorlagen (*Magazin-Cover, Polaroid-Pinnwand, Minimal-Galerie, Milchglas-Karte, 3er-Streifen, Bauchbinde & Titel*).
  - **Farb-Tab** (Helligkeit, Kontrast, Sättigung, Schwarzweiß, Sepia), **Spiegeln (H/V)**, **90° drehen**, **Ausrichten**, **Ebene duplizieren (`Strg+D`)**, **Ebene sperren (`🔒`)**, **Redo (`Strg+Y`)**, **Zoom** & **Drittel-Hilfslinien**.

## Build als Windows-EXE
1. Inhalt des Ordners `KalenderDings/` auf GitHub hochladen.
2. Unter **Actions → Build KalenderDings EXE → Run workflow** starten.
3. Das Artefakt `KalenderDings-Windows-EXE` herunterladen und `KalenderDings.exe` per Doppelklick starten.
