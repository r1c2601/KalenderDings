from __future__ import annotations

import os
import threading
import uuid
import tkinter as tk
import webbrowser
from pathlib import Path
from tkinter import filedialog, messagebox, simpledialog, ttk
from typing import Any

from PIL import Image, ImageGrab, ImageTk

from kalenderdings import __version__
from kalenderdings.core.ai_providers import (
    ASPECT_DIMENSIONS,
    STYLE_PRESETS,
    ImageRequest,
    build_calendar_prompt,
    create_provider_from_config,
)
from kalenderdings.core.calendar_engine import CalendarEngine
from kalenderdings.core.holiday_provider import BUNDESLAENDER
from kalenderdings.core.models import (
    BACK_PAGE_STYLES,
    VACATION_MATRIX_POSITIONS,
    AIStyleConfig,
    CalendarTemplate,
    CalendarType,
    CustomEvent,
    Orientation,
    PaperFormat,
)
from kalenderdings.core.paths import seed_initial_data
from kalenderdings.core.renderer.dpi_checker import evaluate_print_dpi
from kalenderdings.core.renderer.layer_engine import LayerEngine, compute_page_canvas_size
from kalenderdings.core.renderer.package_io import load_kdgd, load_kdsd, save_kdgd
from kalenderdings.core.renderer.pdf_engine import MONTH_SHORT_DE, PDFCalendarRenderer
from kalenderdings.core.renderer.project_store import StudioProjectStore
from kalenderdings.core.settings_store import SettingsStore
from kalenderdings.core.template_manager import TemplateManager
from kalenderdings.core.vacation_provider import VacationProvider
from kalenderdings.gui.event_editor import EventEditorDialog
from kalenderdings.gui.settings_dialog import SettingsDialog
from kalenderdings.gui.studio import CollageDialog
from kalenderdings.gui.splash import apply_window_icon, find_asset, show_splash_screen
from kalenderdings.gui.theme import PALETTE, apply_ultrachic_theme

MONTH_PILLS = (
    "01 JAN",
    "02 FEB",
    "03 MÄR",
    "04 APR",
    "05 MAI",
    "06 JUN",
    "07 JUL",
    "08 AUG",
    "09 SEP",
    "10 OKT",
    "11 NOV",
    "12 DEZ",
)

LAYOUT_STYLE_LABELS = {
    "grid": "Kästchen-Grid (Klassisch)",
    "columns": "Spalten- / Familienkalender",
}


