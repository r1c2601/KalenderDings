from __future__ import annotations

import tkinter as tk
from collections.abc import Callable
from tkinter import ttk

from kalenderdings.gui.theme import PALETTE, apply_ultrachic_theme

CANVAS_PRESETS: dict[str, tuple[int, int]] = {
    "DIN Hochkant (A4–A0)": (1131, 1600),
    "DIN Querformat (A4–A0)": (1600, 1131),
    "4:3 Querformat (Klassisch)": (1600, 1200),
    "3:4 Hochkant": (1200, 1600),
    "16:9 Breitbild / Banner": (1600, 900),
    "1:1 Quadrat (Social / Icon)": (1400, 1400),
}

SHORTCUT_GROUPS: list[tuple[str, list[tuple[str, str]]]] = [
    (
        "Werkzeuge (Adobe-Stil)",
        [
            ("V", "Schieben / Auswählen (Klick ins Leere hebt Auswahl auf)"),
            ("M", "Auswahl-Gruppe (Rechteck / Ellipse)"),
            ("L", "Freihand-Lasso-Auswahl"),
            ("W", "Zauberstab-Freistellen (Klick ins Bild)"),
            ("B", "Pinsel (Mal-Ebene oder Ebenenmaske)"),
            ("E", "Radiergummi (zerstörungsfrei über Maske)"),
            ("S", "Kopierstempel (Alt+Klick = Quelle setzen)"),
            ("G", "Füll- & Verlaufswerkzeug (Linie ziehen = Verlauf, Klick = Füllen)"),
            ("O", "Foto(s) einfügen (unbeschnitten)"),
            ("N", "Form / Leere Ebene hinzufügen"),
            ("T", "Text-Ebene hinzufügen (Doppelklick = bearbeiten)"),
            ("C", "Foto zuschneiden"),
            ("I", "Pipette (Farbe aufnehmen)"),
            ("X", "Im Masken-Modus: Ausblenden ↔ Einblenden tauschen"),
        ],
    ),
    (
        "Transformieren, Ebenen & Auswahl",
        [
            ("Strg + T", "Frei transformieren (Enter = OK, Esc = Abbrechen)"),
            ("Ecke ziehen", "Proportional skalieren (Seitenverhältnis bleibt fest)"),
            ("Shift + Ecke", "Frei verformen / Seitenverhältnis lösen"),
            ("Dreh-Knopf", "Frei drehen (Shift = 15°-Raster)"),
            ("Strg + Ziehen", "Präzisions-Feinmodus (1/5 Zeitlupe)"),
            ("Alt + Ziehen", "Stufenlos verschieben ohne Mittel-Einrasten"),
            ("Pfeiltasten", "1 px fein verschieben (Shift + Pfeil = 10 px)"),
            ("Strg + J", "Aktive Ebene duplizieren"),
            ("Strg + D", "Aktive Auswahl (Ameisenlinie) aufheben"),
            ("Strg + Shift + I", "Auswahl umkehren (z. B. für runde Buttons)"),
            ("Strg + C / Strg + V", "Auswahl kopieren / Bild aus Zwischenablage als Ebene einfügen"),
            ("Strg + E", "Aktive Ebene mit darunterliegender Ebene zusammenführen"),
            ("Entf / Backspace", "Aktive Auswahl ausblenden oder markierte Ebene löschen"),
            ("Rechtsklick", "Kontextmenü direkt auf der Arbeitsfläche"),
        ],
    ),
    (
        "Ansicht, Zoom & Verlauf",
        [
            ("Strg + Z", "Rückgängig"),
            ("Strg + Shift + Z / Y", "Wiederherstellen"),
            ("Strg + 0", "Arbeitsfläche einpassen"),
            ("Strg + 1", "Ansicht 100 %"),
            ("Strg + + / −", "Zoom rein / raus (auch Strg + Mausrad)"),
            ("Leertaste + Ziehen", "Gezoomte Arbeitsfläche verschieben (Pan)"),
            ("Mausrad (Pinsel/Radier)", "Pinsel-/Radierer-Durchmesser ändern (auch + / −)"),
            ("F11 / Esc", "Vollbild umschalten / Auswahl oder Modus beenden"),
        ],
    ),
]


