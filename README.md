# KalenderDings v1.3.1

Desktop-Kalendergenerator für **A4 bis A0** im ultrachicken Darkmode – mit eigenem **Flieger-Tauben-Logo (`kalenderdings.ico` + `kalenderpiep.png`)**, 3-Sekunden-Splashscreen, voll maximier- & ablegbarem **Photoshop-Studio**, Transparenz-/Frame-Effekten, Studio-Vorlagen und 14-Seiten-PDF.

## Hotfix v1.3.1 (Verlaufswerkzeug-Fix, Synchrone Farbfelder, Exakte KI-Feldgröße & Aufgeräumte Optionsleiste)
- **Verlaufswerkzeug repariert (`canvas_view.py`):** Ein Patch-Fehler hatte den Loslassen-Block in `_on_drag` statt `_on_release` gesetzt – ab sofort wird jeder aufgezogene lineare und radiale Verlauf beim Loslassen der Maustaste sofort sauber gerendert.
- **Farbfelder unten links 100 % synchron (`ps_toolbar.py`, `studio_window.py`):** Das Vordergrund-Farbfeld unten links steuert jetzt direkt die zentrale Vordergrundfarbe für **Pinsel, Fülleimer und Verlauf-Start**, das Hintergrund-Feld die **Verlaufs-Endfarbe** – inklusive kleinem **`⇄`**-Tauschknopf wie in Photoshop.
- **Exakte KI-Hintergrundbreite pro Seite (`main_window.py`):** Der KI-Generator im Hauptfenster erzeugt Motive jetzt exakt im Seitenverhältnis des jeweiligen Bildfelds (`compute_page_canvas_size`, also z. B. passend quer für das Deckblatt und Monats-Grids, hochkant für Rückseiten), sodass im Studio keine leeren Seitenränder mehr entstehen.
- **Aufgeräumte Optionsleiste & sichere Fenster-Mindestgröße (`ps_options_bar.py`, `studio_window.py`):** Vorlagen & Collage-Layouts sitzen jetzt platzsparend im kompakten **`✦ Vorlagen ▾`**-Menü, **`Verl. → Transp.`** ist klar ausgeschrieben, **`Verl.▾`** links deutlicher beschriftet und das Fenster verhindert zu schmales Zusammenschieben (`minsize 1120×680`).

## Neu in v1.3.0 (Füll-/Verlaufswerkzeug, Auswahl umkehren, Schnittmaske, Auto-Palette, Druck-Ampel & .ics)
- **Füll- & Verlaufswerkzeug (`G`, `fill_engine.py`):** Neue Werkzeug-Gruppe **`🪣 Füll.▾`** links – Linear- und Radial-Verlauf direkt per Mauslinie auf der Arbeitsfläche aufziehen (inkl. `→Tr.` für Farbe→Transparent) sowie Vollton-Fülleimer. Respektiert aktive Auswahlen exakt.
- **Auswahl umkehren (`Strg+Shift+I` / `⇄ Inv.`) & Copy/Paste (`Strg+C` / `Strg+V`):** Invertierte Auswahlen zeigen zusätzlich eine äußere Ameisenlinie (ideal für runde Buttons); `Strg+C` kopiert den ausgewählten Bereich, `Strg+V` fügt sowohl kopierte Auswahlen als auch Screenshots/Bilder direkt aus der Windows-Zwischenablage als neue Ebene ein.
- **Schnittmaske / Clipping Mask & Zusammenführen (`Strg+E`):** Per Rechtsklick eine Ebene (z. B. Foto) exakt in die darunterliegende Form oder Schrift einpassen (frei verschieb-/zoombar!) sowie Ebenen per `Strg+E` zusammenführen oder einzeln als transparentes PNG exportieren.
- **Mehrzeiliger Text, Auto-Palette, Vorher/Nachher & Ebenen-Cache:** Text-Editor mit Zeilenumbrüchen & Ausrichtung, 5-Farben-Auto-Palette aus dem Bild (`🎨 Palette`), Vorher/Nachher-Button im Filter-Labor (`👁 Original`), Doppelklick zum Umbenennen in der Ebenenliste und LRU-Ebenen-Cache für flüssige Performance.
- **Druck-Ampel (A4–A0), Beschnitt-/Spiral-Overlay & `.ics`-Import:** Live-DPI-Ampel im Hauptfenster (🟢/🟡/🔴), einblendbare 3-mm-Beschnitt- & Spiral-Lochzone (`Druck`-Haken im Studio) und direkter `.ics`-Terminimport im 3-Spalten-Termineditor.

