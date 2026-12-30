from __future__ import annotations

import tkinter as tk
from tkinter import ttk

PALETTE = {
    "bg_root": "#0d1117",
    "bg_sidebar": "#111722",
    "bg_card": "#161e2a",
    "bg_input": "#101620",
    "bg_hover": "#1f2a3a",
    "border": "#263344",
    "fg_primary": "#f0f6fc",
    "fg_secondary": "#9fb3c8",
    "fg_muted": "#6e8196",
    "teal": "#14b8a6",
    "teal_bright": "#00d2b4",
    "teal_dark": "#0f766e",
    "coral": "#f97316",
    "coral_hover": "#fb923c",
    "amber": "#f59e0b",
    "amber_hover": "#fbbf24",
    "danger": "#dc2626",
    "danger_bg": "#3b1c22",
}


def apply_ultrachic_theme(root: tk.Misc) -> ttk.Style:
    style = ttk.Style(root)
    if "clam" in style.theme_names():
        style.theme_use("clam")

    if isinstance(root, (tk.Tk, tk.Toplevel)):
        root.configure(bg=PALETTE["bg_root"])

    style.configure("TFrame", background=PALETTE["bg_root"])
    style.configure("Sidebar.TFrame", background=PALETTE["bg_sidebar"])
    style.configure("Card.TFrame", background=PALETTE["bg_card"])

    style.configure(
        "TLabel",
        background=PALETTE["bg_root"],
        foreground=PALETTE["fg_primary"],
        font=("Segoe UI", 9),
    )
    style.configure(
        "Card.TLabel",
        background=PALETTE["bg_card"],
        foreground=PALETTE["fg_primary"],
        font=("Segoe UI", 9),
    )
    style.configure(
        "Muted.TLabel",
        background=PALETTE["bg_card"],
        foreground=PALETTE["fg_secondary"],
        font=("Segoe UI", 8),
    )
    style.configure(
        "Header.TLabel",
        background=PALETTE["bg_root"],
        foreground=PALETTE["teal_bright"],
        font=("Segoe UI", 13, "bold"),
    )
    style.configure(
        "SectionTitle.TLabel",
        background=PALETTE["bg_root"],
        foreground=PALETTE["fg_primary"],
        font=("Segoe UI", 13, "bold"),
    )
    style.configure(
        "TLabelframe",
        background=PALETTE["bg_card"],
        foreground=PALETTE["fg_secondary"],
        bordercolor=PALETTE["border"],
        borderwidth=1,
        relief="solid",
    )
    style.configure(
        "TLabelframe.Label",
        background=PALETTE["bg_card"],
        foreground=PALETTE["teal_bright"],
        font=("Segoe UI", 9, "bold"),
    )

    style.configure(
        "TButton",
        background="#1f2937",
        foreground=PALETTE["fg_primary"],
        bordercolor=PALETTE["border"],
        focusthickness=0,
        padding=(10, 6),
        font=("Segoe UI", 9),
    )
    style.map(
        "TButton",
        background=[("active", "#2b394c"), ("disabled", "#151b24")],
        foreground=[("disabled", PALETTE["fg_muted"])],
    )

    style.configure(
        "Accent.TButton",
        background=PALETTE["teal"],
        foreground="#061316",
        font=("Segoe UI", 9, "bold"),
        padding=(12, 7),
    )
    style.map("Accent.TButton", background=[("active", PALETTE["teal_bright"])])

    style.configure(
        "Coral.TButton",
        background=PALETTE["coral"],
        foreground="#ffffff",
        font=("Segoe UI", 9, "bold"),
        padding=(12, 7),
    )
    style.map("Coral.TButton", background=[("active", PALETTE["coral_hover"])])

    style.configure(
        "Amber.TButton",
        background=PALETTE["amber"],
        foreground="#1a1204",
        font=("Segoe UI", 9, "bold"),
        padding=(10, 6),
    )
    style.map("Amber.TButton", background=[("active", PALETTE["amber_hover"])])

    style.configure(
        "Gear.TButton",
        background=PALETTE["teal"],
        foreground="#061316",
        font=("Segoe UI", 12, "bold"),
        padding=(8, 3),
    )
    style.map("Gear.TButton", background=[("active", PALETTE["teal_bright"])])

    style.configure(
        "Danger.TButton",
        background=PALETTE["danger_bg"],
        foreground="#fca5a5",
        font=("Segoe UI", 9),
        padding=(10, 6),
    )
    style.map("Danger.TButton", background=[("active", "#57242c")])

    style.configure(
        "Nav.TButton",
        background=PALETTE["bg_sidebar"],
        foreground=PALETTE["fg_secondary"],
        anchor="w",
        padding=(14, 10),
        font=("Segoe UI", 9),
        borderwidth=0,
    )
    style.map(
        "Nav.TButton",
        background=[("active", PALETTE["bg_hover"])],
        foreground=[("active", PALETTE["fg_primary"])],
    )

    style.configure(
        "NavActive.TButton",
        background="#143336",
        foreground=PALETTE["teal_bright"],
        anchor="w",
        padding=(14, 10),
        font=("Segoe UI", 9, "bold"),
        borderwidth=0,
    )

    style.configure(
        "Month.TButton",
        background=PALETTE["bg_input"],
        foreground=PALETTE["fg_secondary"],
        padding=(4, 4),
        font=("Segoe UI", 8),
    )
    style.map("Month.TButton", background=[("active", PALETTE["bg_hover"])])

    style.configure(
        "MonthActive.TButton",
        background=PALETTE["teal"],
        foreground="#061316",
        padding=(4, 4),
        font=("Segoe UI", 8, "bold"),
    )

    style.configure(
        "TCheckbutton",
        background=PALETTE["bg_card"],
        foreground=PALETTE["fg_primary"],
        font=("Segoe UI", 9),
    )
    style.map("TCheckbutton", background=[("active", PALETTE["bg_card"])])

    style.configure(
        "TEntry",
        fieldbackground=PALETTE["bg_input"],
        foreground=PALETTE["fg_primary"],
        insertcolor=PALETTE["fg_primary"],
        bordercolor=PALETTE["border"],
    )
    style.configure(
        "TCombobox",
        fieldbackground=PALETTE["bg_input"],
        background="#1f2937",
        foreground=PALETTE["fg_primary"],
        arrowcolor=PALETTE["teal_bright"],
        bordercolor=PALETTE["border"],
    )
    style.map(
        "TCombobox",
        fieldbackground=[("readonly", PALETTE["bg_input"])],
        foreground=[("readonly", PALETTE["fg_primary"])],
    )
    style.configure(
        "TSpinbox",
        fieldbackground=PALETTE["bg_input"],
        foreground=PALETTE["fg_primary"],
        arrowcolor=PALETTE["teal_bright"],
    )
    style.configure(
        "Treeview",
        background=PALETTE["bg_input"],
        fieldbackground=PALETTE["bg_input"],
        foreground=PALETTE["fg_primary"],
        rowheight=28,
        bordercolor=PALETTE["border"],
    )
    style.configure(
        "Treeview.Heading",
        background=PALETTE["bg_card"],
        foreground=PALETTE["teal_bright"],
        font=("Segoe UI", 9, "bold"),
    )
    style.map("Treeview", background=[("selected", "#143336")], foreground=[("selected", "#ffffff")])

    style.configure(
        "TNotebook",
        background=PALETTE["bg_root"],
        bordercolor=PALETTE["border"],
        tabmargins=(2, 4, 2, 0),
    )
    style.configure(
        "TNotebook.Tab",
        background=PALETTE["bg_sidebar"],
        foreground=PALETTE["fg_secondary"],
        padding=(10, 5),
        font=("Segoe UI", 8, "bold"),
    )
    style.map(
        "TNotebook.Tab",
        background=[("selected", PALETTE["bg_card"]), ("active", PALETTE["bg_hover"])],
        foreground=[("selected", PALETTE["teal_bright"]), ("active", PALETTE["fg_primary"])],
    )


    style.configure(
        "Mini.TButton",
        background="#1f2937",
        foreground=PALETTE["fg_primary"],
        bordercolor=PALETTE["border"],
        focusthickness=0,
        padding=(3, 4),
        font=("Segoe UI", 8),
    )
    style.map("Mini.TButton", background=[("active", "#2b394c")])


    style.configure(
        "LayerMini.TButton",
        background="#1f2937",
        foreground=PALETTE["fg_primary"],
        bordercolor=PALETTE["border"],
        focusthickness=0,
        padding=(1, 3),
        font=("Segoe UI", 8),
    )
    style.map("LayerMini.TButton", background=[("active", "#2b394c")])

    style.configure(
        "LayerDanger.TButton",
        background=PALETTE["danger_bg"],
        foreground="#fca5a5",
        bordercolor=PALETTE["border"],
        focusthickness=0,
        padding=(1, 3),
        font=("Segoe UI", 8),
    )
    style.map("LayerDanger.TButton", background=[("active", "#57242c")])

    return style