class ShortcutsDialog(tk.Toplevel):
    """Kompaktes Popup mit allen Adobe-kompatiblen Tastenkürzeln & Maus-Modifikatoren."""

    def __init__(self, parent: tk.Misc) -> None:
        super().__init__(parent)
        self.title("KalenderDings Studio – Tastenkürzel & Bedienung")
        self.geometry("620x560")
        self.minsize(520, 420)
        self.transient(parent)
        apply_ultrachic_theme(self)

        outer = ttk.Frame(self, padding=14)
        outer.pack(fill=tk.BOTH, expand=True)

        ttk.Label(
            outer,
            text="Tastenkürzel & Maus-Tricks (Adobe-Stil)",
            style="SectionTitle.TLabel",
        ).pack(anchor=tk.W, pady=(0, 8))

        # Scrollbare Übersicht
        wrap = ttk.Frame(outer)
        wrap.pack(fill=tk.BOTH, expand=True)
        canvas = tk.Canvas(wrap, bg=PALETTE["bg_card"], highlightthickness=1, highlightbackground=PALETTE["border"])
        sb = ttk.Scrollbar(wrap, orient=tk.VERTICAL, command=canvas.yview)
        inner = ttk.Frame(canvas, style="Card.TFrame", padding=10)
        inner.bind("<Configure>", lambda _e: canvas.configure(scrollregion=canvas.bbox("all")))
        win_id = canvas.create_window((0, 0), window=inner, anchor="nw")
        canvas.configure(yscrollcommand=sb.set)
        canvas.bind("<Configure>", lambda e: canvas.itemconfigure(win_id, width=e.width))
        canvas.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        sb.pack(side=tk.RIGHT, fill=tk.Y)

        row_idx = 0
        for group_title, items in SHORTCUT_GROUPS:
            ttk.Label(
                inner,
                text=group_title,
                style="Card.TLabel",
                foreground=PALETTE["teal_bright"],
                font=("Segoe UI", 9, "bold"),
            ).grid(row=row_idx, column=0, columnspan=2, sticky=tk.W, pady=(8 if row_idx else 2, 4))
            row_idx += 1
            for key_lbl, desc in items:
                tk.Label(
                    inner,
                    text=key_lbl,
                    bg="#1f2937",
                    fg=PALETTE["amber_hover"],
                    font=("Consolas", 8, "bold"),
                    padx=6,
                    pady=2,
                    anchor=tk.W,
                ).grid(row=row_idx, column=0, sticky=tk.W, padx=(0, 10), pady=2)
                ttk.Label(inner, text=desc, style="Card.TLabel", wraplength=390).grid(
                    row=row_idx, column=1, sticky=tk.W, pady=2
                )
                row_idx += 1
        inner.columnconfigure(1, weight=1)

        footer = ttk.Frame(outer, padding=(0, 10, 0, 0))
        footer.pack(fill=tk.X)
        ttk.Button(footer, text="Schließen (Esc)", style="Accent.TButton", command=self.destroy).pack(side=tk.RIGHT)
        self.bind("<Escape>", lambda _e: self.destroy())