## Hotfix v1.2.1 (Unbeschnittener Seiten-Hintergrund, `Entf` löscht Ebenen & PS-Ebenenleiste)
- **Kein Abschneiden mehr auf der Vorderseite (`studio_window.py`):** Bestehende Seitenbilder (z. B. breite Banner auf dem Hochkant-Deckblatt) werden im Studio unbeschnitten im Original-Seitenverhältnis eingepasst statt formatfüllend abgeschnitten.
- **`Entf` / `Backspace` wie gewohnt:** Löscht jetzt direkt die markierte Ebene (oder blendet bei aktiver Auswahl wie bisher den ausgewählten Bereich auf der Maske aus).
- **Schmalere PS-Ebenenleiste & `A`-Symbol links:** Extra Text-Button unter der Ebenenliste entfernt und durch **`＋`** (neue transparente Ebene über die komplette Arbeitsfläche, wie in Photoshop) ersetzt; alle Buttons noch schmaler in einer bündigen Reihe mit Mouseover-Tooltips. In der linken Werkzeugleiste steht jetzt das **`A`**-Symbol für Schreiben/Text.

## Neu in v1.2.0 (Filter-Labor, Alpha-Schlagschatten, Video-Frame & Direkt-Ebenen-Panel)
- **Direktes Ebenen-Panel (wie in Photoshop):** Klick direkt vorn auf das **Auge (`👁`/`○`)** schaltet jede Ebene sofort ein/aus; **Drag & Drop** verschiebt Ebenen per Maus direkt in der Liste. Darunter sitzt jetzt eine einzige, ultrakompakte Button-Reihe (`+🖼`, `+⬜`, `+T`, `⧉`, `🔒`, `🎭`, `🗑`) mit Mouseover-Tooltips.
- **Mehr Platz für die Vorschau im Hauptfenster:** Der rechte Studio-Block im Kalender-Generator wurde verschlankt, sodass die Live-Vorschau spürbar mehr Raum bekommt.
- **Echter Alpha-Schlagschatten & Verlaufs-Winkel (`Effekte`-Tab):** Konturgenauer Schlagschatten jetzt auch für **freigestellte PNGs, Masken und Formen** – mit Versatz (`X`/`Y`), Weichzeichnung (`Weich`), Farbe (`🎨`) und Deckkraft. Verlaufsüberlagerungen unterstützen jetzt beliebige **Winkel (`0°–360°`)**.
- **Farb- & Filter-Labor (`Farbe`-Tab, `filter_lab.py`):** Tonwertkorrektur / Gradation (**Schwarzpunkt / Gamma / Weißpunkt**), **Weißabgleich** (Temperatur & Tönung), **Weichzeichner (Gaussian Blur)** und **Schärfen (Unsharp Mask)** – komplett zerstörungsfrei und in `.kdsd` speicherbar.
- **🎬 Frame aus Video ziehen (`📁 Datei ▾`, `video_frame.py`):** Video öffnen, per Zeitleiste oder Einzelbild-Tasten (`−5s`, `−1s`, `−1 Fr`, `+1 Fr`, `+1s`, `+5s`) zur perfekten Stelle spulen und den Frame in voller Auflösung direkt als neue Bild-Ebene übernehmen (nutzt lokal vorhandenes `ffmpeg`, damit die EXE schlank bleibt).

## Hotfix v1.1.3 (Präzisions-Radiergummi & sauberer Format-/Hintergrund-Abgleich)
- **Pixelgenauer Radiergummi (auch auf gedrehten, geneigten & schattierten Ebenen):**
  - Exaktes inverses Rotations- & Skew-Mapping (`LayerEngine.map_canvas_points_to_layer_local`) rechnet Mauspositionen exakt auf die unrotierte Masken-Ebene um.
  - Der weiche Pinsel-/Radiererrand bleibt jetzt **innerhalb** des angezeigten Cursor-Kreises (kein Überstrahlen mehr), feineres Strich-Spacing, hochauflösende Masken im exakten Seitenverhältnis der Ebene und sofortige Einzelklick-Vorschau.
- **Kein altes 4:3-Format & kein übersehenes KI-Bild mehr:**
  - KI- & Zwischenablage-Bilder bekommen eindeutige Dateinamen (getrennt nach Vorder-/Rückseite), damit das Studio jedes neue Bild sofort erkennt.
  - Beim Öffnen gleicht das Studio ältere gespeicherte Projekte automatisch an das aktuelle Kalender-Seitenformat (z. B. DIN Hochkant) an.
  - Der **Entfernen**-Button im Hauptfenster löscht jetzt auch das gespeicherte Studio-Projekt dieser Seite sauber mit.

