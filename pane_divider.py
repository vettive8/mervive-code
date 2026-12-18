"""Resizable dividers for the Explorer and pinned reference panes."""

from desktop_style import CHROME
import json
import tkinter as tk

WIDTH = 9


class Divider(tk.Canvas):
    def __init__(self, pane, left, setting, default):
        super().__init__(
            pane,
            width=WIDTH,
            bd=0,
            highlightthickness=0,
            bg=CHROME,
            cursor="sb_h_double_arrow",
            takefocus=True,
        )
        self.left = left
        self.setting = setting
        self.default = default
        self.offset = None
        self.hover = False
        # A sibling anchored to the pane edge tracks both resize and hide/show.
        self.place(in_=left, relx=1, relheight=1)
        self.bind("<Configure>", self.paint)
        self.bind("<Enter>", self.enter)
        self.bind("<Leave>", self.leave)
        self.bind("<Button-1>", self.press)
        self.bind("<B1-Motion>", self.drag)
        self.bind("<ButtonRelease-1>", self.release)
        self.bind("<Double-Button-1>", self.reset)
        self.bind("<FocusIn>", self.paint)
        self.bind("<FocusOut>", self.paint)
        self.bind("<Left>", lambda e: self.step(-16))
        self.bind("<Right>", lambda e: self.step(16))

    def preferred(self):
        try:
            width = json.loads(self.setting.read_text(encoding="utf8"))
            if type(width) is int and 100 <= width <= 16000:
                return width
        except (OSError, ValueError):
            pass
        return self.default

    def paint(self, event=None):
        active = self.hover or self.offset is not None or self.focus_get() == self
        mid = self.winfo_height() // 2
        x = WIDTH // 2
        self.delete("all")
        self.create_line(
            x,
            0,
            x,
            self.winfo_height(),
            width=2 if active else 1,
            fill="#78dfc4" if active else "#353535",
        )
        self.create_line(
            x,
            mid - 15,
            x,
            mid + 15,
            width=4 if active else 3,
            capstyle="round",
            fill="#a0f0d9" if active else "#65696e",
        )

    def enter(self, event):
        self.hover = True
        self.paint()

    def leave(self, event):
        self.hover = False
        self.paint()

    def press(self, event):
        self.offset = event.x
        self.paint()

    def drag(self, event):
        if self.offset is not None:
            self.resize_to(event.x_root - self.master.winfo_rootx() - self.offset)

    def resize_to(self, x):
        pane = self.master
        names = list(map(str, pane.panes()))
        index = names.index(str(self.left))
        right = pane.nametowidget(names[index + 1])
        low = self.left.winfo_x() + int(pane.panecget(self.left, "minsize"))
        high = (
            right.winfo_x()
            + right.winfo_width()
            - WIDTH
            - int(pane.panecget(right, "minsize"))
        )
        if low <= high:
            pane.sash_place(index, max(low, min(x, high)), 0)

    def release(self, event=None):
        self.offset = None
        self.paint()
        self.update_idletasks()
        try:
            self.setting.parent.mkdir(parents=True, exist_ok=True)
            self.setting.write_text(str(self.left.winfo_width()), encoding="utf8")
        except OSError:
            pass

    def reset(self, event):
        self.move(self.left.winfo_x() + self.default)

    def step(self, delta):
        self.move(self.winfo_x() + delta)
        self.release()
        return "break"
