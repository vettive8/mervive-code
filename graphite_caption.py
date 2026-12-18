"""Graphite caption for the Windows editor. Preserve the native resizable frame."""

from desktop_style import CHROME as GRAPHITE, MUTED, HOVER, ACCENT, CAPTION_HEIGHT, BUTTON_WIDTH
import ctypes
from ctypes import wintypes
import tkinter as tk
from tkinter import messagebox

u = ctypes.WinDLL("user32", use_last_error=True)
u.GetParent.restype = wintypes.HWND
u.GetParent.argtypes = [wintypes.HWND]
u.GetWindowLongW.argtypes = [wintypes.HWND, ctypes.c_int]
u.SetWindowLongW.argtypes = [wintypes.HWND, ctypes.c_int, wintypes.LONG]
u.SendMessageW.argtypes = [
    wintypes.HWND,
    wintypes.UINT,
    wintypes.WPARAM,
    wintypes.LPARAM,
]
u.SendMessageW.restype = ctypes.c_ssize_t
u.GetSystemMenu.restype = wintypes.HMENU
u.GetSystemMenu.argtypes = [wintypes.HWND, wintypes.BOOL]
u.TrackPopupMenu.argtypes = [
    wintypes.HMENU,
    wintypes.UINT,
    ctypes.c_int,
    ctypes.c_int,
    ctypes.c_int,
    wintypes.HWND,
    ctypes.c_void_p,
]
u.SetWindowPos.argtypes = [
    wintypes.HWND,
    wintypes.HWND,
    ctypes.c_int,
    ctypes.c_int,
    ctypes.c_int,
    ctypes.c_int,
    wintypes.UINT,
]
class MonitorInfo(ctypes.Structure):
    _fields_ = [("size", wintypes.DWORD), ("bounds", wintypes.RECT),
                ("work", wintypes.RECT), ("flags", wintypes.DWORD)]


u.MonitorFromWindow.argtypes = [wintypes.HWND, wintypes.DWORD]
u.MonitorFromWindow.restype = wintypes.HANDLE
u.GetMonitorInfoW.argtypes = [wintypes.HANDLE, ctypes.POINTER(MonitorInfo)]
u.GetWindowRect.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.RECT)]
WS_THICKFRAME = 0x00040000
WS_CAPTION = 0x00C00000