## Neu in v1.1.2 (Exaktes Kalender-Format, Freies Studio, Adobe-Shortcuts & Gruppierte Toolbar)
- **Automatisches Kalender-Seitenformat im Studio:** Öffnest du das Studio aus dem Hauptfenster, startet die Arbeitsfläche exakt im Seitenverhältnis des jeweiligen Bildfelds (z. B. DIN Hochkant bei A2/A3-Rückseiten, 65 % beim Deckblatt, 47 % beim Monats-Grid, 30 % beim Spaltenkalender) – inkl. dynamischer Vorschau & Export ohne Beschnitt.
- **Hoch/Quer & Freies Studio:** Neuer **`⇄ H/Q`**-Button oben, **`📁 Datei ▾ → ✨ Neue freie Arbeitsfläche…`** (Presets & eigene Pixelmaße) sowie **`🎨 Freies Studio`** im Hauptfenster zum freien Bilderbasteln ohne Kalender-Bindung.
- **Adobe-Shortcuts & `⌨ Shortcuts`-Popup:** `Strg+T` (Frei transformieren, `Enter`=OK, `Esc`=Abbrechen), `Strg+J` (Duplizieren), `Strg+D` (Auswahl aufheben), `Strg+0/1/+/-` (Zoom), `Strg+Shift+Z` (Redo), `X` (Masken-Modus tauschen) – komplett nachschlagbar über den neuen **`⌨ Shortcuts`**-Button unten links.
- **Proportionales Skalieren & Gruppierte Toolbar:** Ecken skalieren standardmäßig proportional (`Shift` + Ecke = frei verformen); linke Werkzeugleiste kompakt gruppiert (`Ausw.▾`, `Freist.▾`, `Form▾` inkl. Rechteck & Kreis/Ellipse).
- **Smart Guides, Mini-HUD & Rechtsklick-Menü:** Sichtbare Mittelachsen beim Einrasten, Live-Winkel/Pixel-Badge am Cursor, Rechtsklick-Kontextmenü direkt auf der Arbeitsfläche und kompakte Fußleiste.

## Neu in v1.1.1 (Word-Zoom, Dreh-Anfasser + Neigen & Seitenbild-Mitnahme)
- **Word-Stil Zoom-Schieberegler am unteren Rand (25 % – 300 %)** mit automatischen Scrollbalken und Leertaste+Ziehen (Pan).
- **Runder Dreh-Anfasser** (`Shift` = 15°-Raster) + **Neigen X / Y (°)** (`-45°` bis `+45°`).
- **Automatische Hintergrund-Mitnahme** aus dem Kalender-Designer als gesperrte unterste Ebene (`Seiten-Hintergrund`).

## Neu in v1.1.0 (KI-Updates, KI-BG als Ebene & Photoshop2go Paket B Teil 1)
- **Aktualisierte KI-Anbieter & sichere Header-Auth:** Pollinations.ai bleibt kostenloser Standard; Google Gemini / Imagen nutzt jetzt standardmäßig `imagen-4.0-fast-generate-001` (inkl. automatischer Migration alter Einstellungen), unterstützt zusätzlich native `gemini-*`-Bildmodelle über `:generateContent` und sendet den API-Key sicher im HTTP-Header (`x-goog-api-key`) statt in der URL.
- **KI-Hintergrund als echte, bearbeitbare Ebene:** Über **✦ KI-BG** erzeugte Bilder werden direkt als unterste Bild-Ebene (`KI-Hintergrund`) angelegt – voll verschiebbar, skalierbar, maskierbar, mit Farbfiltern und Deckkraft.
- **Klick ins Leere hebt Markierung auf:** Ein Klick auf die dunkle Fläche neben dem Blatt oder auf leere Transparenz (sowie `Esc`) blendet sofort alle Auswahlrahmen und Anfasser aus.
- **Auswahlwerkzeuge (`M` Rechteck, `U` Ellipse, `L` Lasso) + weiche Kante:** Bereiche aufziehen und zerstörungsfrei per `Entf` ausblenden oder über **🎭 Nur Ausw.** freistellen.
- **Kopierstempel (`S`):** `Alt`+Klick setzt die Quelle, Ziehen stempelt Pixel weich auf eine zerstörungsfreie Arbeitskopie.
- **Ebenenstile (`Effekte`-Tab):** Kontur (Stroke), Äußerer Schein (Outer Glow) und Verlaufsüberlagerung für Texte, Formen und freigestellte Motive – komplett in `.kdsd` speicherbar.

