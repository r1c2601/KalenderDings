from __future__ import annotations

import copy
import os
import re
import threading
import tkinter as tk
import webbrowser
from collections.abc import Callable
from pathlib import Path
from tkinter import filedialog, messagebox, ttk
from typing import Any

from kalenderdings.core.ai_providers.base import ImageRequest
from kalenderdings.core.ai_providers.registry import (
    create_provider_from_config,
    provider_status_label,
)
from kalenderdings.core.holiday_provider import BUNDESLAENDER
from kalenderdings.core.models import Orientation, PaperFormat
from kalenderdings.core.paths import get_app_data_dir
from kalenderdings.core.printers import list_installed_printers
from kalenderdings.core.renderer.collage_engine import COLLAGE_LAYOUTS
from kalenderdings.core.renderer.cutout import CUTOUT_MODES, is_local_rembg_available
from kalenderdings.core.renderer.textures import TEXTURE_PRESETS
from kalenderdings.core.settings_store import SettingsStore
from kalenderdings.gui.theme import PALETTE, apply_ultrachic_theme


class AddProviderDialog(tk.Toplevel):
    """Firefox-Stil: Eigenen KI-Anbieter (OpenAI-kompatibel, URL-Vorlage oder Browser-Brücke) anlegen."""

    def __init__(self, parent: tk.Misc, on_save: Callable[[dict[str, Any]], None]) -> None:
        super().__init__(parent)
        self.title("Eigenen KI-Anbieter hinzufügen")
        self.geometry("500x360")
        self.resizable(False, False)
        self.transient(parent)
        self.grab_set()
        apply_ultrachic_theme(self)
        self.on_save = on_save

        frm = ttk.Frame(self, padding=16)
        frm.pack(fill=tk.BOTH, expand=True)

        self.var_name = tk.StringVar(value="Mein KI-Dienst")
        self.var_kind = tk.StringVar(value="openai_compatible")
        self.var_url = tk.StringVar(value="https://api.example.com/v1/images/generations")
        self.var_model = tk.StringVar(value="gpt-image-1")
        self.var_key = tk.StringVar(value="")

        ttk.Label(frm, text="Anzeigename:").grid(row=0, column=0, sticky=tk.W, pady=5)
        ttk.Entry(frm, textvariable=self.var_name, width=38).grid(row=0, column=1, sticky=tk.EW, pady=5)

        ttk.Label(frm, text="Anbieter-Typ:").grid(row=1, column=0, sticky=tk.W, pady=5)
        ttk.Combobox(
            frm,
            textvariable=self.var_kind,
            values=["openai_compatible", "url_template", "browser_bridge"],
            state="readonly",
            width=36,
        ).grid(row=1, column=1, sticky=tk.EW, pady=5)

        ttk.Label(frm, text="URL / Endpunkt:").grid(row=2, column=0, sticky=tk.W, pady=5)
        ttk.Entry(frm, textvariable=self.var_url, width=38).grid(row=2, column=1, sticky=tk.EW, pady=5)

        ttk.Label(frm, text="Modell (optional):").grid(row=3, column=0, sticky=tk.W, pady=5)
        ttk.Entry(frm, textvariable=self.var_model, width=38).grid(row=3, column=1, sticky=tk.EW, pady=5)

        ttk.Label(frm, text="API-Key (optional):").grid(row=4, column=0, sticky=tk.W, pady=5)
        ttk.Entry(frm, textvariable=self.var_key, width=38, show="*").grid(
            row=4, column=1, sticky=tk.EW, pady=5
        )

        hint = (
            "Tipps:\n"
            "• openai_compatible: Cloud- & Lokal-APIs (OpenAI, LM Studio, LocalAI)\n"
            "• url_template: URL mit {prompt}, {width}, {height}\n"
            "• browser_bridge: Kopiert Prompt & öffnet Web-URL (z. B. gemini.google.com)"
        )
        ttk.Label(frm, text=hint, foreground=PALETTE["fg_secondary"], justify=tk.LEFT).grid(
            row=5, column=0, columnspan=2, sticky=tk.W, pady=(10, 12)
        )

        btns = ttk.Frame(frm)
        btns.grid(row=6, column=0, columnspan=2, sticky=tk.E)
        ttk.Button(btns, text="Abbrechen", command=self.destroy).pack(side=tk.RIGHT, padx=(6, 0))
        ttk.Button(btns, text="Hinzufügen", style="Accent.TButton", command=self._submit).pack(
            side=tk.RIGHT
        )
        frm.columnconfigure(1, weight=1)

    def _submit(self) -> None:
        name = self.var_name.get().strip()
        url = self.var_url.get().strip()
        if not name or not url:
            messagebox.showwarning("Fehlende Angaben", "Name und URL dürfen nicht leer sein.", parent=self)
            return
        slug = re.sub(r"[^a-zA-Z0-9_]+", "_", name.lower()).strip("_") or "custom"
        entry = {
            "id": f"custom_{slug}",
            "name": name,
            "kind": self.var_kind.get(),
            "enabled": True,
            "builtin": False,
            "api_key": self.var_key.get().strip(),
            "base_url": url,
            "model": self.var_model.get().strip(),
            "help_url": url if url.startswith("http") else "",
            "badge": "Eigener",
        }
        self.on_save(entry)
        self.destroy()


