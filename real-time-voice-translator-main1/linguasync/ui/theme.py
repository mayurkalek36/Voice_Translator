"""Professional light theme for the desktop app."""

import tkinter as tk
from tkinter import ttk

COLORS = {
    "bg": "#f0f7ff",
    "surface": "#ffffff",
    "surface2": "#f8fafc",
    "accent": "#2563eb",
    "accent_hover": "#1d4ed8",
    "accent_teal": "#0891b2",
    "accent_purple": "#7c3aed",
    "success": "#059669",
    "success_hover": "#047857",
    "danger": "#dc2626",
    "danger_hover": "#b91c1c",
    "info": "#0284c7",
    "info_hover": "#0369a1",
    "warning": "#d97706",
    "text": "#0f172a",
    "muted": "#64748b",
    "border": "#cbd5e1",
    "header": "#ffffff",
    "shadow": "#e2e8f0",
}


def apply_theme(root: tk.Tk) -> ttk.Style:
    root.configure(bg=COLORS["bg"])

    style = ttk.Style(root)
    try:
        style.theme_use("clam")
    except tk.TclError:
        pass

    style.configure(".", background=COLORS["bg"], foreground=COLORS["text"])
    style.configure("TFrame", background=COLORS["bg"])
    style.configure("Card.TFrame", background=COLORS["surface"])
    style.configure("TLabel", background=COLORS["bg"], foreground=COLORS["text"])
    style.configure("Muted.TLabel", background=COLORS["bg"], foreground=COLORS["muted"])
    style.configure(
        "TNotebook",
        background=COLORS["bg"],
        borderwidth=0,
        tabmargins=[2, 8, 2, 0],
    )
    style.configure(
        "TNotebook.Tab",
        background=COLORS["surface2"],
        foreground=COLORS["muted"],
        padding=[16, 10],
        font=("Segoe UI", 10),
        borderwidth=1,
    )
    style.map(
        "TNotebook.Tab",
        background=[("selected", COLORS["surface"])],
        foreground=[("selected", COLORS["accent"])],
    )
    style.configure(
        "TCombobox",
        fieldbackground=COLORS["surface"],
        background=COLORS["surface"],
        foreground=COLORS["text"],
        arrowcolor=COLORS["text"],
        bordercolor=COLORS["border"],
    )
    return style


def make_button(
    parent,
    text: str,
    command,
    color: str = "accent",
    **kwargs,
) -> tk.Button:
    palette = {
        "accent": (COLORS["accent"], COLORS["accent_hover"], "white"),
        "success": (COLORS["success"], COLORS["success_hover"], "white"),
        "danger": (COLORS["danger"], COLORS["danger_hover"], "white"),
        "info": (COLORS["info"], COLORS["info_hover"], "white"),
        "neutral": (COLORS["surface"], COLORS["shadow"], COLORS["text"]),
    }
    bg, active, fg = palette.get(color, palette["accent"])
    return tk.Button(
        parent,
        text=text,
        command=command,
        bg=bg,
        fg=fg,
        activebackground=active,
        activeforeground=fg,
        relief=tk.FLAT,
        font=("Segoe UI", 9, "bold"),
        padx=14,
        pady=7,
        cursor="hand2",
        highlightthickness=1,
        highlightbackground=COLORS["border"],
        highlightcolor=COLORS["border"],
        **kwargs,
    )


def make_text(parent, height: int = 16) -> tk.Text:
    return tk.Text(
        parent,
        height=height,
        wrap=tk.WORD,
        bg=COLORS["surface"],
        fg=COLORS["text"],
        insertbackground=COLORS["accent"],
        selectbackground=COLORS["accent"],
        selectforeground="white",
        relief=tk.FLAT,
        font=("Segoe UI", 10),
        padx=10,
        pady=10,
        highlightthickness=1,
        highlightbackground=COLORS["border"],
        highlightcolor=COLORS["accent"],
    )


def make_entry(parent, width: int = 50) -> tk.Entry:
    return tk.Entry(
        parent,
        width=width,
        bg=COLORS["surface"],
        fg=COLORS["text"],
        insertbackground=COLORS["accent"],
        relief=tk.FLAT,
        font=("Segoe UI", 10),
        highlightthickness=1,
        highlightbackground=COLORS["border"],
        highlightcolor=COLORS["accent"],
    )


def make_card(parent) -> tk.Frame:
    frame = tk.Frame(
        parent,
        bg=COLORS["surface"],
        highlightthickness=1,
        highlightbackground=COLORS["border"],
    )
    return frame
