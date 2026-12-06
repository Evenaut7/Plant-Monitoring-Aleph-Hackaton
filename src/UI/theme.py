"""Shared dark botanical design system and ttk styling for PlantMonitor."""

import tkinter as tk
from tkinter import ttk

# Core Palette — Deep Slate & Botanical Emerald
BG_DARK = "#0B1120"       # Main window backdrop
BG_SURFACE = "#131C31"    # Elevated cards & panels
BG_ELEVATED = "#1E293B"   # Secondary cards, table headers, hover surfaces
BG_INPUT = "#0F172A"      # Input fields & list backdrops
BORDER = "#283548"        # Subtle dividers & card borders

TEXT_PRIMARY = "#F1F5F9"
TEXT_SECONDARY = "#94A3B8"
TEXT_MUTED = "#64748B"

ACCENT = "#10B981"        # Botanical Emerald
ACCENT_HOVER = "#059669"
ACCENT_SOFT = "#064E3B"
ACCENT_TEXT = "#34D399"

INFO = "#38BDF8"
WARNING = "#F59E0B"
DANGER = "#EF4444"
DANGER_HOVER = "#DC2626"

HEALTH_COLORS = {
    "Excellent": "#10B981",
    "Good": "#22C55E",
    "Fair": "#F59E0B",
    "Poor": "#F97316",
    "Critical": "#EF4444",
    "Dead": "#64748B",
}

TENDENCY_META = {
    "Improving": ("↗ Improving", "#10B981"),
    "Stable": ("→ Stable", "#38BDF8"),
    "Declining": ("↘ Declining", "#EF4444"),
}

FONT_FAMILY = "Segoe UI"


def format_interval(hours: float) -> str:
    """Formats an interval in hours into a readable string like '10s', '5m', or '2h'."""
    if hours is None or hours <= 0:
        return "N/A"
    seconds = round(hours * 3600)
    if seconds < 60:
        return f"{seconds}s"
    if seconds < 3600:
        mins = seconds / 60.0
        return f"{mins:g}m"
    return f"{hours:g}h"


