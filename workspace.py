"""Document tabs and project actions for Mervive Code."""

from desktop_style import CHROME, HOVER, INK, TAB_HEIGHT
import os
from pathlib import Path
import tkinter as tk
from tkinter import messagebox, simpledialog
from mervive_scrollbar import MerviveScrollbar, ReadingPosition
from pane_divider import Divider

FIELDS = (
    "code",
    "editable",
    "original",
    "saved_bytes",
    "codec",
    "bom",
    "newline",
    "final_crlf",
    "document_status",
    "buffer_path",
    "start",
)


def dirty(state):
    return state["editable"] and state["code"].get("1.0", "end-1c") != state["original"]


class Workspace:
    def __init__(self, editor, tabs):
        self.v = editor
        self.buffers = {}
        self.paths = []
        self.pin = None
        self.strip = tk.Frame(tabs, bg=CHROME)
        self.strip.pack(side="left", fill="both", expand=True)
        self.menu = tk.Menu(tabs, tearoff=False, bg="#202124", fg="white")
        root = editor.root
        root.bind("<Control-Tab>", lambda e: self.next_tab())
        root.bind("<Control-w>", lambda e: editor.close_file())
        root.bind("<Control-n>", lambda e: self.create())
        root.bind("<Control-backslash>", lambda e: self.split())
        editor.files.bind("<F2>", lambda e: self.rename())

    def next_tab(self):
        if self.paths:
            self.v.show(
                self.paths[(self.paths.index(self.v.path) + 1) % len(self.paths)]
            )
        return "break"

    def paint(self):
        v = self.v
        if v.tour_window:
            self.paths.clear()
        if v.path and v.path not in self.paths:
            self.paths.append(v.path)
        for widget in self.strip.winfo_children():
            widget.destroy()
        self.menu.delete(0, "end")
        for p in self.paths:
            self.menu.add_command(label=str(p), command=lambda p=p: v.show(p))
        if self.paths:
            tk.Button(
                self.strip,
                text="▾",
                command=self.popup, activebackground=HOVER, activeforeground=INK,
                relief="flat",
                bd=0,
                bg=CHROME,
                fg=INK,
            ).pack(side="right", fill="y")
        for p in self.paths:
            if p == v.path:
                v.tabframe.pack(side="left", fill="y", before=self.strip)
                continue
            suffix = " •" if p in self.buffers and dirty(self.buffers[p]) else ""
            tk.Button(
                self.strip,
                text=p.name + suffix,
                command=lambda p=p: v.show(p),
                bg=CHROME,
                fg="#b9bec6",
                relief="flat",
                bd=0,
                padx=12,
                activebackground=HOVER,
                activeforeground="white",
            ).pack(side="left", fill="y")

    def popup(self):
        self.menu.tk_popup(self.strip.winfo_rootx(), self.strip.winfo_rooty() + TAB_HEIGHT)

    def park(self):
        v = self.v
        if v.path and v.body.winfo_manager():
            state = {key: getattr(v, key) for key in FIELDS}
            state["source"] = bool(v.reader.path and not v.reader.active)
            self.buffers[v.path] = state
            v.code.grid_remove()
            v.code.configure(yscrollcommand="", xscrollcommand="")
            v.deactivate()
            v.make_buffer()
            v.buffer_path = None
        else:
            v.deactivate()
        v.path = None

    def resume(self, path, focus):
        v = self.v
        state = self.buffers.pop(path)
        v.code.destroy()
        for key in FIELDS:
            setattr(v, key, state[key])
        v.attach_buffer()
        v.display_header(path)
        v.image_panel.pack_forget()
        v.body.pack(fill="both", expand=True)
        v.status.config(text=v.document_status)
        v.draw_map(v.code.get("1.0", "end-1c"))
        if dirty(state):
            v.tabname.config(text=path.name + " •")
        if focus:
            v.code.focus_set()
        v.reader.open(path, focus, source=state["source"])
        return True

    def switch(self, path, focus):
        v = self.v
        previous = v.path
        self.park()
        if path in self.buffers:
            state = self.buffers[path]
            if not dirty(state):
                try:
                    with path.open("rb") as stream:
                        changed = (
                            stream.read(len(state["saved_bytes"]) + 1)
                            != state["saved_bytes"]
                        )
                except OSError:
                    changed = False
                if changed and v.load_file(path, focus_editor=focus):
                    self.buffers.pop(path)["code"].destroy()
                    self.paint()
                    return True
            return self.resume(path, focus)
        if v.load_file(path, focus_editor=focus):
            return True
        if previous in self.buffers:
            self.resume(previous, True)
        elif previous:
            v.load_file(previous)
        return False

    def close(self):
        v = self.v
        if not v.can_leave():
            return
        if v.path in self.paths:
            self.paths.remove(v.path)
        v.clear_document()
        self.paint()
        while self.paths:
            if v.show(self.paths[-1]):
                break
            self.paths.pop()
            self.paint()

    def confirm_exit(self):
        v = self.v
        original = v.path
        pending = [p for p, s in self.buffers.items() if dirty(s)]
        if not v.can_leave():
            return False
        for path in pending:
            if not v.show(path) or not v.can_leave():
                return False
        if original and original != v.path:
            v.show(original)
        return True

    def moved(self, source, target):
        def new(p):
            return target / p.relative_to(source) if p.is_relative_to(source) else p

        self.paths = [new(p) for p in self.paths]
        self.buffers = {new(p): s for p, s in self.buffers.items()}
        for p, s in self.buffers.items():
            s["buffer_path"] = p
        if self.v.reader.path:
            self.v.reader.path = new(self.v.reader.path)
        self.paint()

    def destination(self, parent, name):
        if (
            not name
            or name in (".", "..")
            or any(c in name for c in '\\/:*?"<>|')
            or name.endswith((".", " "))
            or name.lower() == ".git"
            or Path(name).is_reserved()
        ):
            raise ValueError("Enter one valid Windows file or folder name.")
        if not parent.resolve().is_relative_to(self.v.folder.resolve()):
            raise ValueError("Choose a folder inside this workspace.")
        path = parent / name
        if os.path.lexists(path):
            raise ValueError("That name is already in use.")
        return path

    def create(self, parent=None, folder=False):
        v = self.v
        parent = parent or v.folder
        name = simpledialog.askstring(
            "New folder" if folder else "New file",
            f"Name in {parent.name}",
            parent=v.root,
        )
        if not name:
            return
        try:
            path = self.destination(parent, name)
            if folder:
                path.mkdir()
            else:
                path.touch(exist_ok=False)
            v.browse(v.folder)
            if folder:
                if parent != v.folder and v.files.exists(str(parent)):
                    v.set_branch(str(parent), True)
                if v.files.exists(str(path)):
                    v.files.see(str(path))
                    v.files.selection_set(str(path))
            else:
                v.reveal_document(path)
                if v.reader.active:
                    v.reader.toggle()
        except (ValueError, OSError) as exc:
            messagebox.showerror("Create", str(exc), parent=v.root)

    def rename(self):
        v = self.v
        if not v.files.focus() or v.transfer_job:
            return
        path = Path(v.files.focus())
        name = simpledialog.askstring(
            "Rename", "New name", initialvalue=path.name, parent=v.root
        )
        if not name or name == path.name:
            return
        try:
            target = self.destination(path.parent, name)
            path.rename(target)
            from tkinterdnd2 import MOVE

            v.follow_internal_transfer(path, target, MOVE)
            v.browse(v.folder)
            if v.files.exists(str(target)):
                v.files.selection_set(str(target))
                v.files.focus(str(target))
        except (ValueError, OSError) as exc:
            messagebox.showerror("Rename", str(exc), parent=v.root)

    def split(self):
        """Freeze the rendered view so changing tabs cannot edit the reference."""
        v = self.v
        if self.pin:
            self.pin_divider.destroy()
            v.pane.forget(self.pin)
            self.pin.destroy()
            self.pin = None
            return
        if not v.path or not v.body.winfo_manager():
            v.refresh_feedback("Open a lesson or text file to pin first.")
            return
        r = v.reader
        if r.active and not r.complete:
            r.flash("Still loading this document")
            return
        r.set_flow(False)
        src = r.text if r.active else v.code
        self.pin = panel = tk.Frame(v.pane, bg=CHROME)
        default = max(180, v.work.winfo_width() // 2)
        self.pin_divider = Divider(v.pane,panel,v.reader.settings.with_name("reference-width.json"),default)
        width = max(180,min(self.pin_divider.preferred(),v.work.winfo_width()-280))
        v.pane.add(panel,before=v.work,width=width,minsize=180)
        head = tk.Frame(panel, bg=CHROME, height=TAB_HEIGHT)
        head.pack(fill="x")
        head.pack_propagate(False)
        tk.Button(
            head, text="×", command=self.split, bg=CHROME, fg=INK, activebackground=HOVER, activeforeground=INK, bd=0, padx=12
        ).pack(side="right", fill="y")
        tk.Label(
            head,
            text="Reference   /   " + v.path.name,
            bg=CHROME,
            fg=INK,
            padx=14,
        ).pack(side="left", fill="y")
        text = tk.Text(
            panel,
            wrap="word",
            bg=src.cget("bg"),
            fg=src.cget("fg"),
            font=src.cget("font"),
            padx=22,
            pady=14,
            bd=0,
            highlightthickness=0,
            spacing3=5,
        )
        bar = MerviveScrollbar(panel, surface=src.cget("bg"), command=text.yview)
        bar.pack(side="right", fill="y")
        text.config(yscrollcommand=bar.set)
        text.pack(fill="both", expand=True)
        ReadingPosition(text, src.cget("bg"))
        text.insert("1.0", src.get("1.0", "end-1c"))
        if r.active and r.images:
            text.images = list(r.images)
            for what, image, at in src.dump("1.0", "end", image=True):
                text.image_create(at, image=image)
        for tag in src.tag_names():
            if tag in ("sel", "match") or tag.startswith("url:"):
                continue
            opts = {
                k: src.tag_cget(tag, k)
                for k in (
                    "font",
                    "foreground",
                    "background",
                    "spacing1",
                    "spacing3",
                    "lmargin1",
                    "lmargin2",
                    "underline",
                    "overstrike",
                )
            }
            text.tag_configure(tag, **{k: x for k, x in opts.items() if x != ""})
            ranges = src.tag_ranges(tag)
            for i in range(0, len(ranges), 512):
                text.tag_add(tag, *ranges[i : i + 512])
        text.config(state="disabled")
        text.yview(src.index("@0,0"))
        if r.active:
            r.toggle()
