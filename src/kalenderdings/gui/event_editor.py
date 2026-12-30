from __future__ import annotations

import tkinter as tk
from collections.abc import Callable
from pathlib import Path
from tkinter import filedialog, messagebox, simpledialog, ttk

from kalenderdings.core.ics_importer import parse_ics_events
from kalenderdings.core.models import CustomEvent
from kalenderdings.core.template_manager import TemplateManager
from kalenderdings.gui.theme import apply_ultrachic_theme


class EventEditorDialog(tk.Toplevel):
    """3-Spalten-Termineditor: Name (optional), Ereignis (Pflicht), Datum + Jährlich."""

    def __init__(
        self,
        parent: tk.Misc,
        manager: TemplateManager,
        events: list[CustomEvent],
        current_list_name: str | None,
        on_apply: Callable[[list[CustomEvent], str | None], None],
    ) -> None:
        super().__init__(parent)
        self.title("KalenderDings – Eigene Termine (3-Spalten-Editor)")
        self.geometry("760x480")
        self.minsize(680, 420)
        self.transient(parent)
        self.grab_set()
        apply_ultrachic_theme(self)

        self.manager = manager
        self.events: list[CustomEvent] = list(events)
        self.current_list_name = current_list_name
        self.on_apply = on_apply

        self._build_ui()
        self._refresh_tree()

    def _build_ui(self) -> None:
        top = ttk.Frame(self, padding=(12, 10, 12, 6))
        top.pack(fill=tk.X)

        ttk.Label(top, text="Terminliste:").pack(side=tk.LEFT)
        self.var_list = tk.StringVar(value=self.current_list_name or "")
        self.cmb_lists = ttk.Combobox(
            top,
            textvariable=self.var_list,
            values=self.manager.list_event_lists(),
            width=26,
            state="readonly",
        )
        self.cmb_lists.pack(side=tk.LEFT, padx=(6, 6))
        ttk.Button(top, text="Laden", command=self._load_selected_list).pack(side=tk.LEFT, padx=2)
        ttk.Button(top, text="Liste speichern…", command=self._save_list).pack(
            side=tk.LEFT, padx=2
        )
        ttk.Button(top, text="📥 .ics importieren…", style="Accent.TButton", command=self._import_ics).pack(
            side=tk.RIGHT, padx=2
        )

        form = ttk.LabelFrame(
            self, text="Neuer Eintrag (Name optional, Ereignis & Datum Pflicht)", padding=10
        )
        form.pack(fill=tk.X, padx=12, pady=6)

        self.var_name = tk.StringVar()
        self.var_title = tk.StringVar()
        self.var_day = tk.IntVar(value=1)
        self.var_month = tk.IntVar(value=1)
        self.var_recurring = tk.BooleanVar(value=True)
        self.var_year = tk.StringVar(value="")

        ttk.Label(form, text="Name (opt.):").grid(row=0, column=0, sticky=tk.W)
        ttk.Entry(form, textvariable=self.var_name, width=18).grid(
            row=1, column=0, padx=(0, 8), sticky=tk.EW
        )

        ttk.Label(form, text="Ereignis *:").grid(row=0, column=1, sticky=tk.W)
        ttk.Entry(form, textvariable=self.var_title, width=24).grid(
            row=1, column=1, padx=(0, 8), sticky=tk.EW
        )

        ttk.Label(form, text="Tag:").grid(row=0, column=2, sticky=tk.W)
        ttk.Spinbox(form, from_=1, to=31, textvariable=self.var_day, width=5).grid(
            row=1, column=2, padx=(0, 6)
        )

        ttk.Label(form, text="Monat:").grid(row=0, column=3, sticky=tk.W)
        ttk.Spinbox(form, from_=1, to=12, textvariable=self.var_month, width=5).grid(
            row=1, column=3, padx=(0, 8)
        )

        ttk.Checkbutton(form, text="Jährlich", variable=self.var_recurring).grid(
            row=1, column=4, padx=(0, 6)
        )

        ttk.Label(form, text="Jahr (opt.):").grid(row=0, column=5, sticky=tk.W)
        ttk.Entry(form, textvariable=self.var_year, width=7).grid(row=1, column=5, padx=(0, 8))

        ttk.Button(form, text="+ Hinzufügen", command=self._add_event).grid(row=1, column=6)
        form.columnconfigure(1, weight=1)

        mid = ttk.Frame(self, padding=(12, 4, 12, 4))
        mid.pack(fill=tk.BOTH, expand=True)

        cols = ("name", "title", "date", "recurring")
        self.tree = ttk.Treeview(mid, columns=cols, show="headings", selectmode="browse")
        self.tree.heading("name", text="Name (optional)")
        self.tree.heading("title", text="Ereignis")
        self.tree.heading("date", text="Datum")
        self.tree.heading("recurring", text="Wiederholung")
        self.tree.column("name", width=160)
        self.tree.column("title", width=260)
        self.tree.column("date", width=110, anchor=tk.CENTER)
        self.tree.column("recurring", width=110, anchor=tk.CENTER)

        sb = ttk.Scrollbar(mid, orient=tk.VERTICAL, command=self.tree.yview)
        self.tree.configure(yscrollcommand=sb.set)
        self.tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        sb.pack(side=tk.RIGHT, fill=tk.Y)

        bottom = ttk.Frame(self, padding=(12, 8, 12, 12))
        bottom.pack(fill=tk.X)
        ttk.Button(bottom, text="Markierten löschen", command=self._delete_selected).pack(
            side=tk.LEFT
        )
        ttk.Button(bottom, text="Schließen", command=self.destroy).pack(side=tk.RIGHT, padx=(6, 0))
        ttk.Button(bottom, text="Übernehmen", command=self._apply_and_close).pack(side=tk.RIGHT)

    def _refresh_tree(self) -> None:
        for item in self.tree.get_children():
            self.tree.delete(item)
        for idx, ev in enumerate(self.events):
            date_str = f"{ev.day:02d}.{ev.month:02d}."
            if ev.year and not ev.recurring:
                date_str += str(ev.year)
            self.tree.insert(
                "",
                tk.END,
                iid=str(idx),
                values=(
                    ev.name or "—",
                    ev.event_title,
                    date_str,
                    "Jährlich" if ev.recurring else "Einmalig",
                ),
            )

    def _add_event(self) -> None:
        year_raw = self.var_year.get().strip()
        year_val = int(year_raw) if year_raw.isdigit() else None
        try:
            ev = CustomEvent(
                name=self.var_name.get().strip() or None,
                event_title=self.var_title.get().strip(),
                day=int(self.var_day.get()),
                month=int(self.var_month.get()),
                year=year_val,
                recurring=bool(self.var_recurring.get()),
            )
        except Exception as exc:
            messagebox.showwarning("Ungültige Eingabe", str(exc), parent=self)
            return
        self.events.append(ev)
        self.var_name.set("")
        self.var_title.set("")
        self._refresh_tree()

    def _delete_selected(self) -> None:
        sel = self.tree.selection()
        if not sel:
            return
        idx = int(sel[0])
        if 0 <= idx < len(self.events):
            self.events.pop(idx)
            self._refresh_tree()

    def _load_selected_list(self) -> None:
        name = self.var_list.get().strip()
        if not name:
            return
        try:
            self.events = self.manager.load_events(name)
            self.current_list_name = name
            self._refresh_tree()
        except Exception as exc:
            messagebox.showerror("Fehler beim Laden", str(exc), parent=self)

    def _save_list(self) -> None:
        default_name = self.current_list_name or "meine_termine"
        name = simpledialog.askstring(
            "Terminliste speichern",
            "Name der Terminliste:",
            initialvalue=default_name,
            parent=self,
        )
        if not name or not name.strip():
            return
        self.manager.save_events(self.events, name.strip())
        self.current_list_name = name.strip()
        self.cmb_lists.configure(values=self.manager.list_event_lists())
        self.var_list.set(self.current_list_name)
        messagebox.showinfo(
            "Gespeichert", f"Terminliste '{name.strip()}' gespeichert.", parent=self
        )

    def _apply_and_close(self) -> None:
        self.on_apply(list(self.events), self.current_list_name)
        self.destroy()

    def _import_ics(self) -> None:
        path = filedialog.askopenfilename(
            title="Kalender-Termine aus .ics importieren",
            filetypes=[("iCalendar-Datei", "*.ics"), ("Alle Dateien", "*.*")],
            parent=self,
        )
        if not path:
            return
        try:
            imported = parse_ics_events(Path(path))
            if not imported:
                messagebox.showinfo("Import", "Keine gültigen Termine in der .ics-Datei gefunden.", parent=self)
                return
            self.events.extend(imported)
            self._refresh_tree()
            messagebox.showinfo("Import erfolgreich", f"{len(imported)} Termin(e) aus '{Path(path).name}' importiert.", parent=self)
        except Exception as exc:
            messagebox.showerror("Import-Fehler", str(exc), parent=self)