class Caption:
    def __init__(self, editor, setting, configure_frame):
        self.editor = editor
        self.root = root = editor.root
        self.setting = setting
        self.configure_frame = configure_frame
        self.hwnd = u.GetParent(root.winfo_id())
        self.restore_frame = None
        self.job = None
        self.native = tk.BooleanVar(root, setting.exists())
        self.frame = tk.Frame(root, bg=GRAPHITE, height=CAPTION_HEIGHT)
        self.frame.pack_propagate(False)
        self.buttons = {}
        for name, glyph, action in [
            ("Close", "\ue8bb", editor.quit_editor),
            ("Maximize", "\ue922", self.zoom),
            ("Minimize", "\ue921", root.iconify),
            ("Pin", "\ue718", self.pin),
        ]:
            area = tk.Frame(self.frame, width=BUTTON_WIDTH if name != "Pin" else 34, bg=GRAPHITE)
            area.pack(side="right", fill="y")
            area.pack_propagate(False)
            hot = "#c42b1c" if name == "Close" else HOVER
            button = tk.Button(
                area,
                text=glyph,
                command=action,
                bg=GRAPHITE,
                bd=0,
                relief="flat",
                fg=MUTED if name == "Pin" else "#dedede",
                font=("Segoe MDL2 Assets", -12 if name == "Pin" else -10),
                activebackground=hot,
                activeforeground="white",
                highlightthickness=0,
            )
            button.pack(fill="both", expand=True)
            button.bind("<Enter>", lambda e, c=hot: e.widget.configure(bg=c))
            button.bind("<Leave>", lambda e: e.widget.configure(bg=GRAPHITE))
            self.buttons[name] = button
            if name == "Pin":
                button.bind(
                    "<Enter>",
                    lambda e: editor.refresh_feedback(
                        "Unpin window"
                        if root.attributes("-topmost")
                        else "Keep window on top"
                    ),
                    add="+",
                )
        self.title = tk.Canvas(self.frame, bg=GRAPHITE, highlightthickness=0, bd=0)
        self.title.pack(fill="both", expand=True)
        self.title.bind("<Configure>", self.draw)
        self.title.bind("<ButtonPress-1>", self.drag)
        self.title.bind("<Double-Button-1>", lambda e: self.zoom())
        self.title.bind("<Button-3>", self.system_menu)
        root.bind("<Map>", self.schedule, add="+")
        root.bind("<Configure>", self.schedule, add="+")
        self.sync()

    def fullscreen(self, enabled):
        # Tk's -fullscreen recreates the Windows wrapper. Resize it in place
        # instead, keeping the maximize state, focus and underlying widgets.
        if enabled == (self.restore_frame is not None):
            return
        hwnd = u.GetParent(self.root.winfo_id())
        mask = WS_CAPTION | WS_THICKFRAME
        style = u.GetWindowLongW(hwnd, -16)
        if enabled:
            previous = wintypes.RECT()
            monitor = u.MonitorFromWindow(hwnd, 2)
            info = MonitorInfo(ctypes.sizeof(MonitorInfo))
            if not u.GetWindowRect(hwnd, ctypes.byref(previous)) or not u.GetMonitorInfoW(monitor, ctypes.byref(info)):
                raise ctypes.WinError(ctypes.get_last_error())
            self.restore_frame = previous, style & mask
            bounds, bits = info.bounds, 0
        else:
            bounds, bits = self.restore_frame
        u.SetWindowLongW(hwnd, -16, (style & ~mask) | bits)
        # FRAMECHANGED | NOACTIVATE | NOZORDER | NOREDRAW
        if not u.SetWindowPos(hwnd, 0, bounds.left, bounds.top,
                              bounds.right - bounds.left, bounds.bottom - bounds.top, 0x3C):
            error = ctypes.get_last_error()
            u.SetWindowLongW(hwnd, -16, style)
            if enabled:
                self.restore_frame = None
            raise ctypes.WinError(error)
        if not enabled:
            self.restore_frame = None

    def redraw(self):
        # INVALIDATE | ALLCHILDREN | UPDATENOW | FRAME
        u.RedrawWindow(u.GetParent(self.root.winfo_id()), None, None, 0x0581)

    def schedule(self, event):
        if event.widget is self.root and self.job is None:
            self.job = self.root.after_idle(self.sync)

    def sync(self):
        self.job = None
        if self.restore_frame is not None or self.root.state() in (
            "iconic",
            "withdrawn",
        ):
            return
        hwnd = u.GetParent(self.root.winfo_id())
        if not hwnd:
            return
        if self.hwnd != hwnd:
            self.editor.window_frame = self.configure_frame(self.root)
            self.hwnd = hwnd
        style = u.GetWindowLongW(hwnd, -16)
        native = self.native.get()
        wanted = style | WS_CAPTION if native else style & ~WS_CAPTION
        if wanted != style:
            u.SetWindowLongW(hwnd, -16, wanted)
            u.SetWindowPos(
                hwnd, 0, 0, 0, 0, 0, 0x37
            )  # FRAMECHANGED without moving or activating
        if native or u.GetWindowLongW(hwnd, -16) & WS_CAPTION:
            self.frame.pack_forget()
        elif not self.frame.winfo_manager():
            first = next(
                child
                for child in self.root.pack_slaves()
                if child.pack_info()["side"] == "top"
            )
            self.frame.pack(side="top", fill="x", before=first)
        self.draw()

    def save(self):
        self.sync()
        try:
            if self.native.get():
                self.setting.parent.mkdir(parents=True, exist_ok=True)
                self.setting.write_text("native", encoding="ascii")
            else:
                self.setting.unlink(missing_ok=True)
        except OSError as exc:
            messagebox.showwarning(
                "Title bar for this session", str(exc), parent=self.root
            )

    def draw(self, event=None):
        c = self.title
        c.delete("all")
        width = c.winfo_width()
        c.create_image(16, 15, image=self.editor.brand)
        if width > 370:
            c.create_text(
                35,
                15,
                text="Mervive Code",
                fill="#cbced2",
                anchor="w",
                font=("Segoe UI Semibold", -13),
            )
        folder = self.editor.folder
        file = self.editor.path
        parts = [folder.name or str(folder)]
        if file:
            parts.extend(
                file.relative_to(folder).parts
                if file.is_relative_to(folder)
                else [file.name]
            )
        label = "   /   ".join(parts)
        item = c.create_text(0, CAPTION_HEIGHT // 2, text=label, fill="#c9cdd2", font=("Segoe UI", -13))
        left = 144 if width > 370 else 34
        while len(parts) > 1 and c.bbox(item)[2] - c.bbox(item)[0] > width - left - 14:
            parts.pop(0)
            c.itemconfigure(item, text="   /   ".join(parts))
        half = (c.bbox(item)[2] - c.bbox(item)[0]) // 2
        if half * 2 > width - left - 14:
            c.delete(item)
        else:
            c.coords(
                item,
                min(width - half - 8, max(left + half, self.frame.winfo_width() // 2)),
                15,
            )
        self.buttons["Maximize"].config(
            text="\ue923" if self.root.state() == "zoomed" else "\ue922"
        )
        self.buttons["Pin"].config(
            fg=ACCENT if self.root.attributes("-topmost") else MUTED
        )

    def drag(self, event):
        u.ReleaseCapture()
        u.SendMessageW(
            self.hwnd, 0xA1, 2, (event.x_root & 65535) | ((event.y_root & 65535) << 16)
        )

    def zoom(self):
        self.root.state("normal" if self.root.state() == "zoomed" else "zoomed")

    def pin(self):
        self.root.attributes("-topmost", not self.root.attributes("-topmost"))
        self.draw()
        self.editor.refresh_feedback(
            "Pinned on top" if self.root.attributes("-topmost") else "Window unpinned"
        )

    def system_menu(self, event):
        menu = u.GetSystemMenu(self.hwnd, False)
        cmd = u.TrackPopupMenu(
            menu, 0x102, event.x_root, event.y_root, 0, self.hwnd, None
        )
        if cmd:
            u.PostMessageW(self.hwnd, 0x112, cmd, 0)
