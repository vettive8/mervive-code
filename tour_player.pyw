import json
from pathlib import Path
from queue import Empty, SimpleQueue
import subprocess
import sys
from threading import Thread
from time import monotonic
import tkinter as tk
from tkinter import filedialog, messagebox

from code_tour import SUFFIX, load_tour

BG = "#202126"
FG = "#f1f1f3"


class EditorConnection:
    def __init__(self, folder):
        self.folder = folder
        viewer = Path(__file__).with_name("viewer.pyw")
        self.process = subprocess.Popen(
            [sys.executable, str(viewer), "--tour-target", str(folder)],
            stdin=subprocess.PIPE, stdout=subprocess.PIPE,
            creationflags=subprocess.CREATE_NO_WINDOW,
        )
        self.responses = SimpleQueue()
        Thread(target=self.read_responses, daemon=True).start()

    def read_responses(self):
        with self.process.stdout as stream:
            for line in stream:
                try:
                    self.responses.put(json.loads(line))
                except (ValueError, UnicodeError):
                    self.responses.put({"error": "Mervive Code returned an unreadable result."})
        self.responses.put({"error": "The Mervive Code tour window has closed."})

    def show(self, file, anchor):
        command = {"action": "show", "file": str(file.relative_to(self.folder)), "anchor": anchor}
        self.process.stdin.write((json.dumps(command) + "\n").encode())
        self.process.stdin.flush()

    def close(self):
        try:
            self.process.stdin.close()
        except OSError:
            pass


class TourPlayer:
    def __init__(self, root, path):
        self.root = root
        self.title, self.steps = load_tour(path)
        self.editor = EditorConnection(path.parent)
        self.index = 0
        self.timer = None
        self.waiting = None
        root.title("Mervive Tour Player")
        root.attributes("-topmost", True)
        root.resizable(False, False)
        root.configure(bg=BG, padx=14, pady=12)
        root.geometry(f"+{max(10, root.winfo_screenwidth() - 490)}+70")
        root.protocol("WM_DELETE_WINDOW", self.close)

        tk.Label(root, text=self.title, bg=BG, fg=FG, font=("Segoe UI", 12, "bold"),
                 wraplength=410, justify="left").pack(anchor="w")
        self.heading = tk.Label(root, bg=BG, fg="#c0c3ce", font=("Segoe UI", 10))
        self.heading.pack(anchor="w", pady=(1, 7))
        self.caption = tk.Label(root, bg=BG, fg=FG, wraplength=410, justify="left",
                                font=("Segoe UI", 11))
        self.caption.pack(anchor="w", pady=(0, 10))
        row = tk.Frame(root, bg=BG)
        row.pack(anchor="w")

        def button(text, command):
            control = tk.Button(row, text=text, command=command, bg="#36383e", fg=FG,
                                activebackground="#4a4b53", activeforeground=FG,
                                disabledforeground="#85858b", relief="flat", padx=12, pady=5)
            control.pack(side="left", padx=(0, 6))
            return control

        self.play_button = button("Play", self.toggle)
        self.previous_button = button("Previous", lambda: self.jump(self.index - 1))
        self.next_button = button("Next", lambda: self.jump(self.index + 1))
        self.replay_button = button("Replay", lambda: self.jump(0, play=True))
        self.jump(0)

    def update_controls(self):
        ready = self.waiting is None and self.editor.process.poll() is None
        self.play_button.configure(state="normal" if ready else "disabled",
                                   text="Pause" if self.timer else "Play")
        self.replay_button.configure(state="normal" if ready else "disabled")
        self.previous_button.configure(state="normal" if ready and self.index else "disabled")
        self.next_button.configure(state="normal" if ready and self.index + 1 < len(self.steps) else "disabled")

    def pause(self):
        if self.timer is not None:
            self.root.after_cancel(self.timer)
            self.timer = None
        self.update_controls()

    def toggle(self):
        if self.timer is not None:
            self.pause()
        else:
            self.jump(0 if self.index == len(self.steps) - 1 else self.index, play=True)

    def jump(self, index, play=False):
        if self.waiting is not None or not 0 <= index < len(self.steps):
            return
        self.pause()
        self.index = index
        file, anchor, _, _ = self.steps[index]
        self.heading.configure(text=f"{index + 1}/{len(self.steps)} · {file.name}")
        self.caption.configure(text="Opening source in Mervive Code…")
        try:
            self.editor.show(file, anchor)
        except (OSError, ValueError):
            self.caption.configure(text="The Mervive Code tour window is unavailable.")
            return
        self.waiting = (play, monotonic() + 15)
        self.update_controls()
        self.poll()

    def poll(self):
        play, deadline = self.waiting
        try:
            result = self.editor.responses.get_nowait()
        except Empty:
            if monotonic() < deadline:
                self.root.after(50, self.poll)
                return
            self.editor.close()
            result = {"error": "Mervive Code did not respond. Reopen the tour to reconnect."}
        self.waiting = None
        if "error" in result:
            self.caption.configure(text=result["error"])
        else:
            file, _, caption, seconds = self.steps[self.index]
            first, last = result["lines"]
            lines = str(first) if first == last else f"{first}–{last}"
            self.heading.configure(text=f"{self.index + 1}/{len(self.steps)} · {file.name}:{lines}")
            self.caption.configure(text=caption)
            if play and self.index + 1 < len(self.steps):
                self.timer = self.root.after(seconds * 1000, lambda: self.jump(self.index + 1, play=True))
        self.update_controls()

    def close(self):
        self.editor.close()
        self.root.destroy()


def main():
    root = tk.Tk()
    root.withdraw()
    root.iconbitmap(default=str(Path(__file__).with_name("mervive-code-sharp.ico")))
    path = (sys.argv[1] if len(sys.argv) > 1 else filedialog.askopenfilename(
        parent=root, title="Open code tour", filetypes=[("Code tours", "*" + SUFFIX)]))
    if not path:
        root.destroy()
        return
    try:
        TourPlayer(root, Path(path).resolve())
    except (OSError, ValueError, KeyError, TypeError) as error:
        messagebox.showerror("Open code tour", str(error), parent=root)
        root.destroy()
        return
    root.deiconify()
    root.mainloop()


if __name__ == "__main__":
    main()

