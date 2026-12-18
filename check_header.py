"""Run in the project root on Windows. The fixtures and preferences are temporary."""

import os
import runpy
import tempfile
import time
from pathlib import Path
from unittest.mock import patch

from desktop_style import CHROME, SELECTED, CAPTION_HEIGHT, TAB_HEIGHT
from header_layout import LAYOUTS

app = runpy.run_path("viewer.pyw")


def settle(done=lambda: True):
    start = time.monotonic()
    while True:
        root.update()
        if errors:
            raise errors[0][1]
        if done():
            return
        assert time.monotonic() - start < 8
        time.sleep(0.02)


with tempfile.TemporaryDirectory() as temp, patch.dict(os.environ, LOCALAPPDATA=temp):
    p = Path(temp) / "Learning"
    p.mkdir()
    f = p / "note.md"
    f.write_text("# Test\n\n- [ ] Read\n", encoding="utf8")
    root = app["TkinterDnD"].Tk()
    root.attributes("-alpha", 0)
    errors = []
    root.report_callback_exception = lambda *e: errors.append(e)
    v = app["Viewer"](root)
    root.state("normal")
    root.geometry("1440x820")
    v.browse(p)
    v.show(f)
    settle(lambda: v.reader.complete)
    v.code.insert("end", "unsaved")
    draft = v.code.get("1.0", "end-1c")
    for name, (collapsed, compact) in LAYOUTS.items():
        v.header.choice.set(name)
        v.header.save()
        settle()
        for widget in (v.caption.frame, v.header.bar, v.header.tabs, v.reader.bar,
                       v.header.tools, v.sidebar, v.workspace.strip, v.crumb_row):
            assert widget.cget("bg") == CHROME, widget
        assert v.tabframe.cget("bg") == v.tabname.cget("bg") == SELECTED
        assert v.caption.frame.winfo_height() == CAPTION_HEIGHT
        assert v.header.tabs.winfo_height() == TAB_HEIGHT
        assert bool(v.header.hamburger.winfo_ismapped()) == collapsed
        assert bool(v.crumb_row.winfo_ismapped()) != compact
        assert v.code.get("1.0", "end-1c") == draft
    v.workspace.split()
    settle()

    v.reader.toggle()
    settle(lambda: v.reader.complete)
    from mervive_scrollbar import ReadingPosition

    ref = next(c for c in v.workspace.pin.winfo_children() if isinstance(c, ReadingPosition))
    main = v.reader.position_bar
    for bar in (ref, main):
        assert bar.winfo_ismapped()
        x, y = bar.winfo_width() // 2, bar.winfo_height() // 2
        origin, width = bar.text.winfo_x(), bar.text.winfo_width()
        bar.event_generate("<ButtonPress-1>", x=x, y=y)
        bar.event_generate("<B1-Motion>", x=x + x // 2, y=y)
        bar.event_generate("<ButtonRelease-1>", x=x + x // 2, y=y)
        settle()
        assert bar.text.winfo_x() > origin, (origin, bar.position, bar.get())
        assert bar.text.winfo_width() == width
        other = ref if bar is main else main
        assert other.position == .5
        bar.shift(.5)
        settle()
        assert bar.text.winfo_x() == origin
        assert main.position == ref.position == .5

    v.reader.toggle()
    settle()

    def drag(divider, delta):
        pane = divider.left
        start = pane.winfo_width()
        assert divider.winfo_ismapped()
        assert divider.winfo_x() == pane.winfo_x() + start
        divider.event_generate("<ButtonPress-1>", x=2, y=50)
        divider.event_generate("<B1-Motion>", x=2 + delta, y=50)
        settle()
        divider.event_generate("<ButtonRelease-1>", x=2, y=50)
        settle()
        assert pane.winfo_width() == start + delta, (start, delta, pane.winfo_width())
        assert divider.preferred() == start + delta

    drag(v.sidebar_divider, -72)
    drag(v.workspace.pin_divider, 46)
    v.toggle_sidebar()
    settle()
    assert not v.sidebar_divider.winfo_ismapped()
    drag(v.workspace.pin_divider, -32)
    v.toggle_sidebar()
    settle()
    assert v.sidebar.winfo_width() == 302
    assert v.sidebar.winfo_x() == 0
    assert v.code.get("1.0", "end-1c") == draft
    root.geometry("960x700")
    settle()
    assert v.header.tools.winfo_ismapped()
    assert v.header.hamburger.menu.entrycget(0, "label") == "File"
    assert v.header.tools.menu.entrycget(0, "label") == "Open Design Studio"
    v.header.tools.menu.invoke(3)
    settle()
    assert not v.workspace.pin
    import ctypes
    from graphite_caption import MonitorInfo, u

    for state in ("normal", "zoomed"):
        root.state(state)
        settle()
        hwnd = u.GetParent(root.winfo_id())
        original = root.winfo_geometry()
        for _ in range(3):
            v.reader.toggle_flow()
            settle()
            assert v.reader.flow and u.GetParent(root.winfo_id()) == hwnd
            info = MonitorInfo(ctypes.sizeof(MonitorInfo))
            assert u.GetMonitorInfoW(u.MonitorFromWindow(hwnd, 2), ctypes.byref(info))
            bounds = info.bounds
            assert root.winfo_width() == bounds.right - bounds.left
            assert root.winfo_height() == bounds.bottom - bounds.top
            v.reader.toggle_flow()
            settle()
            assert not v.reader.flow and u.GetParent(root.winfo_id()) == hwnd
            assert root.state() == state and root.winfo_geometry() == original, (root.state(),root.winfo_geometry())
    root.state("normal")
    settle()
    caption = v.caption
    assert caption.frame.winfo_ismapped() and caption.frame.winfo_y() == 0
    caption.buttons["Pin"].invoke()
    settle()
    assert root.attributes("-topmost")
    caption.buttons["Pin"].invoke()
    settle()
    assert not root.attributes("-topmost")
    caption.native.set(True)
    caption.save()
    settle()
    assert not caption.frame.winfo_ismapped()
    with patch("tkinter.messagebox.askyesnocancel", return_value=None):
        caption.buttons["Close"].invoke()
        assert root.winfo_exists()
    if v.notice_timer:
        root.after_cancel(v.notice_timer)
    root.destroy()
    root = app["TkinterDnD"].Tk()
    root.attributes("-alpha", 0)
    v = app["Viewer"](root)
    settle()
    assert v.sidebar.winfo_width() == 302
    assert v.header.choice.get() == "Compact"
    assert v.caption.native.get()
    v.quit_editor()
    print(
        "PASS divider drag and persistence, layouts, draft, narrow split, menu action, fullscreen and restart"
    )