class NewCanvasDialog(tk.Toplevel):
    """Dialog zum Anlegen einer freien Arbeitsfläche (unabhängig vom Kalenderformat)."""

    def __init__(
        self,
        parent: tk.Misc,
        current_width: int,
        current_height: int,
        on_create: Callable[[int, int, bool, bool], None],
    ) -> None:
        super().__init__(parent)
        self.title("Neue Arbeitsfläche erstellen")
        self.geometry("430x290")
        self.resizable(False, False)
        self.transient(parent)
        self.grab_set()
        apply_ultrachic_theme(self)
        self.on_create = on_create

        frm = ttk.Frame(self, padding=14)
        frm.pack(fill=tk.BOTH, expand=True)

        self.var_preset = tk.StringVar(value="DIN Hochkant (A4–A0)")
        self.var_w = tk.IntVar(value=max(200, current_width))
        self.var_h = tk.IntVar(value=max(200, current_height))
        self.var_trans = tk.BooleanVar(value=True)
        self.var_detach = tk.BooleanVar(value=True)

        ttk.Label(frm, text="Vorlage:").grid(row=0, column=0, sticky=tk.W, pady=4)
        cmb = ttk.Combobox(
            frm, textvariable=self.var_preset, values=list(CANVAS_PRESETS.keys()), state="readonly", width=28
        )
        cmb.grid(row=0, column=1, sticky=tk.EW, pady=4)
        cmb.bind("<<ComboboxSelected>>", self._on_preset)

        ttk.Label(frm, text="Breite (px):").grid(row=1, column=0, sticky=tk.W, pady=4)
        ttk.Spinbox(frm, from_=200, to=4000, increment=50, textvariable=self.var_w, width=10).grid(
            row=1, column=1, sticky=tk.W, pady=4
        )

        ttk.Label(frm, text="Höhe (px):").grid(row=2, column=0, sticky=tk.W, pady=4)
        ttk.Spinbox(frm, from_=200, to=4000, increment=50, textvariable=self.var_h, width=10).grid(
            row=2, column=1, sticky=tk.W, pady=4
        )

        ttk.Checkbutton(frm, text="Transparenter Hintergrund (Schachbrett)", variable=self.var_trans).grid(
            row=3, column=0, columnspan=2, sticky=tk.W, pady=(8, 2)
        )
        ttk.Checkbutton(
            frm,
            text="Freier Modus (überschreibt kein Kalenderblatt)",
            variable=self.var_detach,
        ).grid(row=4, column=0, columnspan=2, sticky=tk.W, pady=2)

        btns = ttk.Frame(frm, padding=(0, 14, 0, 0))
        btns.grid(row=5, column=0, columnspan=2, sticky=tk.EW)
        ttk.Button(btns, text="Abbrechen", command=self.destroy).pack(side=tk.RIGHT, padx=(6, 0))
        ttk.Button(btns, text="Erstellen", style="Accent.TButton", command=self._confirm).pack(side=tk.RIGHT)
        frm.columnconfigure(1, weight=1)

    def _on_preset(self, _e=None) -> None:
        dims = CANVAS_PRESETS.get(self.var_preset.get())
        if dims:
            self.var_w.set(dims[0])
            self.var_h.set(dims[1])

    def _confirm(self) -> None:
        w = max(200, min(4000, int(self.var_w.get())))
        h = max(200, min(4000, int(self.var_h.get())))
        self.on_create(w, h, bool(self.var_trans.get()), bool(self.var_detach.get()))
        self.destroy()


class MultilineTextDialog(tk.Toplevel):
    """Mehrzeiliger Text-Editor mit Ausrichtung (Links / Zentriert / Rechts) für Text-Ebenen."""

    def __init__(
        self,
        parent: tk.Misc,
        initial_text: str = "Unvergessliche\nMomente 2027",
        initial_align: str = "center",
        on_apply: Callable[[str, str], None] | None = None,
    ) -> None:
        super().__init__(parent)
        self.title("Text-Ebene bearbeiten (mehrzeilig)")
        self.geometry("460x300")
        self.minsize(380, 240)
        self.transient(parent)
        self.grab_set()
        apply_ultrachic_theme(self)
        self.on_apply = on_apply

        outer = ttk.Frame(self, padding=12)
        outer.pack(fill=tk.BOTH, expand=True)

        top = ttk.Frame(outer)
        top.pack(fill=tk.X, pady=(0, 6))
        ttk.Label(top, text="Ausrichtung:").pack(side=tk.LEFT, padx=(0, 8))
        self.var_align = tk.StringVar(value=initial_align if initial_align in ("left", "center", "right") else "center")
        for val, lbl in (("left", "Links"), ("center", "Zentriert"), ("right", "Rechts")):
            ttk.Radiobutton(top, text=lbl, value=val, variable=self.var_align).pack(side=tk.LEFT, padx=4)

        self.txt = tk.Text(
            outer,
            bg=PALETTE["bg_input"],
            fg=PALETTE["fg_primary"],
            insertbackground=PALETTE["teal_bright"],
            relief=tk.FLAT,
            wrap=tk.WORD,
            font=("Segoe UI", 11),
            padx=8,
            pady=8,
            height=7,
        )
        self.txt.pack(fill=tk.BOTH, expand=True, pady=(0, 10))
        self.txt.insert("1.0", initial_text)
        self.txt.focus_set()

        bot = ttk.Frame(outer)
        bot.pack(fill=tk.X)
        ttk.Label(bot, text="Enter = neue Zeile • Strg+Enter = Übernehmen", foreground=PALETTE["fg_muted"]).pack(side=tk.LEFT)
        ttk.Button(bot, text="Abbrechen", command=self.destroy).pack(side=tk.RIGHT, padx=(6, 0))
        ttk.Button(bot, text="Übernehmen", style="Accent.TButton", command=self._confirm).pack(side=tk.RIGHT)

        self.bind("<Control-Return>", lambda _e: self._confirm())
        self.bind("<Escape>", lambda _e: self.destroy())

    def _confirm(self) -> None:
        text = self.txt.get("1.0", "end-1c").strip()
        if text and self.on_apply:
            self.on_apply(text, self.var_align.get())
        self.destroy()
