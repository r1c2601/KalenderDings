# KalenderDings v0.4.0

Desktop-Kalendergenerator für **A4 bis A0** (Hoch- und Querformat, ein-/zweiseitig, Spiralbindung, Beschnittzugabe) – direkt als Windows-EXE über GitHub Actions baubar.

## Features
- **Desktop-GUI beim Doppelklick:** Modernes dunkles Layout mit Konfiguration links, Live-Vorschau in der Mitte und KI-Bildassistent rechts.
- **Druckfertiges PDF-Layout:** Echtes Monats-Grid (Mo–So + KW), Wochenend- & Feiertags-Hervorhebung, Bildbereich mit Spiral-Sicherheitszone, Beschnittzugabe & Schnittmarken, Notizbereich und eigene Termine.
- **40°-Schulferien-Matrix (Rückseite):** Alle 16 Bundesländer vertikal, 12 Monate horizontal mit um 40° geneigten Spaltenköpfen, farbcodierten Ferienblöcken und Legende.
- **Eigene Termine (3-Spalten-Editor):** `Name` (optional), `Ereignis` (Pflicht), `Datum` (Tag, Monat, optional jährlich wiederkehrend) – dauerhaft gespeichert in `%LOCALAPPDATA%\KalenderDings`.
- **Vorlagen-Manager:** Komplette Kalender-Konfigurationen speichern, laden und für Folgejahre wiederverwenden.
- **Collage-Generator (2–6 Fotos):** 6 Layouts (2×2, 1 Groß + 2 Klein, 3er-Streifen, 2×3, Polaroid-Look), frei wählbare Reihenfolge, Rahmen/Abstand, Zuschnitt-Fokus (Mitte/Oben/Unten) und optionaler KI-Hintergrund.
- **KI-Bildgenerierung (Frei + BYOK):** Pollinations.ai (kostenlos ohne Key), OpenAI, fal.ai/Flux, lokales ComfyUI sowie Laden eigener Fotos pro Monat.

## Build als Windows-EXE
1. Inhalt des Ordners `KalenderDings/` auf GitHub hochladen.
2. Unter **Actions → Build KalenderDings EXE → Run workflow** starten.
3. Das Artefakt `KalenderDings-Windows-EXE` herunterladen und `KalenderDings.exe` per Doppelklick starten.
