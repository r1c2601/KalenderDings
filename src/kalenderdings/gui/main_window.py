from __future__ import annotations

import os
import threading
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, simpledialog, ttk

from PIL import Image, ImageTk

from kalenderdings import __version__
from kalenderdings.core.ai_providers import (
    ASPECT_DIMENSIONS,
    STYLE_PRESETS,
    ComfyUIProvider,
    FalFluxProvider,
    ImageRequest,
    OpenAIDalleProvider,
    PollinationsProvider,
    build_calendar_prompt,
)
from kalenderdings.core.calendar_engine import CalendarEngine
from kalenderdings.core.holiday_provider import BUNDESLAENDER
from kalenderdings.core.models import (
    AIStyleConfig,
    CalendarTemplate,
    CalendarType,
    CustomEvent,
    Orientation,
    PaperFormat,
)
from kalenderdings.core.paths import seed_initial_data
from kalenderdings.core.renderer.pdf_engine import MONTH_SHORT_DE, PDFCalendarRenderer
from kalenderdings.core.settings_store import SettingsStore
from kalenderdings.core.template_manager import TemplateManager
from kalenderdings.core.vacation_provider import VacationProvider
from kalenderdings.gui.collage_dialog import CollageDialog
from kalenderdings.gui.event_editor import EventEditorDialog
from kalenderdings.gui.settings_dialog import SettingsDialog


