from __future__ import annotations

import tkinter as tk
from tkinter import messagebox, ttk

from kalenderdings.core.settings_store import SettingsStore


class SettingsDialog(tk.Toplevel):
    """Verwaltet eigene API-Keys (BYOK) und lokale KI-URLs."""

    def __init__(self, parent: tk.Misc, store: SettingsStore) -> None:
        super().__init__(parent)
        self.title("KalenderDings – KI-Zugänge & Einstellungen")
        self.store = store
        self.transient(parent)
        self.grab_set()
        self.resizable(False, False)

        data = self.store.load()
        providers = data.get("providers", {})

        frame = ttk.Frame(self, padding=16)
        frame.pack(fill=tk.BOTH, expand=True)

        ttk.Label(
            frame,
            text="Eigene KI-Anbindungen (optional – Pollinations läuft kostenlos ohne Key):",
            font=("Segoe UI", 9, "bold"),
        ).grid(row=0, column=0, columnspan=2, sticky=tk.W, pady=(0, 10))

        self.var_openai = tk.StringVar(value=str(providers.get("openai_api_key", "")))
        self.var_fal = tk.StringVar(value=str(providers.get("fal_api_key", "")))
        self.var_comfy = tk.StringVar(
            value=str(providers.get("comfyui_url", "http://127.0.0.1:8188"))
        )

        ttk.Label(frame, text="OpenAI API-Key:").grid(row=1, column=0, sticky=tk.W, pady=4)
        ttk.Entry(frame, textvariable=self.var_openai, width=44, show="*").grid(
            row=1, column=1, sticky=tk.EW, padx=(8, 0), pady=4
        )

        ttk.Label(frame, text="fal.ai API-Key (Flux):").grid(row=2, column=0, sticky=tk.W, pady=4)
        ttk.Entry(frame, textvariable=self.var_fal, width=44, show="*").grid(
            row=2, column=1, sticky=tk.EW, padx=(8, 0), pady=4
        )

        ttk.Label(frame, text="Lokales ComfyUI URL:").grid(row=3, column=0, sticky=tk.W, pady=4)
        ttk.Entry(frame, textvariable=self.var_comfy, width=44).grid(
            row=3, column=1, sticky=tk.EW, padx=(8, 0), pady=4
        )

        btns = ttk.Frame(frame)
        btns.grid(row=4, column=0, columnspan=2, sticky=tk.E, pady=(14, 0))
        ttk.Button(btns, text="Abbrechen", command=self.destroy).pack(side=tk.RIGHT, padx=(6, 0))
        ttk.Button(btns, text="Speichern", command=self._save).pack(side=tk.RIGHT)

    def _save(self) -> None:
        data = self.store.load()
        data["providers"] = {
            "openai_api_key": self.var_openai.get().strip(),
            "fal_api_key": self.var_fal.get().strip(),
            "comfyui_url": self.var_comfy.get().strip() or "http://127.0.0.1:8188",
        }
        self.store.save(data)
        messagebox.showinfo("Gespeichert", "KI-Einstellungen wurden lokal gespeichert.", parent=self)
        self.destroy()
