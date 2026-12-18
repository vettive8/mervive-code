"""A small Git client. Only run explicit argument vectors, never shell commands."""

from pathlib import Path
import os
import subprocess
import tkinter as tk
from tkinter import messagebox, simpledialog
from concurrent.futures import ThreadPoolExecutor
from mervive_scrollbar import MerviveScrollbar

BG = "#191919"
FG = "#e5e5e5"


def git(folder, *args):
    result = subprocess.run(
        ["git", "--literal-pathspecs", *args],
        cwd=folder,
        env={**os.environ, "GIT_TERMINAL_PROMPT": "0", "GCM_INTERACTIVE": "never"},
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        creationflags=subprocess.CREATE_NO_WINDOW,
        timeout=60,
        stdin=subprocess.DEVNULL,
    )
    if result.returncode:
        raise RuntimeError(
            (result.stderr or result.stdout).decode("utf8", "replace")[:2000]
        )
    return result.stdout.decode("utf8", "replace")


def entries(folder):
    root = Path(git(folder, "rev-parse", "--show-toplevel").strip())
    branch = git(root, "branch", "--show-current").strip() or "Detached HEAD"
    changes = git(root, "status", "--porcelain=v1", "-z", "--no-renames", "-uall")
    rows = []
    for item in changes.split("\0"):
        if not item:
            continue
        x, y = item[:2]
        path = item[3:]
        if x not in " ?":
            rows.append(("Staged", path, x))
        if y != " ":
            rows.append(("Working", path, y))
    log = (
        git(root, "log", "-40", "--format=%H %s")
        if git(root, "rev-parse", "--revs-only", "HEAD").strip()
        else ""
    )
    for line in log.splitlines():
        key, _, title = line.partition(" ")
        rows.append(("History", title, key))
    return root, branch, rows


def preview(root, row):
    kind, name, key = row
    if kind == "History":
        return git(
            root, "show", "--no-ext-diff", "--no-textconv", "--stat", "--patch", key
        )
    if key == "?":
        path = root / name
        if path.is_symlink() or not path.is_file():
            return "Untracked link or directory"
        with path.open("rb") as f:
            data = f.read(128 * 1024)
        return "Untracked file · first 128 KiB\n\n" + (
            data.decode("utf8", "replace") if b"\0" not in data else "Binary file"
        )
    return git(
        root,
        "diff",
        "--no-ext-diff",
        "--no-textconv",
        *(["--cached"] if kind == "Staged" else []),
        "--",
        name,
    )


