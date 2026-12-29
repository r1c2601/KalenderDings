from __future__ import annotations

import threading
import tkinter as tk
from collections.abc import Callable
from io import BytesIO
from pathlib import Path
from tkinter import colorchooser, filedialog, messagebox, ttk

from PIL import Image, ImageTk

from kalenderdings.core.ai_providers import (
    ComfyUIProvider,
    FalFluxProvider,
    ImageRequest,
    OpenAIDalleProvider,
    PollinationsProvider,
)
from kalenderdings.core.renderer.collage_engine import (
    COLLAGE_LAYOUTS,
    CollageConfig,
    CollageEngine,
)
from kalenderdings.core.settings_store import SettingsStore


class CollageDialog(tk.Toplevel):
    """Collage-Generator (2-6 Fotos, feste Layouts + freie Optionen + optionaler KI-Hintergrund)."""

    def __init__(
        self,
        parent: tk.Misc,
        app_data_dir: Path,
        settings_store: SettingsStore,
        default_provider: str,
        month_label: str,
        year: int,
        month: int,
        on_apply: Callable[[Path], None],
    ) -> None:
        super().__init__(parent)
        self.title(f"KalenderDings – Collage erstellen ({month_label} {year})")
        self.geometry("1040x680")
        self.minsize(920, 600)
        self.transient(parent)
        self.grab_set()

        self.app_data_dir = app_data_dir
        self.settings_store = settings_store
        self.year = year
        self.month = month
        self.on_apply = on_apply

        self.image_paths: list[Path] = []
        self.bg_image_path: Path | None = None
        self._preview_photo: ImageTk.PhotoImage | None = None

        self.var_layout = tk.StringVar(value="grid_2x2")
        self.var_focus = tk.StringVar(value="center")
        self.var_gap = tk.IntVar(value=24)
        self.var_border = tk.IntVar(value=8)
        self.var_bg_color = tk.StringVar(value="#1c2430")
        self.var_border_color = tk.StringVar(value="#ffffff")
        self.var_provider = tk.StringVar(value=default_provider)
        self.var_bg_prompt = tk.StringVar(
            value="soft pastel watercolor background, subtle texture, calm aesthetic, no text"
        )
        self.var_status = tk.StringVar(value="Wähle 2 bis 6 Fotos aus, um die Vorschau zu sehen.")

        self._build_ui()

    def _build_ui(self) -> None:
        footer = ttk.Frame(self, padding=(12, 8))
        footer.pack(side=tk.BOTTOM, fill=tk.X)
        ttk.Label(footer, textvariable=self.var_status).pack(side=tk.LEFT)
        ttk.Button(footer, text="Abbrechen", command=self.destroy).pack(side=tk.RIGHT, padx=(6, 0))
        ttk.Button(
            footer,
            text="Collage für diesen Monat übernehmen",
            style="Accent.TButton",
            command=self._apply_collage,
        ).pack(side=tk.RIGHT)

        body = ttk.Frame(self, padding=12)
        body.pack(fill=tk.BOTH, expand=True)
        body.columnconfigure(0, weight=0, minsize=340)
        body.columnconfigure(1, weight=1)
        body.rowconfigure(0, weight=1)

        # Links: Steuerung
        left = ttk.Frame(body)
        left.grid(row=0, column=0, sticky=tk.NSEW, padx=(0, 10))

        # 1. Fotos
        lf_imgs = ttk.LabelFrame(left, text="1. Fotos (2–6 Bilder)", padding=8)
        lf_imgs.pack(fill=tk.X, pady=(0, 8))

        self.lst_imgs = tk.Listbox(
            lf_imgs,
            height=6,
            bg="#1b222c",
            fg="#e6edf3",
            selectbackground="#1f6feb",
            relief=tk.FLAT,
        )
        self.lst_imgs.pack(fill=tk.X, pady=(0, 6))

        btn_row = ttk.Frame(lf_imgs)
        btn_row.pack(fill=tk.X)
        ttk.Button(btn_row, text="+ Fotos…", command=self._add_photos).pack(side=tk.LEFT, padx=(0, 4))
        ttk.Button(btn_row, text="▲", width=3, command=lambda: self._move(-1)).pack(side=tk.LEFT, padx=2)
        ttk.Button(btn_row, text="▼", width=3, command=lambda: self._move(1)).pack(side=tk.LEFT, padx=2)
        ttk.Button(btn_row, text="Entfernen", command=self._remove_photo).pack(side=tk.RIGHT)

        # 2. Layout & Zuschnitt
        lf_lay = ttk.LabelFrame(left, text="2. Layout & Rahmen", padding=8)
        lf_lay.pack(fill=tk.X, pady=(0, 8))

        ttk.Label(lf_lay, text="Layout-Preset:").grid(row=0, column=0, sticky=tk.W, pady=3)
        layout_labels = [f"{k} | {v}" for k, v in COLLAGE_LAYOUTS.items()]
        self.var_layout_display = tk.StringVar(value=layout_labels[0])
        cmb_lay = ttk.Combobox(
            lf_lay,
            textvariable=self.var_layout_display,
            values=layout_labels,
            state="readonly",
            width=26,
        )
        cmb_lay.grid(row=0, column=1, sticky=tk.EW, pady=3)
        cmb_lay.bind("<<ComboboxSelected>>", self._on_layout_change)

        ttk.Label(lf_lay, text="Zuschnitt-Fokus:").grid(row=1, column=0, sticky=tk.W, pady=3)
        cmb_foc = ttk.Combobox(
            lf_lay,
            textvariable=self.var_focus,
            values=["center", "top", "bottom"],
            state="readonly",
            width=16,
        )
        cmb_foc.grid(row=1, column=1, sticky=tk.EW, pady=3)
        cmb_foc.bind("<<ComboboxSelected>>", lambda _e: self._refresh_preview())

        ttk.Label(lf_lay, text="Abstand (px):").grid(row=2, column=0, sticky=tk.W, pady=3)
        ttk.Spinbox(
            lf_lay, from_=0, to=80, increment=4, textvariable=self.var_gap, command=self._refresh_preview
        ).grid(row=2, column=1, sticky=tk.EW, pady=3)

        ttk.Label(lf_lay, text="Rahmen (px):").grid(row=3, column=0, sticky=tk.W, pady=3)
        ttk.Spinbox(
            lf_lay,
            from_=0,
            to=30,
            increment=2,
            textvariable=self.var_border,
            command=self._refresh_preview,
        ).grid(row=3, column=1, sticky=tk.EW, pady=3)

        col_row = ttk.Frame(lf_lay)
        col_row.grid(row=4, column=0, columnspan=2, sticky=tk.EW, pady=(6, 0))
        ttk.Button(col_row, text="Hintergrundfarbe…", command=self._pick_bg_color).pack(
            side=tk.LEFT, padx=(0, 4)
        )
        ttk.Button(col_row, text="Rahmenfarbe…", command=self._pick_border_color).pack(side=tk.LEFT)
        lf_lay.columnconfigure(1, weight=1)

        # 3. Optionaler KI-Hintergrund
        lf_bg = ttk.LabelFrame(left, text="3. Optional: KI-Hintergrund", padding=8)
        lf_bg.pack(fill=tk.X)

        ttk.Label(lf_bg, text="KI-Anbieter:").pack(anchor=tk.W)
        ttk.Combobox(
            lf_bg,
            textvariable=self.var_provider,
            values=["pollinations", "openai_dalle", "fal_flux", "comfyui"],
            state="readonly",
        ).pack(fill=tk.X, pady=(2, 6))

        ttk.Label(lf_bg, text="Hintergrund-Prompt:").pack(anchor=tk.W)
        ttk.Entry(lf_bg, textvariable=self.var_bg_prompt).pack(fill=tk.X, pady=(2, 6))

        bg_btns = ttk.Frame(lf_bg)
        bg_btns.pack(fill=tk.X)
        self.btn_ai_bg = ttk.Button(
            bg_btns, text="KI-Hintergrund generieren", command=self._generate_ai_bg
        )
        self.btn_ai_bg.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(0, 4))
        ttk.Button(bg_btns, text="Zurücksetzen", command=self._clear_bg_image).pack(side=tk.RIGHT)

        # Rechts: Live-Vorschau
        right = ttk.LabelFrame(body, text="Collage-Vorschau", padding=8)
        right.grid(row=0, column=1, sticky=tk.NSEW)
        self.canvas = tk.Canvas(right, bg="#131922", highlightthickness=0)
        self.canvas.pack(fill=tk.BOTH, expand=True)
        self.canvas.bind("<Configure>", lambda _e: self._refresh_preview())

    def _on_layout_change(self, _e=None) -> None:
        raw = self.var_layout_display.get()
        self.var_layout.set(raw.split("|", 1)[0].strip())
        self._refresh_preview()

    def _add_photos(self) -> None:
        paths = filedialog.askopenfilenames(
            title="Fotos für Collage auswählen (2–6 Bilder)",
            filetypes=[("Bilder", "*.jpg *.jpeg *.png *.webp *.bmp"), ("Alle Dateien", "*.*")],
            parent=self,
        )
        if not paths:
            return
        for p in paths:
            if len(self.image_paths) < 6:
                self.image_paths.append(Path(p))
        self._refresh_list()
        self._refresh_preview()

    def _remove_photo(self) -> None:
        sel = self.lst_imgs.curselection()
        if not sel:
            return
        self.image_paths.pop(sel[0])
        self._refresh_list()
        self._refresh_preview()

    def _move(self, delta: int) -> None:
        sel = self.lst_imgs.curselection()
        if not sel:
            return
        idx = sel[0]
        new_idx = idx + delta
        if 0 <= new_idx < len(self.image_paths):
            self.image_paths[idx], self.image_paths[new_idx] = (
                self.image_paths[new_idx],
                self.image_paths[idx],
            )
            self._refresh_list()
            self.lst_imgs.selection_set(new_idx)
            self._refresh_preview()

    def _refresh_list(self) -> None:
        self.lst_imgs.delete(0, tk.END)
        for i, p in enumerate(self.image_paths, start=1):
            self.lst_imgs.insert(tk.END, f"{i}. {p.name}")

    def _pick_bg_color(self) -> None:
        chosen = colorchooser.askcolor(initialcolor=self.var_bg_color.get(), parent=self)
        if chosen and chosen[1]:
            self.var_bg_color.set(chosen[1])
            self.bg_image_path = None
            self._refresh_preview()

    def _pick_border_color(self) -> None:
        chosen = colorchooser.askcolor(initialcolor=self.var_border_color.get(), parent=self)
        if chosen and chosen[1]:
            self.var_border_color.set(chosen[1])
            self._refresh_preview()

    def _clear_bg_image(self) -> None:
        self.bg_image_path = None
        self.var_status.set("Hintergrundbild entfernt (Farbe aktiv).")
        self._refresh_preview()

    def _generate_ai_bg(self) -> None:
        provider_name = self.var_provider.get()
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

        prompt = self.var_bg_prompt.get().strip() or "soft watercolor background, no text"
        req = ImageRequest(prompt=prompt, width=1280, height=960)
        self.btn_ai_bg.configure(state=tk.DISABLED)
        self.var_status.set(f"Generiere KI-Hintergrund via {provider_name}…")

        def worker() -> None:
            try:
                res = provider.generate(req)
                out = self.app_data_dir / "images" / f"collage_bg_{self.year}_{self.month:02d}.jpg"
                out.write_bytes(res.image_bytes)
                self.after(0, lambda: self._on_bg_done(out, None))
            except Exception as exc:
                err = str(exc)
                self.after(0, lambda: self._on_bg_done(None, err))

        threading.Thread(target=worker, daemon=True).start()

    def _on_bg_done(self, path: Path | None, error: str | None) -> None:
        self.btn_ai_bg.configure(state=tk.NORMAL)
        if error:
            self.var_status.set("KI-Hintergrund fehlgeschlagen.")
            messagebox.showerror("KI-Fehler", error, parent=self)
            return
        if path:
            self.bg_image_path = path
            self.var_status.set("KI-Hintergrund aktiv!")
            self._refresh_preview()

    def _make_config(self, width: int, height: int) -> CollageConfig:
        scale = width / 1600.0
        return CollageConfig(
            layout=self.var_layout.get(),
            width=width,
            height=height,
            padding_px=int(36 * scale),
            gap_px=int(self.var_gap.get() * scale),
            border_px=int(self.var_border.get() * scale),
            border_color=self.var_border_color.get(),
            bg_color=self.var_bg_color.get(),
            bg_image_path=self.bg_image_path,
            crop_focus=self.var_focus.get(),
        )

    def _refresh_preview(self) -> None:
        self.canvas.delete("all")
        cw = max(self.canvas.winfo_width(), 400)
        ch = max(self.canvas.winfo_height(), 300)
        if not self.image_paths:
            self.canvas.create_text(
                cw / 2,
                ch / 2,
                text="Links 2 bis 6 Fotos hinzufügen,\num die Collage-Vorschau zu sehen.",
                fill="#94a3b8",
                justify=tk.CENTER,
                font=("Segoe UI", 10),
            )
            return
        try:
            cfg = self._make_config(720, 540)
            jpg_bytes = CollageEngine.render(self.image_paths, cfg)
            with Image.open(BytesIO(jpg_bytes)) as im:
                im.thumbnail((max(50, cw - 20), max(50, ch - 20)))
                self._preview_photo = ImageTk.PhotoImage(im.copy())
                self.canvas.create_image(cw / 2, ch / 2, image=self._preview_photo)
        except Exception as exc:
            self.canvas.create_text(cw / 2, ch / 2, text=str(exc), fill="#f87171")

    def _apply_collage(self) -> None:
        if not self.image_paths:
            messagebox.showwarning("Keine Fotos", "Bitte zuerst Fotos auswählen.", parent=self)
            return
        try:
            cfg = self._make_config(2000, 1500)
            jpg_bytes = CollageEngine.render(self.image_paths, cfg)
            out = self.app_data_dir / "images" / f"collage_{self.year}_{self.month:02d}.jpg"
            out.write_bytes(jpg_bytes)
            self.on_apply(out)
            self.destroy()
        except Exception as exc:
            messagebox.showerror("Collage-Fehler", str(exc), parent=self)
