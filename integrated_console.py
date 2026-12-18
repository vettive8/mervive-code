"""Interactive Windows console sessions for the editor's bottom panel."""

from queue import Empty, Full, Queue
from threading import Event, Thread
import tkinter as tk
from mervive_scrollbar import MerviveScrollbar
from tkinter import font


KEYS = {
    "Return": "\r", "KP_Enter": "\r", "BackSpace": "\x7f", "Tab": "\t", "Escape": "\x1b",
    "Up": "\x1b[A", "Down": "\x1b[B", "Right": "\x1b[C", "Left": "\x1b[D",
    "Home": "\x1b[H", "End": "\x1b[F", "Insert": "\x1b[2~", "Delete": "\x1b[3~",
    "Prior": "\x1b[5~", "Next": "\x1b[6~",
}


class Console(tk.Frame):
    def __init__(self, parent, bg, fg):
        super().__init__(parent, bg=bg)
        self.process = None
        self.screen = None
        self.stream = None
        self.poll_job = None
        self.resize_job = None
        self.columns = 80
        self.rows = 13
        self.font = font.Font(family="Consolas", size=11)
        scrollbar = MerviveScrollbar(self, surface=bg)
        scrollbar.pack(side="right", fill="y")
        self.output = tk.Text(
            self, height=self.rows, bg=bg, fg=fg, selectbackground="#264f78",
            font=self.font, wrap="none", state="disabled", undo=False,
            relief="flat", borderwidth=0, padx=8, pady=4, highlightthickness=0,
            yscrollcommand=scrollbar.set,
        )
        self.output.tag_configure("cursor", background=fg, foreground=bg)
        self.output.pack(fill="both", expand=True)
        scrollbar.config(command=self.output.yview)
        self.output.bind("<KeyPress>", self.keypress)
        self.output.bind("<Control-Shift-V>", self.paste)
        self.output.bind("<Control-Shift-C>", self.copy)
        self.output.bind("<Configure>", self.schedule_resize)

    def running(self):
        return self.process is not None

    def start(self, argv, cwd, heading="", *, env=None, append=False, on_exit=None):
        if self.running():
            return False
        self.previous_output = self.output.get("1.0", "end-1c") + "\n\n" if append else ""
        if not cwd.is_dir():
            self.render_message(self.previous_output + f"Working directory does not exist: {cwd}")
            return False
        try:
            from pyte import HistoryScreen, Stream
            from winpty import PtyProcess
            process = PtyProcess.spawn(
                argv, cwd=str(cwd), env=env, dimensions=(self.rows, self.columns),
            )
        except ImportError:
            self.render_message(self.previous_output + "Install terminal support with: python -m pip install pywinpty pyte")
            return False
        except (OSError, RuntimeError, ValueError) as error:
            self.render_message(self.previous_output + str(error))
            return False

        self.process = process
        self.events = Queue(maxsize=128)
        self.stop_reader = Event()
        self.screen = HistoryScreen(self.columns, self.rows, history=2000)
        self.screen.write_process_input = self.send
        self.stream = Stream(self.screen)
        self.heading = heading
        self.on_exit = on_exit
        self.exit_message = ""
        self.render()
        Thread(target=self.read, args=(process, self.events, self.stop_reader), daemon=True).start()
        self.poll_job = self.after(30, self.poll)
        return True

    @staticmethod
    def read(process, events, stop):
        while not stop.is_set():
            try:
                data = process.read(4096)
            except (EOFError, OSError, RuntimeError):
                data = None
            if data == "":
                continue
            while not stop.is_set():
                try:
                    events.put(data, timeout=0.1)
                    break
                except Full:
                    continue
            if data is None:
                break

    def poll(self):
        self.poll_job = None
        changed = False
        for _ in range(32):
            try:
                data = self.events.get_nowait()
            except Empty:
                break
            if data is None:
                code = self.process.exitstatus
                self.exit_message = f"[Process exited with code {code}]" if code is not None else "[Session ended]"
                on_exit = self.on_exit
                self.close_process()
                self.render()
                if on_exit is not None:
                    on_exit(code)
                return
            self.stream.feed(data)
            changed = True
        if changed:
            self.render()
        if self.running():
            self.poll_job = self.after(30, self.poll)

    def schedule_resize(self, _event):
        if self.resize_job is not None:
            self.after_cancel(self.resize_job)
        self.resize_job = self.after(100, self.resize)

    def resize(self):
        self.resize_job = None
        if not self.output.winfo_ismapped():
            return
        columns = max(20, (self.output.winfo_width() - 16) // self.font.measure("M"))
        rows = max(3, (self.output.winfo_height() - 8) // self.font.metrics("linespace"))
        if (columns, rows) == (self.columns, self.rows):
            return
        self.columns, self.rows = columns, rows
        if self.running():
            self.screen.resize(lines=rows, columns=columns)
            try:
                self.process.setwinsize(rows, columns)
            except (OSError, RuntimeError):
                pass
            self.render()

    def render(self):
        history = ["".join(line[column].data if column in line else " " for column in range(max(line, default=-1) + 1)).rstrip()
                   for line in self.screen.history.top]
        display = [line.rstrip() for line in self.screen.display]
        cursor = self.screen.cursor
        if self.running():
            display[cursor.y] = display[cursor.y].ljust(cursor.x + 1)
        while display and not display[-1] and (not self.running() or len(display) > cursor.y + 1):
            display.pop()
        lines = ([self.heading] if self.heading else []) + history + display
        cursor_row = self.previous_output.count("\n") + len(history) + bool(self.heading) + cursor.y + 1
        if self.exit_message:
            lines.append(self.exit_message)
        self.render_message(self.previous_output + "\n".join(lines))
        if self.running() and not cursor.hidden:
            self.output.tag_add("cursor", f"{cursor_row}.{cursor.x}", f"{cursor_row}.{cursor.x + 1}")

    def render_message(self, message):
        first, last = self.output.yview()
        self.output.configure(state="normal")
        self.output.delete("1.0", "end")
        self.output.insert("1.0", message)
        self.output.configure(state="disabled")
        self.output.yview_moveto(first if last < 0.999 else 1.0)

    def append_message(self, message):
        self.render_message(self.output.get("1.0", "end-1c").rstrip() + "\n" + message)

    def send(self, value):
        if self.running():
            try:
                self.process.write(value)
            except (EOFError, OSError, RuntimeError):
                pass

    def keypress(self, event):
        if event.keysym in ("Shift_L", "Shift_R", "Control_L", "Control_R", "Alt_L", "Alt_R"):
            return None
        if event.keysym == "Tab" and event.state & 1:
            return None
        if event.keysym in ("c", "C") and event.state & 4 and self.output.tag_ranges("sel"):
            return self.copy()
        value = KEYS.get(event.keysym, event.char)
        if value:
            self.send(value)
            return "break"
        return None

    def paste(self, _event=None):
        try:
            value = self.clipboard_get()
        except tk.TclError:
            return "break"
        self.send(value.replace("\r\n", "\n").replace("\n", "\r"))
        return "break"

    def copy(self, _event=None):
        self.output.event_generate("<<Copy>>")
        return "break"

    def close_process(self):
        if self.poll_job is not None:
            self.after_cancel(self.poll_job)
            self.poll_job = None
        process, self.process = self.process, None
        self.on_exit = None
        if process is not None:
            self.stop_reader.set()
            try:
                process.close(force=True)
            except (OSError, RuntimeError):
                pass

    def destroy(self):
        self.close_process()
        if self.resize_job is not None:
            self.after_cancel(self.resize_job)
        super().destroy()