class KalenderDingsApp(tk.Tk):
    def __init__(self) -> None:
        super().__init__()
        self.title(f"KalenderDings v{__version__} – Kalendergenerator (A4–A0)")
        sw = max(960, self.winfo_screenwidth() - 60)
        sh = max(640, self.winfo_screenheight() - 90)
        self.geometry(f"{min(1320, sw)}x{min(840, sh)}+20+15")
        self.minsize(960, 620)
        apply_ultrachic_theme(self)
        apply_window_icon(self)

        self.app_data_dir = seed_initial_data()
        self.template_manager = TemplateManager(self.app_data_dir)
        self.settings_store = SettingsStore(self.app_data_dir / "settings.json")
        self.calendar_engine = CalendarEngine()
        self.vacation_provider = VacationProvider(self.app_data_dir / "cache")
        self.pdf_renderer = PDFCalendarRenderer()

        self.current_events: list[CustomEvent] = []
        self.current_events_name: str | None = None
        self.month_images: dict[int, Path] = {}  # 0 = Deckblatt, 1..12 = Monate
        self.back_images: dict[int, Path] = {}  # Rückseitenbilder (0 = Deckblatt, 1..12 = Monate)
        self.month_back_styles: dict[str, str] = {}
        self._preview_photo: ImageTk.PhotoImage | None = None
        self._provider_map: dict[str, dict[str, Any]] = {}
        self._month_buttons: dict[int, ttk.Button] = {}

        self._init_vars()
        self._build_ui()
        self._reload_providers()
        self._load_initial_defaults()
        self._update_month_pills()
        self._refresh_preview()
        show_splash_screen(self, version=__version__, duration_ms=3000)

    def _init_vars(self) -> None:
        settings = self.settings_store.load()
        gen = settings.get("general", {})
        pr = settings.get("print", {})

        self.var_template_name = tk.StringVar(value="")
        self.var_year = tk.IntVar(value=2027)
        self.var_month = tk.IntVar(value=0)  # 0 = Deckblatt, 1..12 = Monate
        self.var_format = tk.StringVar(value=str(gen.get("default_format", PaperFormat.A3.value)))
        self.var_orientation = tk.StringVar(
            value=str(gen.get("default_orientation", Orientation.PORTRAIT.value))
        )
        self.var_cal_type = tk.StringVar(value=CalendarType.SPIRAL_SINGLE.value)
        self.var_layout_style = tk.StringVar(value="grid")
        self.var_bleed = tk.DoubleVar(value=float(pr.get("default_bleed_mm", 3.0)))
        self.var_theme = tk.StringVar(value=str(gen.get("default_pdf_theme", "classic_light")))
        self.var_state = tk.StringVar(value=str(gen.get("default_state", "SN")))
        self.var_include_cover = tk.BooleanVar(value=True)
        self.var_cover_title = tk.StringVar(value="Mein Jahreskalender")
        self.var_show_holidays = tk.BooleanVar(value=True)
        self.var_show_vacations = tk.BooleanVar(value=True)
        self.var_duplex = tk.BooleanVar(value=True)
        self.var_side = tk.StringVar(value="front")  # "front" | "back"
        self.var_back_style = tk.StringVar(value="notes_lined")
        self.var_matrix_back = tk.BooleanVar(value=bool(pr.get("vacation_matrix_back_cover", True)))
        self.var_matrix_pos = tk.StringVar(value="after_cover")
        self.var_provider_display = tk.StringVar(value="")
        self.var_style = tk.StringVar(value="fotorealistisch")
        self.var_status = tk.StringVar(value="● Bereit – Deckblatt oder Monat wählen und loslegen.")

    def _build_ui(self) -> None:
        # Footer
        footer = ttk.Frame(self, padding=(14, 10))
        footer.pack(side=tk.BOTTOM, fill=tk.X)
        ttk.Label(footer, textvariable=self.var_status, foreground=PALETTE["teal_bright"]).pack(
            side=tk.LEFT
        )
        ttk.Button(
            footer,
            text="⬇  PDF exportieren (Druckfertig)…",
            style="Accent.TButton",
            command=self._export_pdf,
        ).pack(side=tk.RIGHT)

        # Topbar
        topbar = ttk.Frame(self, padding=(14, 10))
        topbar.pack(side=tk.TOP, fill=tk.X)
        mascot_p = find_asset("kalenderpiep.png")
        if mascot_p is not None:
            try:
                m_im = Image.open(mascot_p).convert("RGBA")
                m_im.thumbnail((32, 32), Image.Resampling.LANCZOS)
                self._header_mascot = ImageTk.PhotoImage(m_im)
                tk.Label(topbar, image=self._header_mascot, bg=PALETTE["bg_root"]).pack(side=tk.LEFT, padx=(0, 8))
            except Exception:
                pass
        ttk.Label(topbar, text=f"KalenderDings  v{__version__}", style="Header.TLabel").pack(
            side=tk.LEFT, padx=(0, 20)
        )

        ttk.Label(topbar, text="Vorlage:", foreground=PALETTE["fg_secondary"]).pack(side=tk.LEFT)
        self.cmb_templates = ttk.Combobox(
            topbar,
            textvariable=self.var_template_name,
            values=self.template_manager.list_templates(),
            width=22,
            state="readonly",
        )
        self.cmb_templates.pack(side=tk.LEFT, padx=(6, 4))
        ttk.Button(topbar, text="Laden", command=self._load_template).pack(side=tk.LEFT, padx=2)
        ttk.Button(topbar, text="Speichern…", command=self._save_template).pack(
            side=tk.LEFT, padx=2
        )

        proj_mb = tk.Menubutton(
            topbar,
            text="📦 Projekt (.kdgd / .kdsd) ▾",
            bg="#1f2937",
            fg=PALETTE["teal_bright"],
            activebackground=PALETTE["teal"],
            activeforeground="#061316",
            relief=tk.FLAT,
            padx=10,
            pady=5,
            font=("Segoe UI", 9, "bold"),
            cursor="hand2",
        )
        proj_menu = tk.Menu(
            proj_mb,
            tearoff=False,
            bg=PALETTE["bg_card"],
            fg=PALETTE["fg_primary"],
            activebackground=PALETTE["teal"],
            activeforeground="#061316",
        )
        proj_menu.add_command(label="💾 Gesamt-Kalender speichern (.kdgd)…", command=self._save_kdgd_project)
        proj_menu.add_command(label="📂 Gesamt-Kalender öffnen (.kdgd)…", command=self._load_kdgd_project)
        proj_menu.add_separator()
        proj_menu.add_command(label="🖼 Studio-Einzelmotiv auf diese Seite laden (.kdsd)…", command=self._import_kdsd_to_page)
        proj_mb.configure(menu=proj_menu)
        proj_mb.pack(side=tk.LEFT, padx=(10, 2))

        ttk.Button(
            topbar,
            text="⚙",
            style="Gear.TButton",
            width=3,
            command=lambda: self._open_settings("ai"),
        ).pack(side=tk.RIGHT, padx=(8, 0))
        ttk.Button(
            topbar, text="📅  Eigene Termine (3 Spalten)…", command=self._open_event_editor
        ).pack(side=tk.RIGHT)

        # 3-Spalten-Hauptbereich
        body = ttk.Frame(self, padding=(14, 4, 14, 4))
        body.pack(fill=tk.BOTH, expand=True)
        body.columnconfigure(0, weight=0, minsize=305)
        body.columnconfigure(1, weight=1)
        body.columnconfigure(2, weight=0, minsize=245)
        body.rowconfigure(0, weight=1)

        self._build_left_config(body)
        self._build_center_preview(body)
        self._build_right_studio(body)

    def _build_left_config(self, parent: ttk.Frame) -> None:
        left = ttk.Frame(parent)
        left.grid(row=0, column=0, sticky=tk.NSEW, padx=(0, 10))

        lf_fmt = ttk.LabelFrame(left, text="Format & Layout (A4–A0)", padding=9)
        lf_fmt.pack(fill=tk.X, pady=(0, 8))

        ttk.Label(lf_fmt, text="Format:", style="Card.TLabel").grid(row=0, column=0, sticky=tk.W, pady=2)
        cmb_fmt = ttk.Combobox(
            lf_fmt, textvariable=self.var_format, values=[f.value for f in PaperFormat], state="readonly", width=16
        )
        cmb_fmt.grid(row=0, column=1, sticky=tk.EW, pady=2)
        cmb_fmt.bind("<<ComboboxSelected>>", lambda _e: self._refresh_preview())

        ttk.Label(lf_fmt, text="Ausrichtung:", style="Card.TLabel").grid(row=1, column=0, sticky=tk.W, pady=2)
        cmb_ori = ttk.Combobox(
            lf_fmt, textvariable=self.var_orientation, values=[o.value for o in Orientation], state="readonly", width=16
        )
        cmb_ori.grid(row=1, column=1, sticky=tk.EW, pady=2)
        cmb_ori.bind("<<ComboboxSelected>>", lambda _e: self._refresh_preview())

        ttk.Label(lf_fmt, text="PDF-Layout:", style="Card.TLabel").grid(row=2, column=0, sticky=tk.W, pady=2)
        cmb_lay = ttk.Combobox(
            lf_fmt, textvariable=self.var_layout_style, values=list(LAYOUT_STYLE_LABELS.keys()), state="readonly", width=16
        )
        cmb_lay.grid(row=2, column=1, sticky=tk.EW, pady=2)
        cmb_lay.bind("<<ComboboxSelected>>", lambda _e: self._refresh_preview())

        ttk.Label(lf_fmt, text="Kalendertyp:", style="Card.TLabel").grid(row=3, column=0, sticky=tk.W, pady=2)
        ttk.Combobox(
            lf_fmt, textvariable=self.var_cal_type, values=[t.value for t in CalendarType], state="readonly", width=16
        ).grid(row=3, column=1, sticky=tk.EW, pady=2)

        ttk.Label(lf_fmt, text="Beschnitt (mm):", style="Card.TLabel").grid(row=4, column=0, sticky=tk.W, pady=2)
        ttk.Spinbox(lf_fmt, from_=0.0, to=10.0, increment=0.5, textvariable=self.var_bleed, width=12).grid(
            row=4, column=1, sticky=tk.EW, pady=2
        )

        ttk.Label(lf_fmt, text="PDF-Theme:", style="Card.TLabel").grid(row=5, column=0, sticky=tk.W, pady=2)
        cmb_theme = ttk.Combobox(
            lf_fmt, textvariable=self.var_theme, values=["classic_light", "dark_slate"], state="readonly", width=16
        )
        cmb_theme.grid(row=5, column=1, sticky=tk.EW, pady=2)
        cmb_theme.bind("<<ComboboxSelected>>", lambda _e: self._refresh_preview())
        lf_fmt.columnconfigure(1, weight=1)

        # Jahr + Deckblatt + 3x4 Monats-Pills
        lf_time = ttk.LabelFrame(left, text="Seitenwahl (Deckblatt & Monate)", padding=9)
        lf_time.pack(fill=tk.X, pady=(0, 8))

        row_y = ttk.Frame(lf_time, style="Card.TFrame")
        row_y.pack(fill=tk.X, pady=(0, 6))
        ttk.Label(row_y, text="Jahr:", style="Card.TLabel").pack(side=tk.LEFT)
        ttk.Spinbox(
            row_y, from_=2025, to=2035, textvariable=self.var_year, width=7, command=self._refresh_preview
        ).pack(side=tk.LEFT, padx=(6, 10))
        ttk.Checkbutton(
            row_y, text="Deckblatt (S. 1)", variable=self.var_include_cover, command=self._refresh_preview
        ).pack(side=tk.RIGHT)

        # Deckblatt-Button (Monat 0)
        btn_cover = ttk.Button(
            lf_time,
            text="★  00 DECKBLATT (Titelbild)",
            style="Month.TButton",
            command=lambda: self._select_month(0),
        )
        btn_cover.pack(fill=tk.X, pady=(0, 4))
        self._month_buttons[0] = btn_cover

        pills_grid = ttk.Frame(lf_time, style="Card.TFrame")
        pills_grid.pack(fill=tk.X)
        for idx, text in enumerate(MONTH_PILLS):
            m = idx + 1
            r, c = divmod(idx, 3)
            btn = ttk.Button(
                pills_grid,
                text=text,
                style="Month.TButton",
                command=lambda month_num=m: self._select_month(month_num),
            )
            btn.grid(row=r, column=c, sticky=tk.EW, padx=2, pady=2)
            self._month_buttons[m] = btn
        for c in range(3):
            pills_grid.columnconfigure(c, weight=1)

        # Deckblatt-Titel + Region & Feiertage
        lf_reg = ttk.LabelFrame(left, text="Deckblatt-Titel & Region", padding=9)
        lf_reg.pack(fill=tk.X)

        ttk.Label(lf_reg, text="Titel (Deckblatt):", style="Card.TLabel").pack(anchor=tk.W)
        ent_title = ttk.Entry(lf_reg, textvariable=self.var_cover_title)
        ent_title.pack(fill=tk.X, pady=(2, 6))
        ent_title.bind("<KeyRelease>", lambda _e: self._refresh_preview())

        ttk.Label(lf_reg, text="Bundesland:", style="Card.TLabel").pack(anchor=tk.W)
        cmb_state = ttk.Combobox(
            lf_reg, textvariable=self.var_state, values=sorted(BUNDESLAENDER.keys()), state="readonly"
        )
        cmb_state.pack(fill=tk.X, pady=(2, 6))
        cmb_state.bind("<<ComboboxSelected>>", lambda _e: self._refresh_preview())

        ttk.Checkbutton(
            lf_reg, text="Feiertage einblenden", variable=self.var_show_holidays, command=self._refresh_preview
        ).pack(anchor=tk.W)
        ttk.Checkbutton(
            lf_reg, text="Schulferien markieren", variable=self.var_show_vacations, command=self._refresh_preview
        ).pack(anchor=tk.W)
        ttk.Checkbutton(
            lf_reg, text="40°-Ferien-Matrix (Vorne auf Sichtseite)", variable=self.var_matrix_back
        ).pack(anchor=tk.W)

        pos_row = ttk.Frame(lf_reg, style="Card.TFrame")
        pos_row.pack(fill=tk.X, pady=(2, 4))
        ttk.Label(pos_row, text="Matrix:", style="Muted.TLabel").pack(side=tk.LEFT, padx=(0, 4))
        pos_labels = [f"{k} | {v}" for k, v in VACATION_MATRIX_POSITIONS.items()]
        self.var_matrix_pos_display = tk.StringVar(value=pos_labels[0])
        cmb_mpos = ttk.Combobox(pos_row, textvariable=self.var_matrix_pos_display, values=pos_labels, state="readonly")
        cmb_mpos.pack(side=tk.LEFT, fill=tk.X, expand=True)
        cmb_mpos.bind("<<ComboboxSelected>>", self._on_matrix_pos_change)

        # Rückseiten-Steuerung (Duplex)
        ttk.Separator(lf_reg, orient=tk.HORIZONTAL).pack(fill=tk.X, pady=5)
        ttk.Checkbutton(
            lf_reg, text="Rückseiten drucken (Duplex)", variable=self.var_duplex, command=self._refresh_preview
        ).pack(anchor=tk.W)

        bs_row = ttk.Frame(lf_reg, style="Card.TFrame")
        bs_row.pack(fill=tk.X, pady=(2, 0))
        back_labels = [f"{k} | {v}" for k, v in BACK_PAGE_STYLES.items()]
        self.var_back_style_display = tk.StringVar(value=back_labels[1])
        cmb_bs = ttk.Combobox(bs_row, textvariable=self.var_back_style_display, values=back_labels, state="readonly")
        cmb_bs.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(0, 4))
        cmb_bs.bind("<<ComboboxSelected>>", self._on_back_style_selected)
        ttk.Button(bs_row, text="Alle", width=4, command=self._apply_back_style_all).pack(side=tk.RIGHT)

    def _build_center_preview(self, parent: ttk.Frame) -> None:
        self.center_frame = ttk.LabelFrame(parent, text="Live-Vorschau", padding=10)
        self.center_frame.grid(row=0, column=1, sticky=tk.NSEW, padx=4)

        side_bar = ttk.Frame(self.center_frame, style="Card.TFrame")
        side_bar.pack(fill=tk.X, pady=(0, 6))
        self.btn_side_front = ttk.Button(
            side_bar, text="📄  Vorderseite", style="MonthActive.TButton", command=lambda: self._select_side("front")
        )
        self.btn_side_front.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(0, 3))
        self.btn_side_back = ttk.Button(
            side_bar, text="🔁  Rückseite (Duplex)", style="Month.TButton", command=lambda: self._select_side("back")
        )
        self.btn_side_back.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(3, 0))

        self.canvas = tk.Canvas(self.center_frame, bg="#0b0f15", highlightthickness=0)
        self.canvas.pack(fill=tk.BOTH, expand=True)
        self.canvas.bind("<Configure>", lambda _e: self._refresh_preview())

    def _build_right_studio(self, parent: ttk.Frame) -> None:
        right = ttk.Frame(parent)
        right.grid(row=0, column=2, sticky=tk.NSEW, padx=(6, 0))

        # Karte 1: KI-Studio
        lf_ai = ttk.LabelFrame(right, text="KI-Studio", padding=7)
        lf_ai.pack(fill=tk.X, pady=(0, 10))

        ttk.Label(lf_ai, text="KI-Anbieter (konfigurierbar in ⚙):", style="Card.TLabel").pack(anchor=tk.W)
        self.cmb_providers = ttk.Combobox(
            lf_ai, textvariable=self.var_provider_display, state="readonly"
        )
        self.cmb_providers.pack(fill=tk.X, pady=(2, 8))

        ttk.Label(lf_ai, text="Stil-Preset:", style="Card.TLabel").pack(anchor=tk.W)
        ttk.Combobox(
            lf_ai, textvariable=self.var_style, values=list(STYLE_PRESETS.keys()), state="readonly"
        ).pack(fill=tk.X, pady=(2, 8))

        ttk.Label(lf_ai, text="Motiv-Beschreibung (Prompt):", style="Card.TLabel").pack(anchor=tk.W)
        self.txt_prompt = tk.Text(
            lf_ai,
            height=5,
            bg=PALETTE["bg_input"],
            fg=PALETTE["fg_primary"],
            insertbackground=PALETTE["teal_bright"],
            relief=tk.FLAT,
            wrap=tk.WORD,
            font=("Segoe UI", 9),
            padx=6,
            pady=6,
        )
        self.txt_prompt.pack(fill=tk.X, pady=(2, 8))

        self.btn_gen_ai = ttk.Button(
            lf_ai,
            text="✦  KI-Bild für diese Seite generieren",
            style="Accent.TButton",
            command=self._generate_ai_image,
        )
        self.btn_gen_ai.pack(fill=tk.X, pady=(0, 4))

        ttk.Button(
            lf_ai, text="📋 Aus Zwischenablage", command=self._paste_clipboard_image
        ).pack(fill=tk.X)

        # Karte 2: Collage & Ebenen-Studio
        lf_col = ttk.LabelFrame(right, text="Foto- & Ebenen-Studio", padding=7)
        lf_col.pack(fill=tk.X)

        ttk.Button(
            lf_col,
            text="⊞  Seiten-Studio öffnen…",
            style="Coral.TButton",
            command=self._open_collage_dialog,
        ).pack(fill=tk.X, pady=(0, 5))
        ttk.Button(
            lf_col,
            text="🎨 Freies Studio…",
            command=self._open_free_studio_dialog,
        ).pack(fill=tk.X, pady=(0, 8))

        row_pic = ttk.Frame(lf_col, style="Card.TFrame")
        row_pic.pack(fill=tk.X, pady=(0, 8))
        ttk.Button(row_pic, text="Einzelfoto wählen…", command=self._choose_local_image).pack(
            side=tk.LEFT, fill=tk.X, expand=True, padx=(0, 4)
        )
        ttk.Button(row_pic, text="Entfernen", style="Danger.TButton", command=self._clear_month_image).pack(
            side=tk.RIGHT
        )

        self.lbl_dpi_status = ttk.Label(
            lf_col,
            text="Druck-Check: Kein Bild",
            style="Muted.TLabel",
            wraplength=220,
        )
        self.lbl_dpi_status.pack(anchor=tk.W, pady=(4, 2))
        self.lbl_events_info = ttk.Label(
            lf_col,
            text="Eigene Termine: 0 aktiv",
            style="Muted.TLabel",
            wraplength=220,
        )
        self.lbl_events_info.pack(anchor=tk.W, pady=(2, 0))

    def _reload_providers(self) -> None:
        settings = self.settings_store.load()
        providers = settings.get("ai_providers", [])
        default_id = settings.get("default_provider", "pollinations")
        self._provider_map.clear()
        labels: list[str] = []
        default_label = ""
        for p in providers:
            if not p.get("enabled", True):
                continue
            label = str(p["name"])
            self._provider_map[label] = p
            labels.append(label)
            if p.get("id") == default_id:
                default_label = label
        self.cmb_providers.configure(values=labels)
        if default_label:
            self.var_provider_display.set(default_label)
        elif labels:
            self.var_provider_display.set(labels[0])

    def _select_month(self, month: int) -> None:
        self.var_month.set(month)
        self._sync_back_style_dropdown()
        self._update_month_pills()
        self._refresh_preview()

    def _select_side(self, side: str) -> None:
        self.var_side.set(side)
        self.btn_side_front.configure(style="MonthActive.TButton" if side == "front" else "Month.TButton")
        self.btn_side_back.configure(style="MonthActive.TButton" if side == "back" else "Month.TButton")
        self._sync_back_style_dropdown()
        self._refresh_preview()

    def _on_matrix_pos_change(self, _e=None) -> None:
        key = self.var_matrix_pos_display.get().split("|", 1)[0].strip()
        self.var_matrix_pos.set(key)

    def _sync_back_style_dropdown(self) -> None:
        m = self.var_month.get()
        style_key = self.month_back_styles.get(str(m), self.var_back_style.get())
        for k, v in BACK_PAGE_STYLES.items():
            if k == style_key:
                self.var_back_style_display.set(f"{k} | {v}")
                break

    def _on_back_style_selected(self, _e=None) -> None:
        key = self.var_back_style_display.get().split("|", 1)[0].strip()
        m = self.var_month.get()
        self.month_back_styles[str(m)] = key
        self.var_duplex.set(True)
        self._refresh_preview()

    def _apply_back_style_all(self) -> None:
        key = self.var_back_style_display.get().split("|", 1)[0].strip()
        self.var_back_style.set(key)
        self.month_back_styles.clear()
        self.var_duplex.set(True)
        self.var_status.set(f"● Rückseiten-Stil '{BACK_PAGE_STYLES.get(key, key)}' für alle Monate gesetzt.")
        self._refresh_preview()

    def _update_month_pills(self) -> None:
        active = self.var_month.get()
        for m, btn in self._month_buttons.items():
            btn.configure(style="MonthActive.TButton" if m == active else "Month.TButton")

    def _load_initial_defaults(self) -> None:
        templates = self.template_manager.list_templates()
        if templates:
            self.var_template_name.set(templates[0])
            self._load_template(silent=True)

    def _current_provider_cfg(self) -> dict[str, Any]:
        label = self.var_provider_display.get()
        if label in self._provider_map:
            return self._provider_map[label]
        return next(
            iter(self._provider_map.values()),
            {"id": "pollinations", "name": "Pollinations.ai", "kind": "pollinations"},
        )

    def _current_template(self) -> CalendarTemplate:
        prov_cfg = self._current_provider_cfg()
        return CalendarTemplate(
            name=self.var_template_name.get().strip() or f"Kalender {self.var_year.get()}",
            calendar_type=CalendarType(self.var_cal_type.get()),
            paper_format=PaperFormat(self.var_format.get()),
            orientation=Orientation(self.var_orientation.get()),
            duplex=bool(self.var_duplex.get()),
            back_page_style=self.var_back_style.get(),
            month_back_styles=dict(self.month_back_styles),
            bleed_mm=float(self.var_bleed.get()),
            theme=self.var_theme.get(),
            layout_style=self.var_layout_style.get(),
            include_cover_page=bool(self.var_include_cover.get()),
            cover_title=self.var_cover_title.get().strip(),
            primary_state=self.var_state.get(),
            show_holidays=bool(self.var_show_holidays.get()),
            show_school_holidays=bool(self.var_show_vacations.get()),
            vacation_matrix_back_cover=bool(self.var_matrix_back.get()),
            vacation_matrix_position=self.var_matrix_pos.get(),
            vacation_matrix_rotation_deg=40.0,
            events_file=self.current_events_name,
            ai_style=AIStyleConfig(
                provider=str(prov_cfg.get("id", "pollinations")),
                style_preset=self.var_style.get(),
                base_prompt=self.txt_prompt.get("1.0", tk.END).strip(),
            ),
        )

    def _refresh_preview(self) -> None:
        self.canvas.delete("all")
        cw = max(self.canvas.winfo_width(), 380)
        ch = max(self.canvas.winfo_height(), 460)

        tpl = self._current_template()
        month = self.var_month.get()
        year = self.var_year.get()
        side = self.var_side.get()
        side_lbl = "Rückseite" if side == "back" else "Vorderseite"
        self.center_frame.configure(
            text=f"Live-Vorschau – {MONTH_SHORT_DE[month]} {year} • {side_lbl}"
        )

        is_landscape = tpl.orientation == Orientation.LANDSCAPE
        ratio = 1.414 if is_landscape else (1.0 / 1.414)

        pad = 18
        avail_w = cw - 2 * pad
        avail_h = ch - 2 * pad
        if avail_w / max(avail_h, 1) > ratio:
            page_h = avail_h
            page_w = page_h * ratio
        else:
            page_w = avail_w
            page_h = page_w / ratio

        x0 = (cw - page_w) / 2
        y0 = (ch - page_h) / 2
        is_dark = tpl.theme == "dark_slate"
        bg = "#1c2430" if is_dark else "#ffffff"
        fg = "#f0f6fc" if is_dark else "#1b2430"

        self.canvas.create_rectangle(
            x0, y0, x0 + page_w, y0 + page_h, fill=bg, outline=PALETTE["border"], width=2
        )

        margin = page_w * 0.06
        img_x0 = x0 + margin
        img_y0 = y0 + margin * 1.2
        img_w = page_w - 2 * margin
        img_path = self.month_images.get(month)

        # --- Vorschau-Modus 0: RÜCKSEITE (wenn Rückseite gewählt) ---
        if side == "back":
            b_style = tpl.effective_back_style(month) if month > 0 else self.month_back_styles.get("0", "blank")
            self._draw_back_preview(
                x0=x0,
                y0=y0,
                page_w=page_w,
                page_h=page_h,
                margin=margin,
                month=month,
                year=year,
                tpl=tpl,
                style=b_style,
                is_dark=is_dark,
                fg=fg,
            )
        # --- Vorschau-Modus A: DECKBLATT (Monat 0) ---
        elif month == 0:
            img_h = page_h * 0.60
            self._draw_preview_image(img_path, img_x0, img_y0, img_w, img_h, month, year, is_dark)
            accent_y = img_y0 + img_h + page_h * 0.04
            self.canvas.create_line(
                x0 + page_w * 0.35, accent_y, x0 + page_w * 0.65, accent_y, fill=PALETTE["teal"], width=3
            )
            self.canvas.create_text(
                x0 + page_w / 2,
                accent_y + page_h * 0.08,
                text=str(year),
                fill=fg,
                font=("Segoe UI", max(16, int(page_w * 0.08)), "bold"),
            )
            self.canvas.create_text(
                x0 + page_w / 2,
                accent_y + page_h * 0.15,
                text=tpl.cover_title or tpl.name,
                fill=fg,
                font=("Segoe UI", max(10, int(page_w * 0.04)), "bold"),
            )
            self.canvas.create_text(
                x0 + page_w / 2,
                accent_y + page_h * 0.20,
                text=f"Region: {BUNDESLAENDER.get(tpl.primary_state, tpl.primary_state)}",
                fill="#94a3b8",
                font=("Segoe UI", max(7, int(page_w * 0.022))),
            )
        else:
            vacations = self.vacation_provider.get_vacations(year, allow_online=False)
            entries = self.calendar_engine.build_month(
                year, month, tpl, custom_events=self.current_events, vacations=vacations, compact_events=True
            )
            if tpl.layout_style == "columns":
                # --- Vorschau-Modus B: SPALTENKALENDER ---
                img_h = page_h * 0.28
                self._draw_preview_image(img_path, img_x0, img_y0, img_w, img_h, month, year, is_dark)
                title_y = img_y0 + img_h + page_h * 0.035
                self.canvas.create_text(
                    img_x0,
                    title_y,
                    anchor=tk.W,
                    text=f"{MONTH_SHORT_DE[month].upper()} {year}",
                    fill=fg,
                    font=("Segoe UI", max(9, int(page_w * 0.034)), "bold"),
                )
                t_y0 = title_y + page_h * 0.03
                t_h = (y0 + page_h - margin) - t_y0
                r_h = t_h / max(len(entries), 31)
                for idx, entry in enumerate(entries):
                    ry = t_y0 + idx * r_h
                    row_bg = (
                        ("#472429" if is_dark else "#fee2e2")
                        if entry.holiday_name
                        else (("#252f3d" if is_dark else "#f3f4f6") if entry.is_weekend else bg)
                    )
                    self.canvas.create_rectangle(
                        img_x0, ry, img_x0 + img_w, ry + r_h, fill=row_bg, outline="#374151" if is_dark else "#e5e7eb"
                    )
                    self.canvas.create_text(
                        img_x0 + 4,
                        ry + r_h / 2,
                        anchor=tk.W,
                        text=f"{entry.date.day:02d} {entry.weekday_short}",
                        fill="#ef4444" if (entry.holiday_name or entry.is_weekend) else fg,
                        font=("Segoe UI", max(5, int(r_h * 0.65)), "bold"),
                    )
                    if entry.holiday_name or entry.custom_events:
                        txt = entry.holiday_name or entry.custom_events[0]
                        self.canvas.create_text(
                            img_x0 + img_w * 0.18,
                            ry + r_h / 2,
                            anchor=tk.W,
                            text=txt[:22],
                            fill="#ef4444" if entry.holiday_name else (PALETTE["teal_bright"] if is_dark else "#1d4ed8"),
                            font=("Segoe UI", max(5, int(r_h * 0.62))),
                        )
            else:
                # --- Vorschau-Modus C: KLASSISCHES GRID ---
                img_h = page_h * 0.44
                self._draw_preview_image(img_path, img_x0, img_y0, img_w, img_h, month, year, is_dark)
                title_y = img_y0 + img_h + page_h * 0.05
                self.canvas.create_text(
                    x0 + page_w / 2,
                    title_y,
                    text=f"{MONTH_SHORT_DE[month].upper()} {year}",
                    fill=fg,
                    font=("Segoe UI", max(10, int(page_w * 0.04)), "bold"),
                )
                grid_y0 = title_y + page_h * 0.04
                grid_h = (y0 + page_h - margin) - grid_y0
                col_w = img_w / 7.0
                weeks: list[list] = []
                row = [None] * 7
                for e in entries:
                    wd = e.date.weekday()
                    if wd == 0 and any(row):
                        weeks.append(row)
                        row = [None] * 7
                    row[wd] = e
                if any(row):
                    weeks.append(row)

                row_h = grid_h / max(len(weeks) + 1, 6)
                for idx, wd in enumerate(("Mo", "Di", "Mi", "Do", "Fr", "Sa", "So")):
                    self.canvas.create_text(
                        img_x0 + idx * col_w + col_w / 2,
                        grid_y0 + row_h * 0.4,
                        text=wd,
                        fill="#dc2626" if idx >= 5 else "#6b7280",
                        font=("Segoe UI", max(7, int(page_w * 0.02)), "bold"),
                    )
                for r_i, w_row in enumerate(weeks):
                    ry = grid_y0 + (r_i + 1) * row_h
                    for c_i, entry in enumerate(w_row):
                        rx = img_x0 + c_i * col_w
                        cell_bg = bg
                        if entry and entry.holiday_name:
                            cell_bg = "#472429" if is_dark else "#fee2e2"
                        elif entry and entry.is_weekend:
                            cell_bg = "#252f3d" if is_dark else "#f3f4f6"
                        self.canvas.create_rectangle(
                            rx, ry, rx + col_w, ry + row_h, fill=cell_bg, outline="#374151" if is_dark else "#d1d5db"
                        )
                        if entry:
                            num_col = "#ef4444" if (entry.holiday_name or entry.is_weekend) else fg
                            self.canvas.create_text(
                                rx + 4,
                                ry + 4,
                                anchor=tk.NW,
                                text=str(entry.date.day),
                                fill=num_col,
                                font=("Segoe UI", max(7, int(page_w * 0.02)), "bold"),
                            )
                            if entry.custom_events:
                                self.canvas.create_text(
                                    rx + 4,
                                    ry + row_h - 4,
                                    anchor=tk.SW,
                                    text=entry.custom_events[0][:10],
                                    fill=PALETTE["teal_bright"] if is_dark else "#1d4ed8",
                                    font=("Segoe UI", max(6, int(page_w * 0.014))),
                                )

        active_img = self.back_images.get(month) if side == "back" else self.month_images.get(month)
        dpi_info = evaluate_print_dpi(
            active_img,
            paper_format=tpl.paper_format.value,
            orientation=tpl.orientation.value,
            month=month,
            side=side,
            layout_style=tpl.layout_style,
        )
        dpi_fg = {"green": PALETTE["teal_bright"], "yellow": PALETTE["amber_hover"], "red": "#f87171"}.get(
            dpi_info.level, PALETTE["fg_muted"]
        )
        self.lbl_dpi_status.configure(text=dpi_info.label, foreground=dpi_fg)
        self.lbl_events_info.configure(
            text=f"Eigene Termine: {len(self.current_events)} aktiv"
            + (f" ({self.current_events_name})" if self.current_events_name else "")
        )

    def _draw_preview_image(
        self,
        img_path: Path | None,
        x: float,
        y: float,
        w: float,
        h: float,
        month: int,
        year: int,
        is_dark: bool,
    ) -> None:
        if img_path and img_path.exists():
            try:
                with Image.open(img_path) as im:
                    im_rgba = im.convert("RGBA")
                    im_rgba.thumbnail((max(10, int(w)), max(10, int(h))))
                    page_bg = "#1c2430" if is_dark else "#ffffff"
                    bg_plate = Image.new("RGBA", im_rgba.size, page_bg)
                    comp = Image.alpha_composite(bg_plate, im_rgba).convert("RGB")
                    self._preview_photo = ImageTk.PhotoImage(comp)
                    self.canvas.create_image(x + w / 2, y + h / 2, image=self._preview_photo)
                    return
            except Exception:
                pass
        self.canvas.create_rectangle(
            x,
            y,
            x + w,
            y + h,
            fill="#1b2432" if is_dark else "#f1f5f9",
            outline="#334155" if is_dark else "#cbd5e1",
            dash=(4, 3),
        )
        self.canvas.create_text(
            x + w / 2,
            y + h / 2,
            text=f"Bildbereich – {MONTH_SHORT_DE[month]} {year}\n(KI generieren, Foto oder Studio öffnen)",
            fill="#94a3b8",
            justify=tk.CENTER,
            font=("Segoe UI", 9),
        )


    def _draw_back_preview(
        self,
        x0: float,
        y0: float,
        page_w: float,
        page_h: float,
        margin: float,
        month: int,
        year: int,
        tpl: CalendarTemplate,
        style: str,
        is_dark: bool,
        fg: str,
    ) -> None:
        ix0 = x0 + margin
        iy0 = y0 + margin * 1.2
        iw = page_w - 2 * margin
        ih = page_h - 2.4 * margin
        line_col = "#334155" if is_dark else "#d1d5db"

        if style == "blank":
            self.canvas.create_rectangle(x0, y0, x0 + page_w, y0 + page_h, fill="#ffffff", outline=PALETTE["border"], width=2)
            self.canvas.create_text(
                x0 + page_w / 2,
                y0 + page_h / 2,
                text="Leere Rückseite (Weiß)\nOptimal für sauberen Duplex-Druck",
                fill="#64748b",
                justify=tk.CENTER,
                font=("Segoe UI", 9),
            )
            return

        if style == "custom_image":
            self._draw_preview_image(self.back_images.get(month), ix0, iy0, iw, ih, month, year, is_dark)
            return

        # Kopfzeile
        self.canvas.create_text(
            ix0,
            iy0 + 8,
            anchor=tk.W,
            text=f"{MONTH_SHORT_DE[month].upper()} {year} – {BACK_PAGE_STYLES.get(style, style)}",
            fill=fg,
            font=("Segoe UI", max(8, int(page_w * 0.028)), "bold"),
        )
        accent_y = iy0 + 22
        self.canvas.create_line(ix0, accent_y, ix0 + iw, accent_y, fill=PALETTE["teal"], width=2)
        ay0 = accent_y + 10
        ay1 = y0 + page_h - margin

        if style == "notes_lined":
            step = max(12, int((ay1 - ay0) / 18))
            y = ay0 + step
            while y < ay1:
                self.canvas.create_line(ix0, y, ix0 + iw, y, fill=line_col)
                y += step
        elif style == "notes_grid":
            step = max(12, int(iw / 16))
            x = ix0
            while x <= ix0 + iw:
                self.canvas.create_line(x, ay0, x, ay1, fill=line_col)
                x += step
            y = ay0
            while y <= ay1:
                self.canvas.create_line(ix0, y, ix0 + iw, y, fill=line_col)
                y += step
        elif style == "notes_dots":
            step = max(12, int(iw / 16))
            y = ay0 + 4
            while y <= ay1:
                x = ix0 + 4
                while x <= ix0 + iw:
                    self.canvas.create_oval(x - 1, y - 1, x + 1, y + 1, fill=line_col, outline=line_col)
                    x += step
                y += step
        elif style == "summary_checklist":
            mid = ix0 + iw * 0.48
            self.canvas.create_rectangle(ix0, ay0, mid - 4, ay1, outline=line_col)
            self.canvas.create_rectangle(mid + 4, ay0, ix0 + iw, ay1, outline=line_col)
            self.canvas.create_text(
                ix0 + 6, ay0 + 10, anchor=tk.W, text="Termine & Feiertage", fill=PALETTE["teal"], font=("Segoe UI", 8, "bold")
            )
            self.canvas.create_text(
                mid + 10, ay0 + 10, anchor=tk.W, text="Checkliste / To-dos", fill=PALETTE["teal"], font=("Segoe UI", 8, "bold")
            )
            if month > 0:
                vacations = self.vacation_provider.get_vacations(year, allow_online=False)
                entries = self.calendar_engine.build_month(year, month, tpl, custom_events=self.current_events, vacations=vacations, compact_events=True)
                ey = ay0 + 26
                for e in entries:
                    if e.holiday_name and ey < ay1 - 8:
                        self.canvas.create_text(ix0 + 6, ey, anchor=tk.W, text=f"{e.date.day:02d}.{e.date.month:02d}. {e.holiday_name[:16]}", fill="#ef4444", font=("Segoe UI", 7))
                        ey += 13
                    for ev in e.custom_events:
                        if ey < ay1 - 8:
                            self.canvas.create_text(ix0 + 6, ey, anchor=tk.W, text=f"{e.date.day:02d}.{e.date.month:02d}. {ev[:16]}", fill=fg, font=("Segoe UI", 7))
                            ey += 13
            ty = ay0 + 26
            while ty < ay1 - 10:
                self.canvas.create_rectangle(mid + 10, ty - 4, mid + 17, ty + 3, outline=line_col)
                self.canvas.create_line(mid + 22, ty + 3, ix0 + iw - 8, ty + 3, fill=line_col)
                ty += 16

    def _load_template(self, silent: bool = False) -> None:
        name = self.var_template_name.get().strip()
        if not name:
            return
        try:
            tpl = self.template_manager.load_template(name)
        except Exception as exc:
            if not silent:
                messagebox.showerror("Fehler", str(exc), parent=self)
            return
        self.var_format.set(tpl.paper_format.value)
        self.var_orientation.set(tpl.orientation.value)
        self.var_cal_type.set(tpl.calendar_type.value)
        self.var_layout_style.set(tpl.layout_style)
        self.var_duplex.set(tpl.duplex)
        self.var_back_style.set(tpl.back_page_style)
        self.month_back_styles = dict(tpl.month_back_styles)
        self.var_matrix_pos.set(tpl.vacation_matrix_position)
        self._sync_back_style_dropdown()
        self.var_bleed.set(tpl.bleed_mm)
        self.var_theme.set(tpl.theme)
        self.var_include_cover.set(tpl.include_cover_page)
        if tpl.cover_title:
            self.var_cover_title.set(tpl.cover_title)
        self.var_state.set(tpl.primary_state)
        self.var_show_holidays.set(tpl.show_holidays)
        self.var_show_vacations.set(tpl.show_school_holidays)
        self.var_matrix_back.set(tpl.vacation_matrix_back_cover)
        self.var_style.set(tpl.ai_style.style_preset)
        self.txt_prompt.delete("1.0", tk.END)
        self.txt_prompt.insert("1.0", tpl.ai_style.base_prompt)

        for label, cfg in self._provider_map.items():
            if cfg.get("id") == tpl.ai_style.provider:
                self.var_provider_display.set(label)
                break

        if tpl.events_file:
            try:
                self.current_events = self.template_manager.load_events(tpl.events_file)
                self.current_events_name = tpl.events_file
            except FileNotFoundError:
                self.current_events = []
                self.current_events_name = None
        self.var_status.set(f"● Vorlage '{tpl.name}' geladen.")
        self._refresh_preview()

    def _save_template(self) -> None:
        name = simpledialog.askstring(
            "Vorlage speichern",
            "Name für diese Kalender-Vorlage:",
            initialvalue=self.var_template_name.get() or "Meine Vorlage",
            parent=self,
        )
        if not name or not name.strip():
            return
        tpl = self._current_template()
        tpl.name = name.strip()
        saved_path = self.template_manager.save_template(tpl)
        self.cmb_templates.configure(values=self.template_manager.list_templates())
        self.var_template_name.set(saved_path.stem)
        self.var_status.set(f"● Vorlage gespeichert: {saved_path.name}")


    def _save_kdgd_project(self) -> None:
        year = self.var_year.get()
        tpl = self._current_template()
        default_name = f"Kalender_{year}_{tpl.paper_format.value}.kdgd"
        out = filedialog.asksaveasfilename(
            title="Komplettes Kalender-Projekt speichern (.kdgd)",
            defaultextension=".kdgd",
            initialfile=default_name,
            filetypes=[("KalenderDings Gesamt-Projekt", "*.kdgd")],
            parent=self,
        )
        if not out:
            return
        try:
            store = StudioProjectStore(self.app_data_dir / "projects")
            save_kdgd(
                output_path=Path(out),
                year=year,
                template=tpl,
                events=self.current_events,
                month_images=self.month_images,
                back_images=self.back_images,
                project_store=store,
            )
            self.var_status.set(f"● Gesamt-Projekt gespeichert: {Path(out).name}")
        except Exception as exc:
            messagebox.showerror("Speichern fehlgeschlagen", str(exc), parent=self)

    def _load_kdgd_project(self) -> None:
        path = filedialog.askopenfilename(
            title="Komplettes Kalender-Projekt öffnen (.kdgd)",
            filetypes=[("KalenderDings Gesamt-Projekt", "*.kdgd"), ("Alle Dateien", "*.*")],
            parent=self,
        )
        if not path:
            return
        try:
            year, tpl, events, m_imgs, b_imgs = load_kdgd(Path(path), self.app_data_dir)
            self.var_year.set(year)
            self.var_format.set(tpl.paper_format.value)
            self.var_orientation.set(tpl.orientation.value)
            self.var_cal_type.set(tpl.calendar_type.value)
            self.var_layout_style.set(tpl.layout_style)
            self.var_duplex.set(tpl.duplex)
            self.var_back_style.set(tpl.back_page_style)
            self.month_back_styles = dict(tpl.month_back_styles)
            self.var_matrix_pos.set(tpl.vacation_matrix_position)
            self.var_bleed.set(tpl.bleed_mm)
            self.var_theme.set(tpl.theme)
            self.var_include_cover.set(tpl.include_cover_page)
            self.var_cover_title.set(tpl.cover_title)
            self.var_state.set(tpl.primary_state)
            self.var_show_holidays.set(tpl.show_holidays)
            self.var_show_vacations.set(tpl.show_school_holidays)
            self.var_matrix_back.set(tpl.vacation_matrix_back_cover)
            self.current_events = events
            self.current_events_name = Path(path).stem
            self.month_images = m_imgs
            self.back_images = b_imgs
            self._sync_back_style_dropdown()
            self.var_status.set(f"● Gesamt-Projekt geladen: {Path(path).name} ({len(m_imgs)} Vorder-, {len(b_imgs)} Rückseiten)")
            self._refresh_preview()
        except Exception as exc:
            messagebox.showerror("Laden fehlgeschlagen", str(exc), parent=self)

    def _import_kdsd_to_page(self) -> None:
        path = filedialog.askopenfilename(
            title="Studio-Einzelmotiv auf diese Seite laden (.kdsd)",
            filetypes=[("KalenderDings Studio-Datei", "*.kdsd"), ("Alle Dateien", "*.*")],
            parent=self,
        )
        if not path:
            return
        try:
            month = self.var_month.get()
            year = self.var_year.get()
            side = self.var_side.get()
            doc, prev_p = load_kdsd(Path(path), self.app_data_dir / "images")
            store = StudioProjectStore(self.app_data_dir / "projects")
            store.save(year, month, doc, side=side)
            if prev_p is None or not prev_p.exists():
                side_tag = "_back" if side == "back" else ""
                prev_p = self.app_data_dir / "images" / f"kdsd_import_{year}_{month:02d}{side_tag}.png"
                prev_p.write_bytes(LayerEngine.render_png_bytes(doc, target_width=2000, target_height=1500))
            if side == "back":
                self.back_images[month] = prev_p
                self.month_back_styles[str(month)] = "custom_image"
                self.var_duplex.set(True)
                self._sync_back_style_dropdown()
            else:
                self.month_images[month] = prev_p
            self.var_status.set(f"● Studio-Motiv '{Path(path).name}' auf {MONTH_SHORT_DE[month]} übernommen (Ebenen im Studio bearbeitbar).")
            self._refresh_preview()
        except Exception as exc:
            messagebox.showerror("Import fehlgeschlagen", str(exc), parent=self)

    def _open_event_editor(self) -> None:
        def _on_apply(events: list[CustomEvent], list_name: str | None) -> None:
            self.current_events = events
            self.current_events_name = list_name
            self.var_status.set(f"● {len(events)} eigene Termine übernommen.")
            self._refresh_preview()

        EventEditorDialog(
            self, self.template_manager, self.current_events, self.current_events_name, _on_apply
        )

    def _open_settings(self, section: str = "ai") -> None:
        SettingsDialog(
            self, self.settings_store, initial_section=section, on_saved=self._reload_providers
        )

    def _choose_local_image(self) -> None:
        path = filedialog.askopenfilename(
            title="Bild auswählen",
            filetypes=[("Bilder", "*.jpg *.jpeg *.png *.webp *.bmp"), ("Alle Dateien", "*.*")],
            parent=self,
        )
        if path:
            month = self.var_month.get()
            if self.var_side.get() == "back":
                self.back_images[month] = Path(path)
                self.month_back_styles[str(month)] = "custom_image"
                self.var_duplex.set(True)
                self._sync_back_style_dropdown()
                self.var_status.set(f"● Rückseiten-Foto für {MONTH_SHORT_DE[month]} gesetzt.")
            else:
                self.month_images[month] = Path(path)
                self.var_status.set(f"● Foto für {MONTH_SHORT_DE[month]} gesetzt.")
            self._refresh_preview()

    def _paste_clipboard_image(self) -> None:
        try:
            clip = ImageGrab.grabclipboard()
        except Exception as exc:
            messagebox.showwarning("Zwischenablage", str(exc), parent=self)
            return
        if isinstance(clip, Image.Image):
            month = self.var_month.get()
            year = self.var_year.get()
            side = self.var_side.get()
            suffix = "_back" if side == "back" else ""
            out = self.app_data_dir / "images" / f"clipboard_{year}_{month:02d}{suffix}_{uuid.uuid4().hex[:6]}.png"
            clip.convert("RGBA").save(out, format="PNG")
            if side == "back":
                self.back_images[month] = out
                self.month_back_styles[str(month)] = "custom_image"
                self.var_duplex.set(True)
                self._sync_back_style_dropdown()
                self.var_status.set(f"● Rückseiten-Bild aus Zwischenablage für {MONTH_SHORT_DE[month]} eingefügt.")
            else:
                self.month_images[month] = out
                self.var_status.set(f"● Bild aus Zwischenablage für {MONTH_SHORT_DE[month]} eingefügt.")
            self._refresh_preview()
        else:
            messagebox.showinfo(
                "Kein Bild gefunden",
                "In der Zwischenablage liegt aktuell kein Bild (im Browser: Rechtsklick → Bild kopieren).",
                parent=self,
            )

    def _open_collage_dialog(self) -> None:
        month = self.var_month.get()
        year = self.var_year.get()
        side = self.var_side.get()

        def _on_apply(collage_path: Path) -> None:
            if side == "back":
                self.back_images[month] = collage_path
                self.month_back_styles[str(month)] = "custom_image"
                self.var_duplex.set(True)
                self._sync_back_style_dropdown()
                self.var_status.set(f"● Studio-Rückseite für {MONTH_SHORT_DE[month]} übernommen & gespeichert.")
            else:
                self.month_images[month] = collage_path
                self.var_status.set(f"● Studio-Collage für {MONTH_SHORT_DE[month]} übernommen & gespeichert.")
            self._refresh_preview()

        existing_img = self.back_images.get(month) if side == "back" else self.month_images.get(month)
        tpl = self._current_template()
        c_size = compute_page_canvas_size(
            orientation=tpl.orientation.value,
            month=month,
            side=side,
            layout_style=tpl.layout_style,
            max_side=1600,
        )
        CollageDialog(
            self,
            app_data_dir=self.app_data_dir,
            settings_store=self.settings_store,
            month_label=MONTH_SHORT_DE[month],
            year=year,
            month=month,
            on_apply=_on_apply,
            on_settings_changed=self._reload_providers,
            side=side,
            existing_page_image=existing_img,
            canvas_size=c_size,
            standalone=False,
        )

    def _open_free_studio_dialog(self) -> None:
        CollageDialog(
            self,
            app_data_dir=self.app_data_dir,
            settings_store=self.settings_store,
            month_label="Frei",
            year=self.var_year.get(),
            month=0,
            on_apply=None,
            on_settings_changed=self._reload_providers,
            side="front",
            existing_page_image=None,
            canvas_size=(1600, 1200),
            standalone=True,
        )

    def _clear_month_image(self) -> None:
        month = self.var_month.get()
        year = self.var_year.get()
        side = self.var_side.get()
        if side == "back":
            self.back_images.pop(month, None)
        else:
            self.month_images.pop(month, None)
        # Auch ein eventuell gespeichertes Studio-Projekt dieser Seite entfernen, damit Neustart wirklich sauber ist
        StudioProjectStore(self.app_data_dir / "projects").delete(year, month, side=side)
        self.var_status.set(f"● Bild & Studio-Projekt für {MONTH_SHORT_DE[month]} entfernt.")
        self._refresh_preview()

    def _generate_ai_image(self) -> None:
        tpl = self._current_template()
        month = self.var_month.get()
        year = self.var_year.get()
        cfg = self._current_provider_cfg()

        w, h = compute_page_canvas_size(
            orientation=tpl.orientation.value,
            month=month,
            side=self.var_side.get(),
            layout_style=tpl.layout_style,
            max_side=1280,
        )
        prompt, neg = build_calendar_prompt(
            month_label=f"{MONTH_SHORT_DE[month]} {year}",
            style=tpl.ai_style,
            paper_format=tpl.paper_format,
            orientation=tpl.orientation,
        )

        if cfg.get("kind") == "browser_bridge":
            self.clipboard_clear()
            self.clipboard_append(prompt)
            url = str(cfg.get("base_url", ""))
            if url.startswith("http"):
                webbrowser.open(url)
            self.var_status.set(f"● Prompt kopiert & {cfg['name']} im Browser geöffnet.")
            messagebox.showinfo(
                "Browser-Brücke",
                "Der fertige Prompt liegt in deiner Zwischenablage (Strg+V im Browser).\n"
                "Kopiere das fertige Bild anschließend dort und klicke hier auf 'Bild aus Zwischenablage einfügen'.",
                parent=self,
            )
            return

        try:
            provider = create_provider_from_config(cfg)
        except Exception as exc:
            if messagebox.askyesno(
                "KI-Anmeldung nötig",
                f"{exc}\n\nEinstellungen (⚙) jetzt direkt öffnen?",
                parent=self,
            ):
                self._open_settings("ai")
            return

        req = ImageRequest(prompt=prompt, negative_prompt=neg, width=w, height=h)
        self.btn_gen_ai.configure(state=tk.DISABLED)
        self.var_status.set(f"● Generiere KI-Bild für {MONTH_SHORT_DE[month]} via {cfg['name']}…")

        def worker() -> None:
            try:
                res = provider.generate(req)
                side_tag = "_back" if self.var_side.get() == "back" else ""
                out_file = self.app_data_dir / "images" / f"ai_{year}_{month:02d}{side_tag}_{uuid.uuid4().hex[:6]}.jpg"
                out_file.write_bytes(res.image_bytes)
                self.after(0, lambda: self._on_ai_done(month, out_file, None))
            except Exception as exc:
                err_msg = str(exc)
                self.after(0, lambda: self._on_ai_done(month, None, err_msg))

        threading.Thread(target=worker, daemon=True).start()

    def _on_ai_done(self, month: int, path: Path | None, error: str | None) -> None:
        self.btn_gen_ai.configure(state=tk.NORMAL)
        if error:
            self.var_status.set("● KI-Generierung fehlgeschlagen.")
            messagebox.showerror("KI-Fehler", error, parent=self)
            return
        if path:
            if self.var_side.get() == "back":
                self.back_images[month] = path
                self.month_back_styles[str(month)] = "custom_image"
                self.var_duplex.set(True)
                self._sync_back_style_dropdown()
                self.var_status.set(f"● KI-Rückseite für {MONTH_SHORT_DE[month]} gespeichert.")
            else:
                self.month_images[month] = path
                self.var_status.set(f"● KI-Bild für {MONTH_SHORT_DE[month]} gespeichert.")
            self._refresh_preview()

    def _export_pdf(self) -> None:
        year = self.var_year.get()
        tpl = self._current_template()
        settings = self.settings_store.load()
        out_dir = str(settings.get("general", {}).get("output_dir", "")).strip()
        default_name = f"Kalender_{year}_{tpl.paper_format.value}_{tpl.primary_state}.pdf"
        out = filedialog.asksaveasfilename(
            title="Druckfertiges PDF speichern",
            defaultextension=".pdf",
            initialdir=out_dir if out_dir and Path(out_dir).exists() else None,
            initialfile=default_name,
            filetypes=[("PDF-Dokument", "*.pdf")],
            parent=self,
        )
        if not out:
            return
        out_path = Path(out)
        self.var_status.set("● Erzeuge druckfertiges PDF…")

        def worker() -> None:
            try:
                vacations = self.vacation_provider.get_vacations(year, allow_online=True)
                year_data = self.calendar_engine.build_year(
                    year, tpl, custom_events=self.current_events, vacations=vacations, compact_events=True
                )
                self.pdf_renderer.render_year_pdf(
                    year=year,
                    template=tpl,
                    months_data=year_data,
                    output_path=out_path,
                    month_images=self.month_images,
                    vacations=vacations,
                    back_images=self.back_images,
                )
                self.after(0, lambda: self._on_pdf_done(out_path, None))
            except Exception as exc:
                err_msg = str(exc)
                self.after(0, lambda: self._on_pdf_done(None, err_msg))

        threading.Thread(target=worker, daemon=True).start()

    def _on_pdf_done(self, out_path: Path | None, error: str | None) -> None:
        if error:
            self.var_status.set("● PDF-Export fehlgeschlagen.")
            messagebox.showerror("Export-Fehler", error, parent=self)
            return
        if out_path:
            self.var_status.set(f"● Fertig! PDF gespeichert: {out_path.name}")
            action = self.settings_store.load().get("print", {}).get("after_export_action", "open")
            if action == "none":
                messagebox.showinfo("PDF fertig", f"Kalender erstellt:\n{out_path}", parent=self)
                return
            if messagebox.askyesno(
                "PDF fertig",
                f"Kalender erfolgreich erstellt:\n{out_path}\n\nDirekt öffnen?",
                parent=self,
            ):
                try:
                    os.startfile(str(out_path))  # type: ignore[attr-defined]
                except Exception:
                    pass


def run_gui() -> int:
    app = KalenderDingsApp()
    app.mainloop()
    return 0
