import json
from pathlib import Path
import tkinter as tk
from tkinter import filedialog, messagebox

SUFFIX = ".codetour.json"
TAG = "code-tour-highlight"
SOURCE_SUFFIXES = {".cs", ".css", ".go", ".h", ".html", ".js", ".jsx", ".json", ".md",
                   ".ps1", ".py", ".pyw", ".rs", ".sh", ".sql", ".ts", ".tsx", ".txt", ".yaml", ".yml"}


def is_tour(path):
    return path.name.lower().endswith(SUFFIX)


def highlight_range(source, anchor):
    start = source.find(anchor)
    if start == -1 or source.find(anchor, start + 1) != -1:
        raise ValueError(f"Expected one match for {anchor!r}")
    first = source.count("\n", 0, start) + 1
    return first, first + anchor.count("\n")


def load_tour(path):
    path = path.resolve()
    data = json.loads(path.read_text(encoding="utf-8-sig"))
    title = data["title"]
    if not isinstance(title, str) or not title.strip() or data.get("version") != 1:
        raise ValueError("A tour needs a title and version 1.")
    steps = []
    for item in data["steps"]:
        file = (path.parent / item["file"]).resolve()
        anchor, text = item["anchor"], item["text"]
        seconds = item.get("seconds", 10)
        if (not file.is_relative_to(path.parent) or is_tour(file)
                or file.suffix.lower() not in SOURCE_SUFFIXES or not file.is_file()):
            raise ValueError(f"Expected a source file inside the tour folder: {item['file']}")
        if (not isinstance(anchor, str) or not anchor.strip() or not isinstance(text, str)
                or not text.strip() or type(seconds) is not int or not 1 <= seconds <= 120):
            raise ValueError("Each step needs an anchor, a caption, and 1 to 120 seconds.")
        highlight_range(file.read_text(encoding="utf-8-sig"), anchor)
        steps.append((file, anchor, text, seconds))
    if not steps:
        raise ValueError("A tour needs at least one step.")
    return title, steps


class CodeTour:
    def __init__(self, viewer):
        self.viewer = viewer
        self.root = viewer.root
        self.steps = []
        self.index = 0
        self.timer = None
        self.frame = tk.Frame(viewer.work, bg="#262626", padx=12, pady=8)
        row = tk.Frame(self.frame, bg="#262626")
        row.pack(fill="x")

        def button(text, command):
            control = tk.Button(row, text=text, command=command, bg="#353535", fg="#eee",
                                activebackground="#484848", activeforeground="white", bd=0, padx=10, pady=4)
            control.pack(side="left", padx=(0, 6))
            return control

        self.play_button = button("Play", self.toggle)
        self.previous_button = button("Previous", lambda: self.jump(self.index - 1))
        self.next_button = button("Next", lambda: self.jump(self.index + 1))
        button("Replay", lambda: self.jump(0, play=True))
        button("Close tour", self.close)
        self.heading = tk.Label(row, anchor="w", bg="#262626", fg="#f0f0f0")
        self.heading.pack(side="left", fill="x", expand=True, padx=8)
        self.caption = tk.Label(self.frame, anchor="w", justify="left", bg="#262626", fg="#ddd")
        self.caption.pack(fill="x", pady=(6, 0))
        self.frame.bind("<Configure>", lambda event: self.caption.configure(wraplength=max(200, event.width - 30)))
        viewer.code.tag_configure(TAG, background="#514519")

    def choose(self):
        path = filedialog.askopenfilename(parent=self.root, title="Open code tour",
                                         filetypes=[("Code tours", "*" + SUFFIX)])
        if path:
            self.open(Path(path))

    def open(self, path):
        try:
            title, steps = load_tour(path)
        except (OSError, ValueError, KeyError, TypeError) as error:
            messagebox.showerror("Open code tour", str(error), parent=self.root)
            return
        if not self.viewer.can_leave():
            return
        self.close()
        self.title, self.steps = title, steps
        self.jump(0)

    def close(self):
        self.pause()
        self.steps = []
        self.frame.pack_forget()
        self.viewer.code.tag_remove(TAG, "1.0", "end")

    def pause(self):
        if self.timer is not None:
            self.root.after_cancel(self.timer)
            self.timer = None
        self.play_button.configure(text="Play")

    def toggle(self):
        if self.timer is not None:
            self.pause()
        elif self.steps:
            self.jump(0 if self.index == len(self.steps) - 1 else self.index, play=True)

    def jump(self, index, play=False):
        self.pause()
        if not 0 <= index < len(self.steps):
            return
        file, anchor, text, seconds = self.steps[index]
        self.viewer.show(file, focus_editor=False)
        if self.viewer.path != file:
            return
        if not self.frame.winfo_manager():
            self.frame.pack(before=self.viewer.body, fill="x")
        self.index = index
        self.previous_button.configure(state="normal" if index > 0 else "disabled")
        self.next_button.configure(state="normal" if index + 1 < len(self.steps) else "disabled")
        code = self.viewer.code
        code.tag_remove(TAG, "1.0", "end")
        try:
            first, last = highlight_range(code.get("1.0", "end-1c"), anchor)
        except ValueError as error:
            self.heading.configure(text=f"{self.title} · {index + 1}/{len(self.steps)} · {file.name}")
            self.caption.configure(text=str(error))
            return
        code.tag_add(TAG, f"{first}.0", f"{last + 1}.0")
        code.yview(f"{max(1, first - 3)}.0")
        code.xview_moveto(0)
        lines = str(first) if first == last else f"{first}–{last}"
        self.heading.configure(text=f"{self.title} · {index + 1}/{len(self.steps)} · {file.name}:{lines}")
        self.caption.configure(text=text)
        if play and index + 1 < len(self.steps):
            self.play_button.configure(text="Pause")
            self.timer = self.root.after(seconds * 1000, self.advance)

    def advance(self):
        self.timer = None
        if self.viewer.path != self.steps[self.index][0]:
            self.pause()
            return
        self.jump(self.index + 1, play=True)

