import tkinter as tk
from tkinter import font, ttk

# catppuccin mocha
BG = "#1e1e2e"
BG2 = "#181825"     # mantle, for sunken areas
BG3 = "#313244"     # surface0/1, for raised elements
FG = "#cdd6f4"
SUBTLE = "#a6adc8"
ACCENT = "#89b4fa"
GREEN = "#a6e3a1"
RED = "#f38ba8"
BORDER = "#45475a"

FONT_UI = "Inter"
FONT_MONO = "Source Code Pro"


def apply(root):
    style = ttk.Style(root)
    style.theme_use("clam")

    root.configure(bg=BG)
    root.option_add("*background", BG)
    root.option_add("*foreground", FG)
    root.option_add("*Font", (FONT_UI, 10))

    style.configure(".", background=BG, foreground=FG, bordercolor=BORDER,
                    fieldbackground=BG2, troughcolor=BG2, font=(FONT_UI, 10))
    style.configure("TFrame", background=BG)
    style.configure("TLabel", background=BG, foreground=FG)
    style.configure("Muted.TLabel", foreground=SUBTLE)
    style.configure("Title.TLabel", font=(FONT_UI, 13, "bold"))
    style.configure("Status.TLabel", background=BG2, foreground=SUBTLE, padding=(8, 4))

    style.configure("TButton", background=BG3, foreground=FG, padding=(10, 5),
                    borderwidth=1, focusthickness=0)
    style.map("TButton",
              background=[("pressed", ACCENT), ("active", "#45475a")],
              foreground=[("pressed", BG)])
    style.configure("Accent.TButton", background=ACCENT, foreground=BG,
                    font=(FONT_UI, 10, "bold"))
    style.map("Accent.TButton", background=[("active", "#b4befe")])
    style.configure("Danger.TButton", background=BG3, foreground=RED)
    style.map("Danger.TButton", background=[("active", "#45475a")])

    style.configure("TEntry", fieldbackground=BG2, foreground=FG,
                    insertcolor=FG, bordercolor=BORDER, padding=4)
    style.configure("TCombobox", fieldbackground=BG2, foreground=FG,
                    arrowcolor=FG, bordercolor=BORDER, padding=3)
    style.map("TCombobox", fieldbackground=[("readonly", BG2)],
              foreground=[("readonly", FG)])
    root.option_add("*TCombobox*Listbox.background", BG2)
    root.option_add("*TCombobox*Listbox.foreground", FG)
    root.option_add("*TCombobox*Listbox.selectBackground", ACCENT)
    root.option_add("*TCombobox*Listbox.selectForeground", BG)

    style.configure("TCheckbutton", background=BG, foreground=FG)
    style.map("TCheckbutton", background=[("active", BG)], foreground=[("active", FG)])

    style.configure("Treeview", background=BG2, fieldbackground=BG2, foreground=FG,
                    bordercolor=BORDER, rowheight=26, font=(FONT_UI, 10))
    style.configure("Treeview.Heading", background=BG3, foreground=SUBTLE,
                    font=(FONT_UI, 9, "bold"), padding=(6, 4))
    style.map("Treeview", background=[("selected", ACCENT)],
              foreground=[("selected", BG)])

    style.configure("TSeparator", background=BORDER)
    style.configure("TLabelframe", background=BG, foreground=SUBTLE, bordercolor=BORDER)
    style.configure("TLabelframe.Label", background=BG, foreground=SUBTLE)

    # plain tk widgets don't read ttk styles
    root.option_add("*Listbox.background", BG2)
    root.option_add("*Listbox.foreground", FG)
    root.option_add("*Listbox.selectBackground", ACCENT)
    root.option_add("*Listbox.selectForeground", BG)
    root.option_add("*Listbox.highlightBackground", BORDER)
    root.option_add("*Listbox.highlightColor", ACCENT)
    root.option_add("*Listbox.font", (FONT_MONO, 10))


def mono(size=10, weight="normal"):
    return (FONT_MONO, size, weight)