class SettingsDialog(tk.Toplevel):
    """Zentrales Einstellungsfenster hinter dem Zahnrad (⚙) mit 5 Rubriken."""

    SECTIONS = [
        ("general", "📁  Allgemein & Pfade"),
        ("ai", "🤖  KI-Anbieter"),
        ("print", "🖨  Druck & PDF"),
        ("collage", "🖼  Collage & Freistellen"),
        ("guide", "📖  Kurzanleitung"),
    ]

    def __init__(
        self,
        parent: tk.Misc,
        store: SettingsStore,
        initial_section: str = "ai",
        on_saved: Callable[[], None] | None = None,
    ) -> None:
        super().__init__(parent)
        self.title("KalenderDings – Einstellungen")
        self.geometry("980x640")
        self.minsize(860, 560)
        self.transient(parent)
        self.grab_set()
        apply_ultrachic_theme(self)

        self.store = store
        self.on_saved = on_saved
        self.data: dict[str, Any] = copy.deepcopy(self.store.load())
        self.active_section = initial_section
        self.selected_provider_idx: int | None = None

        self.nav_buttons: dict[str, ttk.Button] = {}
        self.section_frames: dict[str, ttk.Frame] = {}
        self.var_footer_status = tk.StringVar(
            value=f"Standard-KI: {self.data.get('default_provider', 'pollinations')}"
        )

        self._build_layout()
        self._switch_section(initial_section)

    def _build_layout(self) -> None:
        # Footer
        footer = ttk.Frame(self, padding=(14, 10))
        footer.pack(side=tk.BOTTOM, fill=tk.X)
        ttk.Label(footer, textvariable=self.var_footer_status, foreground=PALETTE["fg_secondary"]).pack(
            side=tk.LEFT
        )
        ttk.Button(footer, text="Abbrechen", command=self.destroy).pack(side=tk.RIGHT, padx=(8, 0))
        ttk.Button(
            footer,
            text="Speichern & Übernehmen",
            style="Accent.TButton",
            command=self._save_all,
        ).pack(side=tk.RIGHT)

        # Body: Sidebar links + Content rechts
        body = ttk.Frame(self)
        body.pack(fill=tk.BOTH, expand=True)

        sidebar = ttk.Frame(body, style="Sidebar.TFrame", width=215, padding=(10, 14))
        sidebar.pack(side=tk.LEFT, fill=tk.Y)
        sidebar.pack_propagate(False)

        for key, label in self.SECTIONS:
            if key == "guide":
                ttk.Separator(sidebar, orient=tk.HORIZONTAL).pack(fill=tk.X, pady=12)
            btn = ttk.Button(
                sidebar,
                text=label,
                style="Nav.TButton",
                command=lambda k=key: self._switch_section(k),
            )
            btn.pack(fill=tk.X, pady=2)
            self.nav_buttons[key] = btn

        self.content_area = ttk.Frame(body, padding=18)
        self.content_area.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

        self._build_general_section()
        self._build_ai_section()
        self._build_print_section()
        self._build_collage_section()
        self._build_guide_section()

    def _switch_section(self, key: str) -> None:
        self.active_section = key
        for k, frame in self.section_frames.items():
            frame.pack_forget()
            self.nav_buttons[k].configure(
                style="NavActive.TButton" if k == key else "Nav.TButton"
            )
        self.section_frames[key].pack(fill=tk.BOTH, expand=True)

    # --- 1. Allgemein & Pfade ---
    def _build_general_section(self) -> None:
        frm = ttk.Frame(self.content_area)
        self.section_frames["general"] = frm

        ttk.Label(frm, text="Allgemein & Pfade", style="SectionTitle.TLabel").pack(anchor=tk.W)
        ttk.Label(
            frm,
            text="Standardwerte für neue Kalender und lokaler Speicherort.",
            foreground=PALETTE["fg_secondary"],
        ).pack(anchor=tk.W, pady=(2, 14))

        gen = self.data.get("general", {})
        self.var_out_dir = tk.StringVar(value=str(gen.get("output_dir", "")))
        self.var_def_fmt = tk.StringVar(value=str(gen.get("default_format", "A3")))
        self.var_def_ori = tk.StringVar(value=str(gen.get("default_orientation", "portrait")))
        self.var_def_state = tk.StringVar(value=str(gen.get("default_state", "SN")))
        self.var_def_theme = tk.StringVar(value=str(gen.get("default_pdf_theme", "classic_light")))

        card = ttk.LabelFrame(frm, text="Standard-Einstellungen", padding=12)
        card.pack(fill=tk.X, pady=(0, 12))

        ttk.Label(card, text="Standard-Format:", style="Card.TLabel").grid(row=0, column=0, sticky=tk.W, pady=5)
        ttk.Combobox(
            card, textvariable=self.var_def_fmt, values=[f.value for f in PaperFormat], state="readonly", width=18
        ).grid(row=0, column=1, sticky=tk.W, padx=(10, 0), pady=5)

        ttk.Label(card, text="Standard-Ausrichtung:", style="Card.TLabel").grid(row=1, column=0, sticky=tk.W, pady=5)
        ttk.Combobox(
            card, textvariable=self.var_def_ori, values=[o.value for o in Orientation], state="readonly", width=18
        ).grid(row=1, column=1, sticky=tk.W, padx=(10, 0), pady=5)

        ttk.Label(card, text="Standard-Bundesland:", style="Card.TLabel").grid(row=2, column=0, sticky=tk.W, pady=5)
        ttk.Combobox(
            card, textvariable=self.var_def_state, values=sorted(BUNDESLAENDER.keys()), state="readonly", width=18
        ).grid(row=2, column=1, sticky=tk.W, padx=(10, 0), pady=5)

        ttk.Label(card, text="PDF-Design-Theme:", style="Card.TLabel").grid(row=3, column=0, sticky=tk.W, pady=5)
        ttk.Combobox(
            card, textvariable=self.var_def_theme, values=["classic_light", "dark_slate"], state="readonly", width=18
        ).grid(row=3, column=1, sticky=tk.W, padx=(10, 0), pady=5)

        card_paths = ttk.LabelFrame(frm, text="Speicherorte", padding=12)
        card_paths.pack(fill=tk.X)

        ttk.Label(card_paths, text="Standard-PDF-Ordner:", style="Card.TLabel").grid(row=0, column=0, sticky=tk.W, pady=5)
        ttk.Entry(card_paths, textvariable=self.var_out_dir, width=44).grid(row=0, column=1, sticky=tk.EW, padx=8, pady=5)
        ttk.Button(card_paths, text="Wählen…", command=self._pick_out_dir).grid(row=0, column=2, pady=5)

        ttk.Label(
            card_paths,
            text=f"App-Datenordner: {get_app_data_dir()}",
            style="Muted.TLabel",
        ).grid(row=1, column=0, columnspan=2, sticky=tk.W, pady=(8, 0))
        ttk.Button(card_paths, text="Datenordner öffnen", command=self._open_data_dir).grid(
            row=1, column=2, pady=(8, 0)
        )
        card_paths.columnconfigure(1, weight=1)

    def _pick_out_dir(self) -> None:
        chosen = filedialog.askdirectory(parent=self)
        if chosen:
            self.var_out_dir.set(chosen)

    def _open_data_dir(self) -> None:
        folder = get_app_data_dir()
        try:
            os.startfile(str(folder))  # type: ignore[attr-defined]
        except Exception:
            webbrowser.open(folder.as_uri())

    # --- 2. KI-Anbieter (Firefox-Stil) ---
    def _build_ai_section(self) -> None:
        frm = ttk.Frame(self.content_area)
        self.section_frames["ai"] = frm

        ttk.Label(frm, text="KI-Anbieter verwalten", style="SectionTitle.TLabel").pack(anchor=tk.W)
        ttk.Label(
            frm,
            text="Konfiguriere Bildgeneratoren, API-Schlüssel und eigene Endpunkte (Firefox-Stil).",
            foreground=PALETTE["fg_secondary"],
        ).pack(anchor=tk.W, pady=(2, 10))

        # Liste
        list_card = ttk.LabelFrame(frm, text="Verfügbare Anbieter", padding=8)
        list_card.pack(fill=tk.BOTH, expand=True, pady=(0, 10))

        cols = ("name", "badge", "status", "kind")
        self.tree_ai = ttk.Treeview(list_card, columns=cols, show="headings", height=6, selectmode="browse")
        self.tree_ai.heading("name", text="Anbieter")
        self.tree_ai.heading("badge", text="Typ / Badge")
        self.tree_ai.heading("status", text="Status")
        self.tree_ai.heading("kind", text="Schnittstelle")
        self.tree_ai.column("name", width=220)
        self.tree_ai.column("badge", width=110, anchor=tk.CENTER)
        self.tree_ai.column("status", width=180)
        self.tree_ai.column("kind", width=120, anchor=tk.CENTER)
        self.tree_ai.pack(fill=tk.BOTH, expand=True)
        self.tree_ai.bind("<<TreeviewSelect>>", self._on_provider_select)

        btn_bar = ttk.Frame(list_card, style="Card.TFrame")
        btn_bar.pack(fill=tk.X, pady=(8, 0))
        ttk.Button(btn_bar, text="+ Hinzufügen", style="Accent.TButton", command=self._add_provider).pack(
            side=tk.LEFT, padx=(0, 6)
        )
        ttk.Button(btn_bar, text="★ Als Standard", command=self._set_default_provider).pack(
            side=tk.LEFT, padx=(0, 6)
        )
        ttk.Button(btn_bar, text="✓ Testen", style="Amber.TButton", command=self._test_provider).pack(
            side=tk.LEFT, padx=(0, 6)
        )
        ttk.Button(btn_bar, text="Entfernen", style="Danger.TButton", command=self._delete_provider).pack(
            side=tk.RIGHT
        )

        # Detail-Karte für ausgewählten Anbieter
        det = ttk.LabelFrame(frm, text="Details & Schlüssel für ausgewählten Anbieter", padding=10)
        det.pack(fill=tk.X)

        self.var_p_key = tk.StringVar()
        self.var_p_url = tk.StringVar()
        self.var_p_model = tk.StringVar()
        self.var_p_help = tk.StringVar()

        ttk.Label(det, text="API-Key / Token:", style="Card.TLabel").grid(row=0, column=0, sticky=tk.W, pady=3)
        self.ent_p_key = ttk.Entry(det, textvariable=self.var_p_key, show="*", width=44)
        self.ent_p_key.grid(row=0, column=1, sticky=tk.EW, padx=8, pady=3)
        self.btn_p_help = ttk.Button(det, text="Key-Seite öffnen ↗", command=self._open_provider_help)
        self.btn_p_help.grid(row=0, column=2, pady=3)

        ttk.Label(det, text="Server / Endpunkt:", style="Card.TLabel").grid(row=1, column=0, sticky=tk.W, pady=3)
        ttk.Entry(det, textvariable=self.var_p_url, width=44).grid(row=1, column=1, sticky=tk.EW, padx=8, pady=3)

        ttk.Label(det, text="Modell (optional):", style="Card.TLabel").grid(row=2, column=0, sticky=tk.W, pady=3)
        ttk.Entry(det, textvariable=self.var_p_model, width=44).grid(row=2, column=1, sticky=tk.EW, padx=8, pady=3)
        ttk.Button(det, text="Änderungen übernehmen", command=self._apply_provider_edits).grid(
            row=2, column=2, pady=3
        )
        det.columnconfigure(1, weight=1)

        self._refresh_provider_tree()

    def _refresh_provider_tree(self) -> None:
        for item in self.tree_ai.get_children():
            self.tree_ai.delete(item)
        default_id = self.data.get("default_provider", "pollinations")
        for idx, p in enumerate(self.data.get("ai_providers", [])):
            star = "★ " if p.get("id") == default_id else "   "
            badge = "★ Standard" if p.get("id") == default_id else str(p.get("badge", ""))
            self.tree_ai.insert(
                "",
                tk.END,
                iid=str(idx),
                values=(
                    f"{star}{p.get('name', '')}",
                    badge,
                    provider_status_label(p),
                    p.get("kind", ""),
                ),
            )
        if self.selected_provider_idx is not None and 0 <= self.selected_provider_idx < len(
            self.data.get("ai_providers", [])
        ):
            self.tree_ai.selection_set(str(self.selected_provider_idx))

    def _on_provider_select(self, _e=None) -> None:
        sel = self.tree_ai.selection()
        if not sel:
            return
        idx = int(sel[0])
        self.selected_provider_idx = idx
        p = self.data["ai_providers"][idx]
        self.var_p_key.set(str(p.get("api_key", "")))
        self.var_p_url.set(str(p.get("base_url", "")))
        self.var_p_model.set(str(p.get("model", "")))
        self.var_p_help.set(str(p.get("help_url", "")))

    def _apply_provider_edits(self) -> None:
        if self.selected_provider_idx is None:
            return
        p = self.data["ai_providers"][self.selected_provider_idx]
        p["api_key"] = self.var_p_key.get().strip()
        p["base_url"] = self.var_p_url.get().strip()
        p["model"] = self.var_p_model.get().strip()
        self._refresh_provider_tree()
        self.var_footer_status.set(f"Details für '{p['name']}' aktualisiert.")

    def _add_provider(self) -> None:
        def _on_add(entry: dict[str, Any]) -> None:
            self.data["ai_providers"].append(entry)
            self.selected_provider_idx = len(self.data["ai_providers"]) - 1
            self._refresh_provider_tree()
            self._on_provider_select()

        AddProviderDialog(self, _on_add)

    def _set_default_provider(self) -> None:
        if self.selected_provider_idx is None:
            return
        p = self.data["ai_providers"][self.selected_provider_idx]
        self.data["default_provider"] = p["id"]
        self.var_footer_status.set(f"Standard-KI gesetzt: {p['name']}")
        self._refresh_provider_tree()

    def _delete_provider(self) -> None:
        if self.selected_provider_idx is None:
            return
        p = self.data["ai_providers"][self.selected_provider_idx]
        if p.get("builtin"):
            messagebox.showinfo(
                "Eingebauter Anbieter",
                "Eingebaute Anbieter können nicht gelöscht werden (du kannst einfach den Key leer lassen).",
                parent=self,
            )
            return
        self.data["ai_providers"].pop(self.selected_provider_idx)
        self.selected_provider_idx = None
        self._refresh_provider_tree()

    def _open_provider_help(self) -> None:
        url = self.var_p_help.get().strip()
        if url.startswith("http"):
            webbrowser.open(url)

    def _test_provider(self) -> None:
        if self.selected_provider_idx is None:
            messagebox.showinfo("Hinweis", "Bitte zuerst einen Anbieter in der Liste anklicken.", parent=self)
            return
        self._apply_provider_edits()
        p = self.data["ai_providers"][self.selected_provider_idx]
        if p.get("kind") == "browser_bridge":
            messagebox.showinfo(
                "Browser-Brücke bereit",
                f"Bei '{p['name']}' wird der Prompt kopiert und {p.get('base_url')} im Browser geöffnet.",
                parent=self,
            )
            return

        self.var_footer_status.set(f"Teste Verbindung zu {p['name']}…")

        def worker() -> None:
            try:
                prov = create_provider_from_config(p)
                if p.get("kind") == "pollinations":
                    res = prov.generate(ImageRequest(prompt="blue sky minimal", width=256, height=256))
                    msg = f"Erfolgreich! ({len(res.image_bytes)} Bytes empfangen)"
                else:
                    msg = f"Konfiguration gültig für '{prov.name}' (Key/URL gesetzt)."
                self.after(0, lambda: self._on_test_done(True, msg))
            except Exception as exc:
                err = str(exc)
                self.after(0, lambda: self._on_test_done(False, err))

        threading.Thread(target=worker, daemon=True).start()

    def _on_test_done(self, ok: bool, msg: str) -> None:
        self.var_footer_status.set(msg if ok else "Verbindungstest fehlgeschlagen.")
        if ok:
            messagebox.showinfo("Verbindungstest OK", msg, parent=self)
        else:
            messagebox.showwarning("Test-Hinweis", msg, parent=self)

    # --- 3. Druck & PDF ---
    def _build_print_section(self) -> None:
        frm = ttk.Frame(self.content_area)
        self.section_frames["print"] = frm

        ttk.Label(frm, text="Druck & PDF", style="SectionTitle.TLabel").pack(anchor=tk.W)
        ttk.Label(
            frm,
            text="Standarddrucker, Beschnittzugabe, Schnittmarken und Export-Verhalten.",
            foreground=PALETTE["fg_secondary"],
        ).pack(anchor=tk.W, pady=(2, 14))

        pr = self.data.get("print", {})
        printers = list_installed_printers()
        self.var_printer = tk.StringVar(value=str(pr.get("default_printer", printers[0])))
        self.var_pr_bleed = tk.DoubleVar(value=float(pr.get("default_bleed_mm", 3.0)))
        self.var_crop_marks = tk.BooleanVar(value=bool(pr.get("crop_marks", True)))
        self.var_matrix_def = tk.BooleanVar(value=bool(pr.get("vacation_matrix_back_cover", True)))
        self.var_after_export = tk.StringVar(value=str(pr.get("after_export_action", "open")))

        card = ttk.LabelFrame(frm, text="Drucker & PDF-Optionen", padding=12)
        card.pack(fill=tk.X)

        ttk.Label(card, text="Standard-Drucker:", style="Card.TLabel").grid(row=0, column=0, sticky=tk.W, pady=5)
        ttk.Combobox(card, textvariable=self.var_printer, values=printers, state="readonly", width=36).grid(
            row=0, column=1, sticky=tk.EW, padx=(10, 0), pady=5
        )

        ttk.Label(card, text="Standard-Beschnitt (mm):", style="Card.TLabel").grid(row=1, column=0, sticky=tk.W, pady=5)
        ttk.Spinbox(card, from_=0.0, to=10.0, increment=0.5, textvariable=self.var_pr_bleed, width=10).grid(
            row=1, column=1, sticky=tk.W, padx=(10, 0), pady=5
        )

        ttk.Checkbutton(card, text="Schnittmarken im PDF zeichnen", variable=self.var_crop_marks).grid(
            row=2, column=0, columnspan=2, sticky=tk.W, pady=4
        )
        ttk.Checkbutton(
            card, text="40°-Schulferien-Matrix auf Rückseite standardmäßig aktiv", variable=self.var_matrix_def
        ).grid(row=3, column=0, columnspan=2, sticky=tk.W, pady=4)

        ttk.Label(card, text="Nach PDF-Export:", style="Card.TLabel").grid(row=4, column=0, sticky=tk.W, pady=6)
        ttk.Combobox(
            card,
            textvariable=self.var_after_export,
            values=["open", "print", "none"],
            state="readonly",
            width=18,
        ).grid(row=4, column=1, sticky=tk.W, padx=(10, 0), pady=6)
        card.columnconfigure(1, weight=1)

    # --- 4. Collage & Freistellen ---
    def _build_collage_section(self) -> None:
        frm = ttk.Frame(self.content_area)
        self.section_frames["collage"] = frm

        ttk.Label(frm, text="Collage & Freistellen", style="SectionTitle.TLabel").pack(anchor=tk.W)
        ttk.Label(
            frm,
            text="Standard-Optik für neue Collagen und Wahl der Freistellungs-Engine.",
            foreground=PALETTE["fg_secondary"],
        ).pack(anchor=tk.W, pady=(2, 12))

        col = self.data.get("collage", {})
        self.var_c_layout = tk.StringVar(value=str(col.get("default_layout", "grid_2x2")))
        self.var_c_texture = tk.StringVar(value=str(col.get("default_texture", "none")))
        self.var_c_focus = tk.StringVar(value=str(col.get("default_crop_focus", "top")))
        self.var_cutout_mode = tk.StringVar(value=str(col.get("cutout_mode", "magic_wand")))
        self.var_mw_tol = tk.IntVar(value=int(col.get("magic_wand_tolerance", 36)))
        self.var_mw_feather = tk.IntVar(value=int(col.get("magic_wand_feather", 2)))
        self.var_removebg_key = tk.StringVar(value=str(col.get("removebg_api_key", "")))

        c1 = ttk.LabelFrame(frm, text="Collage-Standards", padding=10)
        c1.pack(fill=tk.X, pady=(0, 10))

        ttk.Label(c1, text="Standard-Layout:", style="Card.TLabel").grid(row=0, column=0, sticky=tk.W, pady=4)
        ttk.Combobox(
            c1, textvariable=self.var_c_layout, values=list(COLLAGE_LAYOUTS.keys()), state="readonly", width=22
        ).grid(row=0, column=1, sticky=tk.W, padx=8, pady=4)

        ttk.Label(c1, text="Standard-Textur:", style="Card.TLabel").grid(row=1, column=0, sticky=tk.W, pady=4)
        ttk.Combobox(
            c1, textvariable=self.var_c_texture, values=list(TEXTURE_PRESETS.keys()), state="readonly", width=22
        ).grid(row=1, column=1, sticky=tk.W, padx=8, pady=4)

        ttk.Label(c1, text="Zuschnitt-Fokus:", style="Card.TLabel").grid(row=2, column=0, sticky=tk.W, pady=4)
        ttk.Combobox(
            c1, textvariable=self.var_c_focus, values=["top", "center", "bottom"], state="readonly", width=22
        ).grid(row=2, column=1, sticky=tk.W, padx=8, pady=4)

        c2 = ttk.LabelFrame(frm, text="Auto-Freistellen (Nativ + Optional)", padding=10)
        c2.pack(fill=tk.X)

        ttk.Label(c2, text="Freisteller-Modus:", style="Card.TLabel").grid(row=0, column=0, sticky=tk.W, pady=4)
        ttk.Combobox(
            c2, textvariable=self.var_cutout_mode, values=list(CUTOUT_MODES.keys()), state="readonly", width=22
        ).grid(row=0, column=1, sticky=tk.W, padx=8, pady=4)

        ttk.Label(c2, text="Zauberstab-Toleranz (0–120):", style="Card.TLabel").grid(
            row=1, column=0, sticky=tk.W, pady=4
        )
        ttk.Spinbox(c2, from_=5, to=120, increment=2, textvariable=self.var_mw_tol, width=10).grid(
            row=1, column=1, sticky=tk.W, padx=8, pady=4
        )

        ttk.Label(c2, text="Weiche Kante (px):", style="Card.TLabel").grid(row=2, column=0, sticky=tk.W, pady=4)
        ttk.Spinbox(c2, from_=0, to=10, increment=1, textvariable=self.var_mw_feather, width=10).grid(
            row=2, column=1, sticky=tk.W, padx=8, pady=4
        )

        ttk.Label(c2, text="remove.bg API-Key (optional):", style="Card.TLabel").grid(
            row=3, column=0, sticky=tk.W, pady=4
        )
        ttk.Entry(c2, textvariable=self.var_removebg_key, show="*", width=34).grid(
            row=3, column=1, sticky=tk.EW, padx=8, pady=4
        )
        ttk.Button(
            c2, text="remove.bg ↗", command=lambda: webbrowser.open("https://www.remove.bg/api")
        ).grid(row=3, column=2, pady=4)

        rembg_status = (
            "Lokale KI (rembg): ✔ Installiert & bereit"
            if is_local_rembg_available()
            else "Lokale KI (rembg): Optional – nicht in dieser schlanken EXE (beim GitHub-Build zuschaltbar)"
        )
        ttk.Label(c2, text=rembg_status, style="Muted.TLabel").grid(
            row=4, column=0, columnspan=3, sticky=tk.W, pady=(8, 0)
        )
        c2.columnconfigure(1, weight=1)

    # --- 5. Kurzanleitung ---
    def _build_guide_section(self) -> None:
        frm = ttk.Frame(self.content_area)
        self.section_frames["guide"] = frm

        ttk.Label(frm, text="Kurzanleitung – KalenderDings v0.5", style="SectionTitle.TLabel").pack(
            anchor=tk.W
        )
        txt = tk.Text(
            frm,
            bg=PALETTE["bg_card"],
            fg=PALETTE["fg_primary"],
            relief=tk.FLAT,
            wrap=tk.WORD,
            font=("Segoe UI", 9),
            padx=14,
            pady=12,
        )
        txt.pack(fill=tk.BOTH, expand=True, pady=(10, 0))
        guide_text = """1. SCHNELLSTART
• Links Format (A4–A0), Jahr, Monat und Bundesland wählen.
• Oben über 'Eigene Termine' Geburtstage & Ereignisse im 3-Spalten-Editor pflegen.
• Rechts pro Monat ein KI-Bild erzeugen, ein Foto wählen oder das Collage- & Ebenen-Studio öffnen.
• Unten rechts auf 'PDF exportieren' klicken – fertig (inkl. Beschnittmarken & 40°-Ferienmatrix).

2. KI-ANBIETER & API-KEYS (EINFACH ERKLÄRT)
• Pollinations.ai läuft sofort kostenlos und ohne Anmeldung.
• Google Gemini / Imagen: In 'KI-Anbieter' auf 'Google Gemini / Imagen' klicken, dann rechts auf 'Key-Seite öffnen ↗' (Google AI Studio). Dort 'Create API key' klicken, Schlüssel kopieren, hier einfügen und speichern.
• Eigene Dienste (+ Hinzufügen): Du kannst jederzeit weitere OpenAI-kompatible Server, URL-Vorlagen oder Browser-Brücken (z. B. Gemini Web, Copilot) ergänzen.

3. COLLAGE- & EBENEN-STUDIO
• Jedes Foto und jeder Text ist eine eigene Ebene (Sichtbar, Deckkraft, Mischmodus, Position, Größe, Drehung).
• Texturen: Offline-Hintergründe wie Aquarellpapier, Leinen, Holz, Schiefer, Beton oder Soft-Bokeh sind direkt eingebaut.
• Pipette (Colorpicker): Klicke auf 'Pipette' und dann direkt in die Vorschau, um exakt diesen Farbton aufzunehmen.
• Zuschneiden: Über '✂ Zuschneiden' wählst du Ausschnitt & Seitenverhältnis pro Foto.
• Freistellen: Der eingebaute Zauberstab entfernt ruhige Hintergründe komplett offline (Klick ins Bild oder automatisch ab den Ecken). Optional kannst du unter 'Collage & Freistellen' auch remove.bg oder lokales rembg aktivieren.

4. DRUCKTIPPS (A4 BIS A0)
• 3 mm Beschnittzugabe (5 mm bei A1/A0) sorgt dafür, dass beim Schneiden keine weißen Blitzer entstehen.
• Alle Daten (Vorlagen, Termine, Keys, Bilder) liegen sicher lokal unter %LOCALAPPDATA%\KalenderDings.
"""
        txt.insert("1.0", guide_text)
        txt.configure(state=tk.DISABLED)

    def _save_all(self) -> None:
        self._apply_provider_edits()
        self.data["general"] = {
            "output_dir": self.var_out_dir.get().strip(),
            "default_format": self.var_def_fmt.get(),
            "default_orientation": self.var_def_ori.get(),
            "default_state": self.var_def_state.get(),
            "default_pdf_theme": self.var_def_theme.get(),
        }
        self.data["print"] = {
            "default_printer": self.var_printer.get(),
            "default_bleed_mm": float(self.var_pr_bleed.get()),
            "crop_marks": bool(self.var_crop_marks.get()),
            "spiral_margin_mm": 16.0,
            "vacation_matrix_back_cover": bool(self.var_matrix_def.get()),
            "after_export_action": self.var_after_export.get(),
        }
        self.data["collage"] = {
            "default_layout": self.var_c_layout.get(),
            "default_gap_px": 24,
            "default_border_px": 8,
            "default_border_color": "#ffffff",
            "default_bg_color": "#161e2a",
            "default_texture": self.var_c_texture.get(),
            "default_crop_focus": self.var_c_focus.get(),
            "cutout_mode": self.var_cutout_mode.get(),
            "magic_wand_tolerance": int(self.var_mw_tol.get()),
            "magic_wand_feather": int(self.var_mw_feather.get()),
            "removebg_api_key": self.var_removebg_key.get().strip(),
        }
        self.store.save(self.data)
        if self.on_saved:
            self.on_saved()
        self.destroy()