class KalenderDingsApp(tk.Tk):
    def __init__(self) -> None:
        super().__init__()
        self.title(f"KalenderDings v{__version__} – Kalendergenerator (A4–A0)")
        self.geometry("1280x820")
        self.minsize(1060, 700)

        self.app_data_dir = seed_initial_data()
        self.template_manager = TemplateManager(self.app_data_dir)
        self.settings_store = SettingsStore(self.app_data_dir / "settings.json")
        self.calendar_engine = CalendarEngine()
        self.vacation_provider = VacationProvider(self.app_data_dir / "cache")
        self.pdf_renderer = PDFCalendarRenderer()

        self.current_events: list[CustomEvent] = []
        self.current_events_name: str | None = None
        self.month_images: dict[int, Path] = {}
        self._preview_photo: ImageTk.PhotoImage | None = None

        self._setup_style()
        self._init_vars()
        self._build_ui()
        self._load_initial_defaults()
        self._refresh_preview()

    def _setup_style(self) -> None:
        style = ttk.Style(self)
        if "clam" in style.theme_names():
            style.theme_use("clam")
        self.configure(bg="#1c232d")
        style.configure("TFrame", background="#1c232d")
        style.configure("Card.TFrame", background="#242e3b")
        style.configure("TLabel", background="#1c232d", foreground="#e6edf3", font=("Segoe UI", 9))
        style.configure(
            "Card.TLabel", background="#242e3b", foreground="#e6edf3", font=("Segoe UI", 9)
        )
        style.configure(
            "Header.TLabel",
            background="#1c232d",
            foreground="#f0f6fc",
            font=("Segoe UI", 11, "bold"),
        )
        style.configure(
            "TLabelframe",
            background="#242e3b",
            foreground="#9fb3c8",
            borderwidth=1,
        )
        style.configure(
            "TLabelframe.Label",
            background="#242e3b",
            foreground="#7cc4fa",
            font=("Segoe UI", 9, "bold"),
        )
        style.configure("TCheckbutton", background="#242e3b", foreground="#e6edf3")
        style.configure(
            "Accent.TButton",
            background="#1f6feb",
            foreground="#ffffff",
            font=("Segoe UI", 10, "bold"),
            padding=(12, 7),
        )
        style.map("Accent.TButton", background=[("active", "#388bfd")])

    def _init_vars(self) -> None:
        self.var_template_name = tk.StringVar(value="")
        self.var_year = tk.IntVar(value=2027)
        self.var_month = tk.IntVar(value=1)
        self.var_format = tk.StringVar(value=PaperFormat.A3.value)
        self.var_orientation = tk.StringVar(value=Orientation.PORTRAIT.value)
        self.var_cal_type = tk.StringVar(value=CalendarType.SPIRAL_SINGLE.value)
        self.var_bleed = tk.DoubleVar(value=3.0)
        self.var_theme = tk.StringVar(value="classic_light")
        self.var_state = tk.StringVar(value="SN")
        self.var_show_holidays = tk.BooleanVar(value=True)
        self.var_show_vacations = tk.BooleanVar(value=True)
        self.var_matrix_back = tk.BooleanVar(value=True)
        self.var_provider = tk.StringVar(value="pollinations")
        self.var_style = tk.StringVar(value="fotorealistisch")
        self.var_status = tk.StringVar(value="Bereit – Vorlage wählen oder direkt loslegen.")

    def _build_ui(self) -> None:
        footer = ttk.Frame(self, padding=(12, 8))
        footer.pack(side=tk.BOTTOM, fill=tk.X)
        ttk.Label(footer, textvariable=self.var_status).pack(side=tk.LEFT)
        ttk.Button(
            footer,
            text="PDF exportieren (Druckfertig)…",
            style="Accent.TButton",
            command=self._export_pdf,
        ).pack(side=tk.RIGHT)

        topbar = ttk.Frame(self, padding=(12, 8))
        topbar.pack(side=tk.TOP, fill=tk.X)
        ttk.Label(topbar, text="KalenderDings", style="Header.TLabel").pack(
            side=tk.LEFT, padx=(0, 16)
        )

        ttk.Label(topbar, text="Vorlage:").pack(side=tk.LEFT)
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

        ttk.Button(
            topbar, text="Eigene Termine (3 Spalten)…", command=self._open_event_editor
        ).pack(side=tk.RIGHT, padx=(6, 0))
        ttk.Button(topbar, text="KI-Logins / Keys…", command=self._open_settings).pack(
            side=tk.RIGHT, padx=(6, 0)
        )

        body = ttk.Frame(self, padding=(12, 4, 12, 4))
        body.pack(fill=tk.BOTH, expand=True)
        body.columnconfigure(0, weight=0, minsize=290)
        body.columnconfigure(1, weight=1)
        body.columnconfigure(2, weight=0, minsize=310)
        body.rowconfigure(0, weight=1)

        self._build_left_config(body)
        self._build_center_preview(body)
        self._build_right_ai(body)

    def _build_left_config(self, parent: ttk.Frame) -> None:
        left = ttk.Frame(parent)
        left.grid(row=0, column=0, sticky=tk.NSEW, padx=(0, 8))

        lf_fmt = ttk.LabelFrame(left, text="Format & Layout (A4–A0)", padding=10)
        lf_fmt.pack(fill=tk.X, pady=(0, 8))

        ttk.Label(lf_fmt, text="Format:", style="Card.TLabel").grid(
            row=0, column=0, sticky=tk.W, pady=3
        )
        cmb_fmt = ttk.Combobox(
            lf_fmt,
            textvariable=self.var_format,
            values=[f.value for f in PaperFormat],
            state="readonly",
            width=14,
        )
        cmb_fmt.grid(row=0, column=1, sticky=tk.EW, pady=3)
        cmb_fmt.bind("<<ComboboxSelected>>", lambda _e: self._refresh_preview())

        ttk.Label(lf_fmt, text="Ausrichtung:", style="Card.TLabel").grid(
            row=1, column=0, sticky=tk.W, pady=3
        )
        cmb_ori = ttk.Combobox(
            lf_fmt,
            textvariable=self.var_orientation,
            values=[o.value for o in Orientation],
            state="readonly",
            width=14,
        )
        cmb_ori.grid(row=1, column=1, sticky=tk.EW, pady=3)
        cmb_ori.bind("<<ComboboxSelected>>", lambda _e: self._refresh_preview())

        ttk.Label(lf_fmt, text="Kalendertyp:", style="Card.TLabel").grid(
            row=2, column=0, sticky=tk.W, pady=3
        )
        ttk.Combobox(
            lf_fmt,
            textvariable=self.var_cal_type,
            values=[t.value for t in CalendarType],
            state="readonly",
            width=14,
        ).grid(row=2, column=1, sticky=tk.EW, pady=3)

        ttk.Label(lf_fmt, text="Beschnitt (mm):", style="Card.TLabel").grid(
            row=3, column=0, sticky=tk.W, pady=3
        )
        ttk.Spinbox(
            lf_fmt, from_=0.0, to=10.0, increment=0.5, textvariable=self.var_bleed, width=12
        ).grid(row=3, column=1, sticky=tk.EW, pady=3)

        ttk.Label(lf_fmt, text="Design-Theme:", style="Card.TLabel").grid(
            row=4, column=0, sticky=tk.W, pady=3
        )
        cmb_theme = ttk.Combobox(
            lf_fmt,
            textvariable=self.var_theme,
            values=["classic_light", "dark_slate"],
            state="readonly",
            width=14,
        )
        cmb_theme.grid(row=4, column=1, sticky=tk.EW, pady=3)
        cmb_theme.bind("<<ComboboxSelected>>", lambda _e: self._refresh_preview())
        lf_fmt.columnconfigure(1, weight=1)

        lf_time = ttk.LabelFrame(left, text="Jahr & Monatsauswahl", padding=10)
        lf_time.pack(fill=tk.X, pady=(0, 8))

        row_y = ttk.Frame(lf_time, style="Card.TFrame")
        row_y.pack(fill=tk.X, pady=(0, 6))
        ttk.Label(row_y, text="Jahr:", style="Card.TLabel").pack(side=tk.LEFT)
        sp_y = ttk.Spinbox(
            row_y,
            from_=2025,
            to=2035,
            textvariable=self.var_year,
            width=8,
            command=self._refresh_preview,
        )
        sp_y.pack(side=tk.LEFT, padx=(8, 0))

        self.lst_months = tk.Listbox(
            lf_time,
            height=12,
            bg="#1b222c",
            fg="#e6edf3",
            selectbackground="#1f6feb",
            relief=tk.FLAT,
            exportselection=False,
        )
        for m in range(1, 13):
            self.lst_months.insert(tk.END, f"{m:02d} – {MONTH_SHORT_DE[m]}")
        self.lst_months.selection_set(0)
        self.lst_months.bind("<<ListboxSelect>>", self._on_month_select)
        self.lst_months.pack(fill=tk.X)

        lf_reg = ttk.LabelFrame(left, text="Feiertage & Schulferien", padding=10)
        lf_reg.pack(fill=tk.X)

        ttk.Label(lf_reg, text="Bundesland:", style="Card.TLabel").pack(anchor=tk.W)
        cmb_state = ttk.Combobox(
            lf_reg,
            textvariable=self.var_state,
            values=sorted(BUNDESLAENDER.keys()),
            state="readonly",
        )
        cmb_state.pack(fill=tk.X, pady=(2, 6))
        cmb_state.bind("<<ComboboxSelected>>", lambda _e: self._refresh_preview())

        ttk.Checkbutton(
            lf_reg,
            text="Feiertage einblenden",
            variable=self.var_show_holidays,
            command=self._refresh_preview,
        ).pack(anchor=tk.W)
        ttk.Checkbutton(
            lf_reg,
            text="Schulferien markieren",
            variable=self.var_show_vacations,
            command=self._refresh_preview,
        ).pack(anchor=tk.W)
        ttk.Checkbutton(
            lf_reg,
            text="Ferien-Matrix auf Rückseite (40°)",
            variable=self.var_matrix_back,
        ).pack(anchor=tk.W)

    def _build_center_preview(self, parent: ttk.Frame) -> None:
        center = ttk.LabelFrame(parent, text="Live-Vorschau (aktueller Monat)", padding=10)
        center.grid(row=0, column=1, sticky=tk.NSEW, padx=4)

        self.canvas = tk.Canvas(center, bg="#131922", highlightthickness=0)
        self.canvas.pack(fill=tk.BOTH, expand=True)
        self.canvas.bind("<Configure>", lambda _e: self._refresh_preview())

    def _build_right_ai(self, parent: ttk.Frame) -> None:
        right = ttk.LabelFrame(parent, text="KI-Bildassistent & Monatsbild", padding=10)
        right.grid(row=0, column=2, sticky=tk.NSEW, padx=(8, 0))

        ttk.Label(right, text="KI-Anbieter:", style="Card.TLabel").pack(anchor=tk.W)
        ttk.Combobox(
            right,
            textvariable=self.var_provider,
            values=["pollinations", "openai_dalle", "fal_flux", "comfyui"],
            state="readonly",
        ).pack(fill=tk.X, pady=(2, 8))

        ttk.Label(right, text="Stil-Preset:", style="Card.TLabel").pack(anchor=tk.W)
        ttk.Combobox(
            right,
            textvariable=self.var_style,
            values=list(STYLE_PRESETS.keys()),
            state="readonly",
        ).pack(fill=tk.X, pady=(2, 8))

        ttk.Label(right, text="Motiv-Beschreibung (Prompt):", style="Card.TLabel").pack(
            anchor=tk.W
        )
        self.txt_prompt = tk.Text(
            right,
            height=6,
            bg="#1b222c",
            fg="#e6edf3",
            insertbackground="#ffffff",
            relief=tk.FLAT,
            wrap=tk.WORD,
            font=("Segoe UI", 9),
        )
        self.txt_prompt.pack(fill=tk.X, pady=(2, 8))

        self.btn_gen_ai = ttk.Button(
            right, text="KI-Bild für diesen Monat generieren", command=self._generate_ai_image
        )
        self.btn_gen_ai.pack(fill=tk.X, pady=(0, 6))

        ttk.Button(
            right, text="Eigenes Foto für diesen Monat wählen…", command=self._choose_local_image
        ).pack(fill=tk.X, pady=(0, 6))

        ttk.Button(
            right, text="Collage erstellen (2–6 Fotos)…", command=self._open_collage_dialog
        ).pack(fill=tk.X, pady=(0, 6))

        ttk.Button(
            right, text="Bild für diesen Monat entfernen", command=self._clear_month_image
        ).pack(fill=tk.X, pady=(0, 12))

        self.lbl_events_info = ttk.Label(
            right,
            text="Eigene Termine: 0 aktiv",
            style="Card.TLabel",
            wraplength=280,
        )
        self.lbl_events_info.pack(anchor=tk.W, pady=(8, 0))

    def _load_initial_defaults(self) -> None:
        templates = self.template_manager.list_templates()
        if templates:
            self.var_template_name.set(templates[0])
            self._load_template(silent=True)

    def _current_template(self) -> CalendarTemplate:
        return CalendarTemplate(
            name=self.var_template_name.get().strip() or f"Kalender {self.var_year.get()}",
            calendar_type=CalendarType(self.var_cal_type.get()),
            paper_format=PaperFormat(self.var_format.get()),
            orientation=Orientation(self.var_orientation.get()),
            bleed_mm=float(self.var_bleed.get()),
            theme=self.var_theme.get(),
            primary_state=self.var_state.get(),
            show_holidays=bool(self.var_show_holidays.get()),
            show_school_holidays=bool(self.var_show_vacations.get()),
            vacation_matrix_back_cover=bool(self.var_matrix_back.get()),
            vacation_matrix_rotation_deg=40.0,
            events_file=self.current_events_name,
            ai_style=AIStyleConfig(
                provider=self.var_provider.get(),
                style_preset=self.var_style.get(),
                base_prompt=self.txt_prompt.get("1.0", tk.END).strip(),
            ),
        )

    def _on_month_select(self, _event=None) -> None:
        sel = self.lst_months.curselection()
        if sel:
            self.var_month.set(sel[0] + 1)
            self._refresh_preview()

    def _refresh_preview(self) -> None:
        self.canvas.delete("all")
        cw = max(self.canvas.winfo_width(), 380)
        ch = max(self.canvas.winfo_height(), 460)

        tpl = self._current_template()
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
            x0, y0, x0 + page_w, y0 + page_h, fill=bg, outline="#4b5563", width=2
        )

        margin = page_w * 0.06
        img_x0 = x0 + margin
        img_y0 = y0 + margin * 1.2
        img_w = page_w - 2 * margin
        img_h = page_h * 0.44
        month = self.var_month.get()
        year = self.var_year.get()

        img_path = self.month_images.get(month)
        if img_path and img_path.exists():
            try:
                with Image.open(img_path) as im:
                    im_copy = im.convert("RGB")
                    im_copy.thumbnail((max(10, int(img_w)), max(10, int(img_h))))
                    self._preview_photo = ImageTk.PhotoImage(im_copy)
                    self.canvas.create_image(
                        img_x0 + img_w / 2, img_y0 + img_h / 2, image=self._preview_photo
                    )
            except Exception:
                self._draw_placeholder_box(img_x0, img_y0, img_w, img_h, month, year, is_dark)
        else:
            self._draw_placeholder_box(img_x0, img_y0, img_w, img_h, month, year, is_dark)

        title_y = img_y0 + img_h + page_h * 0.05
        self.canvas.create_text(
            x0 + page_w / 2,
            title_y,
            text=f"{MONTH_SHORT_DE[month].upper()} {year}",
            fill=fg,
            font=("Segoe UI", max(10, int(page_w * 0.04)), "bold"),
        )

        vacations = self.vacation_provider.get_vacations(year, allow_online=False)
        entries = self.calendar_engine.build_month(
            year,
            month,
            tpl,
            custom_events=self.current_events,
            vacations=vacations,
            compact_events=True,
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
                    rx,
                    ry,
                    rx + col_w,
                    ry + row_h,
                    fill=cell_bg,
                    outline="#374151" if is_dark else "#d1d5db",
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
                            fill="#60a5fa" if is_dark else "#1d4ed8",
                            font=("Segoe UI", max(6, int(page_w * 0.014))),
                        )

        self.lbl_events_info.configure(
            text=f"Eigene Termine: {len(self.current_events)} aktiv"
            + (f" ({self.current_events_name})" if self.current_events_name else "")
        )

    def _draw_placeholder_box(
        self, x: float, y: float, w: float, h: float, month: int, year: int, is_dark: bool
    ) -> None:
        self.canvas.create_rectangle(
            x,
            y,
            x + w,
            y + h,
            fill="#273242" if is_dark else "#f1f5f9",
            outline="#475569" if is_dark else "#cbd5e1",
            dash=(4, 3),
        )
        self.canvas.create_text(
            x + w / 2,
            y + h / 2,
            text=f"Bildbereich – {MONTH_SHORT_DE[month]} {year}\n(KI generieren oder Foto wählen)",
            fill="#94a3b8",
            justify=tk.CENTER,
            font=("Segoe UI", 9),
        )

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
        self.var_bleed.set(tpl.bleed_mm)
        self.var_theme.set(tpl.theme)
        self.var_state.set(tpl.primary_state)
        self.var_show_holidays.set(tpl.show_holidays)
        self.var_show_vacations.set(tpl.show_school_holidays)
        self.var_matrix_back.set(tpl.vacation_matrix_back_cover)
        self.var_provider.set(tpl.ai_style.provider)
        self.var_style.set(tpl.ai_style.style_preset)
        self.txt_prompt.delete("1.0", tk.END)
        self.txt_prompt.insert("1.0", tpl.ai_style.base_prompt)

        if tpl.events_file:
            try:
                self.current_events = self.template_manager.load_events(tpl.events_file)
                self.current_events_name = tpl.events_file
            except FileNotFoundError:
                self.current_events = []
                self.current_events_name = None
        self.var_status.set(f"Vorlage '{tpl.name}' geladen.")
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
        self.var_status.set(f"Vorlage gespeichert: {saved_path.name}")

    def _open_event_editor(self) -> None:
        def _on_apply(events: list[CustomEvent], list_name: str | None) -> None:
            self.current_events = events
            self.current_events_name = list_name
            self.var_status.set(f"{len(events)} eigene Termine übernommen.")
            self._refresh_preview()

        EventEditorDialog(
            self,
            self.template_manager,
            self.current_events,
            self.current_events_name,
            _on_apply,
        )

    def _open_settings(self) -> None:
        SettingsDialog(self, self.settings_store)

    def _choose_local_image(self) -> None:
        path = filedialog.askopenfilename(
            title="Monatsbild auswählen",
            filetypes=[("Bilder", "*.jpg *.jpeg *.png *.webp *.bmp"), ("Alle Dateien", "*.*")],
            parent=self,
        )
        if path:
            month = self.var_month.get()
            self.month_images[month] = Path(path)
            self.var_status.set(f"Foto für {MONTH_SHORT_DE[month]} gesetzt.")
            self._refresh_preview()

    def _open_collage_dialog(self) -> None:
        month = self.var_month.get()
        year = self.var_year.get()

        def _on_apply(collage_path: Path) -> None:
            self.month_images[month] = collage_path
            self.var_status.set(f"Collage für {MONTH_SHORT_DE[month]} übernommen.")
            self._refresh_preview()

        CollageDialog(
            self,
            app_data_dir=self.app_data_dir,
            settings_store=self.settings_store,
            default_provider=self.var_provider.get(),
            month_label=MONTH_SHORT_DE[month],
            year=year,
            month=month,
            on_apply=_on_apply,
        )

    def _clear_month_image(self) -> None:
        month = self.var_month.get()
        self.month_images.pop(month, None)
        self._refresh_preview()

    def _generate_ai_image(self) -> None:
        tpl = self._current_template()
        month = self.var_month.get()
        year = self.var_year.get()
        provider_name = tpl.ai_style.provider
        settings = self.settings_store.load().get("providers", {})

        try:
            if provider_name == "pollinations":
                provider = PollinationsProvider()
            elif provider_name == "openai_dalle":
                provider = OpenAIDalleProvider(api_key=settings.get("openai_api_key", ""))
            elif provider_name == "fal_flux":
                provider = FalFluxProvider(api_key=settings.get("fal_api_key", ""))
            else:
                provider = ComfyUIProvider(
                    base_url=settings.get("comfyui_url", "http://127.0.0.1:8188")
                )
        except Exception as exc:
            messagebox.showwarning("KI-Anmeldung nötig", str(exc), parent=self)
            return

        w, h = ASPECT_DIMENSIONS.get((tpl.paper_format, tpl.orientation), (1024, 1280))
        prompt, neg = build_calendar_prompt(
            month_label=f"{MONTH_SHORT_DE[month]} {year}",
            style=tpl.ai_style,
            paper_format=tpl.paper_format,
            orientation=tpl.orientation,
        )
        req = ImageRequest(prompt=prompt, negative_prompt=neg, width=w, height=h)

        self.btn_gen_ai.configure(state=tk.DISABLED)
        self.var_status.set(f"Generiere KI-Bild für {MONTH_SHORT_DE[month]} via {provider_name}…")

        def worker() -> None:
            try:
                res = provider.generate(req)
                out_file = self.app_data_dir / "images" / f"month_{year}_{month:02d}.jpg"
                out_file.write_bytes(res.image_bytes)
                self.after(0, lambda: self._on_ai_done(month, out_file, None))
            except Exception as exc:
                err_msg = str(exc)
                self.after(0, lambda: self._on_ai_done(month, None, err_msg))

        threading.Thread(target=worker, daemon=True).start()

    def _on_ai_done(self, month: int, path: Path | None, error: str | None) -> None:
        self.btn_gen_ai.configure(state=tk.NORMAL)
        if error:
            self.var_status.set("KI-Generierung fehlgeschlagen.")
            messagebox.showerror("KI-Fehler", error, parent=self)
            return
        if path:
            self.month_images[month] = path
            self.var_status.set(f"KI-Bild für {MONTH_SHORT_DE[month]} gespeichert.")
            self._refresh_preview()

    def _export_pdf(self) -> None:
        year = self.var_year.get()
        tpl = self._current_template()
        default_name = f"Kalender_{year}_{tpl.paper_format.value}_{tpl.primary_state}.pdf"
        out = filedialog.asksaveasfilename(
            title="Druckfertiges PDF speichern",
            defaultextension=".pdf",
            initialfile=default_name,
            filetypes=[("PDF-Dokument", "*.pdf")],
            parent=self,
        )
        if not out:
            return
        out_path = Path(out)
        self.var_status.set("Erzeuge druckfertiges PDF…")

        def worker() -> None:
            try:
                vacations = self.vacation_provider.get_vacations(year, allow_online=True)
                year_data = self.calendar_engine.build_year(
                    year,
                    tpl,
                    custom_events=self.current_events,
                    vacations=vacations,
                    compact_events=True,
                )
                self.pdf_renderer.render_year_pdf(
                    year=year,
                    template=tpl,
                    months_data=year_data,
                    output_path=out_path,
                    month_images=self.month_images,
                    vacations=vacations,
                )
                self.after(0, lambda: self._on_pdf_done(out_path, None))
            except Exception as exc:
                err_msg = str(exc)
                self.after(0, lambda: self._on_pdf_done(None, err_msg))

        threading.Thread(target=worker, daemon=True).start()

    def _on_pdf_done(self, out_path: Path | None, error: str | None) -> None:
        if error:
            self.var_status.set("PDF-Export fehlgeschlagen.")
            messagebox.showerror("Export-Fehler", error, parent=self)
            return
        if out_path:
            self.var_status.set(f"Fertig! PDF gespeichert: {out_path.name}")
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