class GitPanel(tk.Toplevel):
    def __init__(self, parent, folder):
        super().__init__(parent)
        self.title("Git  /  " + folder.name)
        self.geometry("1060x670")
        self.configure(bg=BG)
        self.folder = folder
        self.busy = False
        self.pool = ThreadPoolExecutor(max_workers=1)
        self.protocol("WM_DELETE_WINDOW", self.close)
        top = tk.Frame(self, bg="#232323")
        top.pack(fill="x")
        self.branch = tk.Label(top, bg="#232323", fg="#78dfc4", padx=16)
        self.branch.pack(side="left")
        for label, cmd in [
            ("Refresh", self.refresh),
            ("Stage", lambda: self.change("Stage")),
            ("Unstage", lambda: self.change("Unstage")),
            ("Commit staged…", self.commit),
            ("Push…", self.push),
        ]:
            tk.Button(
                top,
                text=label,
                command=cmd,
                bg="#232323",
                fg=FG,
                relief="flat",
                padx=12,
                pady=9,
            ).pack(side="left")
        self.status = tk.Label(
            self,
            bg="#232323",
            fg=FG,
            anchor="w",
            padx=12,
            pady=6,
            font=("Consolas", -14),
        )
        self.status.pack(side="bottom", fill="x")
        split = tk.PanedWindow(self, bg="#393939", sashwidth=4, bd=0)
        split.pack(fill="both", expand=True)
        left = tk.Frame(split, bg=BG)
        split.add(left, width=335)
        self.files = tk.Listbox(
            left,
            bg=BG,
            fg=FG,
            bd=0,
            highlightthickness=0,
            selectbackground="#294759",
            activestyle="none",
            exportselection=False,
            font=("Segoe UI", -15),
        )
        rail = MerviveScrollbar(left, surface=BG, command=self.files.yview)
        rail.pack(side="right", fill="y")
        self.files.configure(yscrollcommand=rail.set)
        self.files.pack(fill="both", expand=True)
        self.files.bind("<<ListboxSelect>>", self.select)
        panel = tk.Frame(split, bg=BG)
        split.add(panel, stretch="always")
        self.diff = tk.Text(
            panel,
            bg=BG,
            fg=FG,
            wrap="char",
            font=("Consolas", -15),
            state="disabled",
            padx=14,
            pady=12,
            bd=0,
            highlightthickness=0,
        )
        scroll = MerviveScrollbar(panel, surface=BG, command=self.diff.yview)
        scroll.pack(side="right", fill="y")
        self.diff.configure(yscrollcommand=scroll.set)
        self.diff.pack(fill="both", expand=True)
        for tag, color in [("+", "#8be2ac"), ("-", "#ff9c9c"), ("@", "#99c6ff")]:
            self.diff.tag_configure(tag, foreground=color)
        self.rows = []
        self.refresh()

    def close(self):
        if not self.busy:
            self.pool.shutdown(wait=False)
            self.destroy()

    def work(self, label, task, done):
        if self.busy:
            return
        self.status.config(text=label)
        self.busy = True
        job = self.pool.submit(task)

        def poll():
            if not job.done():
                self.after(40, poll)
                return
            self.busy = False
            try:
                result = job.result()
            except Exception as exc:
                self.status.config(text="Git command failed")
                self.display(str(exc))
                return
            done(result)

        poll()

    def refresh(self):
        self.work(
            "git status   ·   git log -40", lambda: entries(self.folder), self.populate
        )

    def populate(self, info):
        self.folder, branch, self.rows = info
        self.has_history = any(row[0] == "History" for row in self.rows)
        self.branch.config(text=branch)
        self.files.delete(0, "end")
        for kind, name, key in self.rows:
            label = key[:8] if kind == "History" else kind + "  " + key
            self.files.insert("end", "  " + label + "    " + name)
        self.display(
            "Select a file to compare saved changes or a commit to inspect its history.\n\nGit reads saved files. Save drafts with Ctrl+S first."
        )

    def display(self, value):
        self.diff.config(state="normal")
        self.diff.delete("1.0", "end")
        for line in value[:250000].splitlines():
            self.diff.insert("end", line + "\n", (line[:1],))
        if len(value) > 250000:
            self.diff.insert("end", "… Preview truncated")
        self.diff.config(state="disabled")

    def current(self):
        sel = self.files.curselection()
        return self.rows[sel[0]] if sel else None

    def select(self, event=None):
        row = self.current()
        if not row:
            return
        if self.busy:
            return

        def show(value):
            if row == self.current():
                self.display(value)
            else:
                self.select()

        kind, name, key = row
        command = {
            "History": "git show " + key[:8],
            "Staged": "git diff --cached -- " + name,
            "Working": "Untracked file" if key == "?" else "git diff -- " + name,
        }[kind]
        self.work(command, lambda: preview(self.folder, row), show)

    def execute(self, *args):
        label = subprocess.list2cmdline(["git", *args])

        def done(result):
            self.populate(result)
            self.status.config(text=label + "    ✓")

        def run():
            git(self.folder, *args)
            return entries(self.folder)

        self.work(label, run, done)

    def change(self, action):
        row = self.current()
        required = "Working" if action == "Stage" else "Staged"
        if not row or row[0] != required:
            self.status.config(text="Select a " + required.lower() + " file first.")
            return
        if action == "Stage":
            self.execute("add", "--", row[1])
        elif self.has_history:
            self.execute("restore", "--staged", "--", row[1])
        else:
            self.execute("rm", "--cached", "--", row[1])

    def commit(self):
        if self.busy:
            return
        staged = [name for kind, name, _ in self.rows if kind == "Staged"]
        if not staged:
            self.status.config(text="Stage at least one change first.")
            return
        msg = simpledialog.askstring(
            "Commit staged files",
            "Commit all staged changes in "
            + self.folder.name
            + "?\n"
            + "\n".join(staged[:8])
            + "\n\nCommit message",
            parent=self,
        )
        if msg and msg.strip():
            self.execute("commit", "-m", msg.strip())

    def push(self):
        if not self.busy and messagebox.askyesno(
            "Git push",
            f"Push {self.branch.cget('text')} from {self.folder} to its configured remote?",
            default="no",
            parent=self,
        ):
            self.execute("push")