## Hotfix v1.0.1 (Praxis-Fixes aus deinem Test)
- **Kein Abschneiden mehr bei Text & neuen Fotos:** Exakter `textbbox`-Offset verhindert abgeschnittene Unterlängen/Zahlen; neue Fotos über `+Foto` werden im Original-Seitenverhältnis (`height_rel=None`) ohne Zwangs-Crop eingefügt.
- **Photoshop-Durchklicken durch transparente Bereiche:** Pixel-genauer Alpha-Hit-Test (`hit_test_layers`) klickt durch leere Rahmen-Mitten und transparente PNG-Ecken direkt auf Text oder Fotos darunter.
- **Präziser, kreisrunder & direkt einstellbarer Pinsel/Radierer:** Exakte X/Y-Kompensation (auch auf schmalen Textfeldern exakt so groß wie der Live-Kreis am Mauszeiger), Größen-Spinbox `Ø:` direkt oben in der Optionsleiste, Live-px-Wert im Tab `Pinsel` sowie Größenänderung per Mausrad und `+`/`-`.

## Neu in v1.0.0 (Photoshop2go Paket A + `.kdsd` / `.kdgd`)
- **Präzisions-Positionierung & Komfort:**
  - **8 echte Zieh-Anfasser** (Ecken + Kanten) für Fotos, Rahmen und Textfelder (inkl. Live-Skalierung der Schriftgröße).
  - **`Strg` + Mausziehen** = Feinmodus (1/5 Zeitlupe), **`Alt` + Mausziehen** = stufenlos ohne Einrasten, aktive Ebene hat beim Klicken Vorrang.
  - **Pfeiltasten (`← ↑ → ↓`)** = 1 px Feinschubsen (`Shift` + Pfeile = 10 px), **0,1-%-Eingabefelder**, **Doppelklick auf Text** und **Live-Vorschau beim Tippen**.
- **Eigene portable Projektformate (ZIP-Container):**
  - **`*.kdsd` (Studio-Einzelmotiv):** Speichert alle Ebenen, Masken, Mal-Ebenen, Schriftarten, Originalbilder und `preview.png` 100 % portabel in einer Datei. Plus Flach-Export als `.png`, `.jpg`, `.webp`, `.pdf`.
  - **`*.kdgd` (Gesamt-Kalender):** Bündelt das gesamte Jahr (Format, Region, Termine, Vorder- & Rückseiten inkl. aller bearbeitbaren Studio-Projekte) in einer einzigen Datei.
- **Photoshop2go Stufe 1:**
  - **Zerstörungsfreie Ebenenmasken** (`+ Maske`, `Invert.`, `Maske ✕`), **Pinsel (`B`) & Radiergummi (`E`)** mit Größe, Härte, Deckkraft und eigenen transparenten Mal-Ebenen.
  - **System-Schriftarten-Dropdown** für Text-Ebenen.

## Highlights aus v0.9.0
- **Photoshop-Schachbrett ab Start:** Neue Studio-Blätter starten ab sofort automatisch auf transparentem Hintergrund (klassisches Schachbrettmuster in der Vorschau, verlustfreies RGBA-PNG beim Export).
- **Echte Rückseiten für jedes Kalenderblatt (Duplex):** Im Hauptfenster direkt zwischen **📄 Vorderseite** und **🔁 Rückseite** umschalten – mit 6 wählbaren Varianten (global oder pro Monat):
  - *Leer / Weiß (Duplex-Schutz)*, *Notizen & Ziele (Liniert)*, *Kariert (5mm-Karo)*, *Punktraster (Bullet-Journal)*, *Monats-Übersicht & Checkliste* (zeigt automatisch Feiertage & eigene Termine des Monats + To-do-Kästchen) und *Frei gestaltbar* (eigenes Foto, KI-Bild oder eigenes Studio-Projekt).
- **40°-Schulferien-Matrix „vorne drauf“:** Die Ferien-Matrix liegt jetzt auf einer echten **Sichtseite (Vorderseite)** – wahlweise direkt nach dem Deckblatt oder vorne auf dem Schlussblatt, statt verdeckt an der Wand.

## Highlights aus v0.8.2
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
