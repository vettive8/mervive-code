"""Composable desktop header. Shared Graphite navigation."""

from desktop_style import CHROME as DARK, HOVER, INK
import json
import os
import tkinter as tk
from pathlib import Path
from tkinter import messagebox

LAYOUTS = {
    "Original": (False, False),
    "Menus visible": (False, True),
    "Tools visible": (True, False),
    "Compact": (True, True),
}


class Header:
    def __init__(self, viewer, bar, main, rail, tabs, menus, settings):
        self.v = viewer
        self.bar, self.main, self.tabs = bar, main, tabs
        self.divider = viewer.root.pack_slaves()[
            viewer.root.pack_slaves().index(main) - 1
        ]
        self.settings = settings
        self.choice = tk.StringVar(value="Compact")
        try:
            name = json.loads(settings.read_text(encoding="utf8"))
            if isinstance(name, str) and name in LAYOUTS:
                self.choice.set(name)
        except (OSError, ValueError):
            pass

        self.hamburger = self.button(rail, "☰")
        self.tools = self.button(tabs, "•••")
        for title, menu in menus.items():
            self.hamburger.menu.add_cascade(label=title, menu=menu)
        layout = tk.Menu(menus["View"], tearoff=False, bg=DARK, fg=INK)
        menus["View"].add_separator()
        menus["View"].add_cascade(label="Header layout", menu=layout)
        for name in LAYOUTS:
            layout.add_radiobutton(
                label=name, value=name, variable=self.choice, command=self.save
            )
        for menu in (menus["View"], self.tools.menu):
            menu.add_command(label="Open Design Studio", command=self.studio)
        self.tools.menu.add_separator()
        self.tools.menu.add_command(
            label="New file", accelerator="Ctrl+N", command=viewer.workspace.create
        )
        self.tools.menu.add_command(
            label="Split / close reference",
            accelerator="Ctrl+\\",
            command=viewer.workspace.split,
        )
        self.tools.menu.add_cascade(label="Git", menu=menus["Git"])
        self.tools.menu.add_cascade(label="Header layout", menu=layout)

        reader = viewer.reader
        self.type = self.button(reader.bar, "Aa")
        for name, action in [
            ("Smaller text", lambda: reader.style(-2)),
            ("Larger text", lambda: reader.style(2)),
            ("Cycle reading theme", reader.cycle),
        ]:
            self.type.menu.add_command(label=name, command=action)
        self.tools.menu.add_cascade(label="Typography", menu=self.type.menu)
        self.tools.menu.add_command(label="Outline", command=reader.toggle_outline)
        self.tools.menu.add_command(
            label="Reader / source", accelerator="Ctrl+Shift+M", command=reader.toggle
        )
        self.tools.menu.add_command(
            label="Flow", accelerator="F11", command=reader.toggle_flow
        )
        self.first = next(
            w for w in rail.pack_slaves() if w.pack_info()["side"] == "top"
        )
        viewer.root.bind("<Alt-m>", self.show_menu)
        tabs.bind("<Configure>", self.resize, add="+")
        self.narrow = False
        self.apply()

    @staticmethod
    def button(parent, text):
        b = tk.Menubutton(
            parent,
            text=text,
            bd=0,
            padx=10,
            bg=DARK,
            fg=INK,
            cursor="hand2",
            activebackground=HOVER,
            activeforeground="white",
            font=("Segoe UI", -15),
        )
        b.menu = tk.Menu(b, tearoff=False, bg=DARK, fg=INK)
        b.config(menu=b.menu)
        return b

    def show_menu(self, event):
        if not self.v.reader.flow:
            self.hamburger.menu.tk_popup(
                self.main.winfo_rootx(), self.main.winfo_rooty()
            )
        return "break"

    def studio(self):
        path = Path(__file__).with_name("studio") / "index.html"
        if path.is_file():
            os.startfile(path)
        else:
            messagebox.showinfo(
                "Studio", "Open the studio folder in the Mervive Code repository."
            )

    def save(self):
        self.apply()
        try:
            self.settings.parent.mkdir(parents=True, exist_ok=True)
            self.settings.write_text(json.dumps(self.choice.get()), encoding="utf8")
        except OSError as error:
            messagebox.showwarning("Layout for this session", str(error))

    def resize(self, event):
        narrow = event.width < 630
        if self.narrow != narrow:
            self.narrow = narrow
            self.reader_layout()

    def reader_layout(self):
        r = self.v.reader
        compact = self.condensed and not r.flow
        for widget in [r.progress, *r.controls, r.flow_button, self.type]:
            widget.pack_forget()
        widgets = [r.progress, *r.controls, r.flow_button]
        if compact:
            widgets = (
                []
                if self.narrow
                else [r.controls[0], self.type, r.controls[-1], r.flow_button]
            )
        r.flow_button.config(
            text="Exit   Esc" if r.flow else ("Flow" if compact else "Flow   F11")
        )
        for widget in widgets:
            widget.pack(side="left", fill="y")
        if not widgets:
            r.bar.pack_forget()
        elif r.path and not r.flow:
            r.bar.pack(
                in_=self.tabs, side="right", fill="y", before=self.v.workspace.strip
            )

    def apply(self):
        collapsed, self.condensed = LAYOUTS[self.choice.get()]
        if collapsed:
            self.bar.pack_forget()
            self.hamburger.pack(before=self.first, fill="x", ipady=8)
        else:
            self.hamburger.pack_forget()
            if not self.bar.winfo_manager():
                self.bar.pack(before=self.divider, fill="x")
        v = self.v
        if self.condensed:
            v.crumb_row.pack_forget()
            self.tools.pack(
                side="right",
                fill="y",
                before=v.tabframe if v.tabframe.winfo_manager() else v.workspace.strip,
            )
        else:
            self.tools.pack_forget()
            if v.path:
                v.crumb_row.pack(fill="x", ipady=4, after=self.tabs)
        self.reader_layout()