def apply_theme(root: tk.Tk) -> ttk.Style:
    """Applies the Dark Botanical theme globally to a Tk root window."""
    root.configure(bg=BG_DARK)

    style = ttk.Style(root)
    try:
        style.theme_use("clam")
    except tk.TclError:
        pass

    # Base widget styling
    style.configure(
        ".",
        background=BG_DARK,
        foreground=TEXT_PRIMARY,
        font=(FONT_FAMILY, 10),
        borderwidth=0,
    )

    # Frames
    style.configure("TFrame", background=BG_DARK)
    style.configure("Card.TFrame", background=BG_SURFACE)
    style.configure("Elevated.TFrame", background=BG_ELEVATED)

    # Labels
    style.configure("TLabel", background=BG_DARK, foreground=TEXT_PRIMARY, font=(FONT_FAMILY, 10))
    style.configure("Card.TLabel", background=BG_SURFACE, foreground=TEXT_PRIMARY, font=(FONT_FAMILY, 10))
    style.configure("Muted.TLabel", background=BG_DARK, foreground=TEXT_SECONDARY, font=(FONT_FAMILY, 9))
    style.configure("CardMuted.TLabel", background=BG_SURFACE, foreground=TEXT_SECONDARY, font=(FONT_FAMILY, 9))
    style.configure("Heading.TLabel", background=BG_SURFACE, foreground=TEXT_PRIMARY, font=(FONT_FAMILY, 12, "bold"))
    style.configure("Title.TLabel", background=BG_DARK, foreground=TEXT_PRIMARY, font=(FONT_FAMILY, 15, "bold"))
    style.configure("Subtitle.TLabel", background=BG_DARK, foreground=TEXT_SECONDARY, font=(FONT_FAMILY, 9))

    # Notebook (Tabs)
    style.configure(
        "TNotebook",
        background=BG_DARK,
        borderwidth=0,
        tabmargins=[0, 4, 0, 0],
    )
    style.configure(
        "TNotebook.Tab",
        background=BG_SURFACE,
        foreground=TEXT_SECONDARY,
        padding=[18, 10],
        font=(FONT_FAMILY, 10, "bold"),
        borderwidth=0,
    )
    style.map(
        "TNotebook.Tab",
        background=[("selected", BG_ELEVATED), ("active", BG_ELEVATED)],
        foreground=[("selected", ACCENT_TEXT), ("active", TEXT_PRIMARY)],
        expand=[("selected", [0, 0, 0, 0])],
    )

    # Buttons — Default Secondary
    style.configure(
        "TButton",
        background=BG_ELEVATED,
        foreground=TEXT_PRIMARY,
        padding=[14, 8],
        font=(FONT_FAMILY, 10, "bold"),
        borderwidth=0,
        focuscolor="none",
    )
    style.map(
        "TButton",
        background=[("active", "#2D3C54"), ("disabled", "#172033")],
        foreground=[("disabled", TEXT_MUTED)],
    )

    # Primary Emerald Button
    style.configure(
        "Primary.TButton",
        background=ACCENT,
        foreground="#041E14",
        padding=[16, 9],
        font=(FONT_FAMILY, 10, "bold"),
        borderwidth=0,
        focuscolor="none",
    )
    style.map(
        "Primary.TButton",
        background=[("active", ACCENT_HOVER), ("disabled", "#1B4332")],
        foreground=[("disabled", "#64748B")],
    )

    # Danger Button
    style.configure(
        "Danger.TButton",
        background="#3B151D",
        foreground="#FCA5A5",
        padding=[14, 8],
        font=(FONT_FAMILY, 10, "bold"),
        borderwidth=0,
        focuscolor="none",
    )
    style.map(
        "Danger.TButton",
        background=[("active", DANGER), ("disabled", "#1F161B")],
        foreground=[("active", "#FFFFFF"), ("disabled", TEXT_MUTED)],
    )

    # Segmented Active Toggle Button
    style.configure(
        "ActiveTab.TButton",
        background=ACCENT_SOFT,
        foreground=ACCENT_TEXT,
        padding=[14, 8],
        font=(FONT_FAMILY, 10, "bold"),
        borderwidth=0,
        focuscolor="none",
    )
    style.map(
        "ActiveTab.TButton",
        background=[("active", "#065F46")],
    )

    # Entries & Comboboxes
    style.configure(
        "TEntry",
        fieldbackground=BG_INPUT,
        foreground=TEXT_PRIMARY,
        insertcolor=TEXT_PRIMARY,
        bordercolor=BORDER,
        lightcolor=BORDER,
        darkcolor=BORDER,
        padding=[8, 6],
        borderwidth=1,
    )
    style.map(
        "TEntry",
        bordercolor=[("focus", ACCENT)],
        lightcolor=[("focus", ACCENT)],
        darkcolor=[("focus", ACCENT)],
    )

    style.configure(
        "TCombobox",
        fieldbackground=BG_INPUT,
        background=BG_ELEVATED,
        foreground=TEXT_PRIMARY,
        arrowcolor=TEXT_SECONDARY,
        bordercolor=BORDER,
        lightcolor=BORDER,
        darkcolor=BORDER,
        padding=[8, 6],
        borderwidth=1,
    )
    style.map(
        "TCombobox",
        fieldbackground=[("readonly", BG_INPUT)],
        foreground=[("readonly", TEXT_PRIMARY)],
        selectbackground=[("readonly", BG_INPUT)],
        selectforeground=[("readonly", TEXT_PRIMARY)],
        bordercolor=[("focus", ACCENT)],
    )

    # Dropdown popup colors
    root.option_add("*TCombobox*Listbox.background", BG_ELEVATED)
    root.option_add("*TCombobox*Listbox.foreground", TEXT_PRIMARY)
    root.option_add("*TCombobox*Listbox.selectBackground", ACCENT)
    root.option_add("*TCombobox*Listbox.selectForeground", "#041E14")
    root.option_add("*TCombobox*Listbox.font", (FONT_FAMILY, 10))

    # Treeview
    style.configure(
        "Treeview",
        background=BG_INPUT,
        foreground=TEXT_PRIMARY,
        fieldbackground=BG_INPUT,
        rowheight=32,
        borderwidth=0,
        font=(FONT_FAMILY, 9),
    )
    style.configure(
        "Treeview.Heading",
        background=BG_ELEVATED,
        foreground=TEXT_SECONDARY,
        font=(FONT_FAMILY, 9, "bold"),
        padding=[10, 8],
        borderwidth=0,
    )
    style.map(
        "Treeview",
        background=[("selected", ACCENT_SOFT)],
        foreground=[("selected", "#FFFFFF")],
    )
    style.map(
        "Treeview.Heading",
        background=[("active", "#273549")],
    )

    # Scrollbars
    style.configure(
        "Vertical.TScrollbar",
        background=BG_ELEVATED,
        troughcolor=BG_INPUT,
        borderwidth=0,
        arrowcolor=TEXT_SECONDARY,
        width=10,
    )
    style.map("Vertical.TScrollbar", background=[("active", BORDER)])

    # Checkbutton / Radiobutton
    style.configure(
        "Card.TRadiobutton",
        background=BG_SURFACE,
        foreground=TEXT_SECONDARY,
        font=(FONT_FAMILY, 9, "bold"),
        indicatorcolor=BG_INPUT,
    )
    style.map(
        "Card.TRadiobutton",
        foreground=[("selected", ACCENT_TEXT)],
        indicatorcolor=[("selected", ACCENT)],
    )

    return style


def create_card(parent, pad_x=16, pad_y=14):
    """Creates a visually elevated bordered card container and returns (outer_frame, inner_frame)."""
    outer = tk.Frame(parent, bg=BORDER, bd=0, highlightthickness=0)
    inner = tk.Frame(outer, bg=BG_SURFACE, padx=pad_x, pady=pad_y)
    inner.pack(fill=tk.BOTH, expand=True, padx=1, pady=1)
    return outer, inner
