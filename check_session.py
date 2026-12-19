import os
import runpy
import sys
import tempfile
import time
from pathlib import Path
from unittest.mock import patch

m = runpy.run_path("viewer.pyw")


def window(*args):
    # Exercise the real startup path without blocking on the event loop.
    class TestRoot(m["TkinterDnD"].Tk):
        def __init__(self):
            super().__init__()
            self.attributes("-alpha", 0)

        def mainloop(self):
            self.update()

        def destroy(self):
            # This suite starts multiple Tk interpreters in a single process.
            # Do not let a previous window's timers leak into the next test.
            for timer in self.tk.call("after", "info"):
                self.tk.call("after", "cancel", timer)
            super().destroy()

    with (
        patch.object(m["TkinterDnD"], "Tk", TestRoot),
        patch.object(sys, "argv", ["viewer.pyw", *map(str, args)]),
    ):
        app = runpy.run_path("viewer.pyw", run_name="__main__")["app"]
    assert not app.reader.flow and app.caption.restore_frame is None
    assert app.caption.frame.winfo_ismapped() and app.sidebar.winfo_ismapped()
    return app


def render(v):
    start = time.monotonic()
    while not v.reader.tasks and time.monotonic() - start < 3:
        v.root.update()
        time.sleep(0.01)
    assert v.reader.active and v.reader.tasks


with tempfile.TemporaryDirectory() as d, patch.dict(os.environ, LOCALAPPDATA=d):
    folder = Path(d) / "Learning"
    sub = folder / "Git notes"
    sub.mkdir(parents=True)
    file = sub / "day 1.md"
    file.write_text("- [ ] Test\n")
    setting = m["folder_setting"]()
    setting.parent.mkdir()
    setting.write_text(str(folder), encoding="utf8")
    assert m["startup_session"]() == (folder, None)
    v = window()
    v.show(file, focus_editor=False)
    render(v)
    v.reader.toggle_flow()
    v.root.update()
    assert v.caption.restore_frame is not None and not v.reader.bar.winfo_ismapped()
    assert v.reader.text.tag_cget("accent", "foreground") == v.reader.text.cget("fg")
    v.open_find()
    v.root.update()
    assert v.findbar.winfo_ismapped()
    v.reader.escape(None)
    assert v.reader.flow and not v.findbar.winfo_manager()
    v.reader.escape(None)
    v.root.update()
    assert not v.reader.flow and v.reader.bar.winfo_ismapped()
    v.reader.toggle_flow()
    v.code.replace("1.3", "1.4", "x")
    with patch("tkinter.messagebox.askyesnocancel", return_value=None):
        v.quit_editor()
    assert v.root.winfo_exists()
    with patch("tkinter.messagebox.askyesnocancel", return_value=True):
        v.quit_editor()
    assert m["startup_session"]() == (folder, file)
    v = window()
    render(v)
    assert (
        v.path == file
        and v.reader.text.get("1.0") == "\u2611"
        and v.files.exists(str(file))
    )
    v.close_file()
    v.quit_editor()
    assert m["startup_session"]() == (folder, None)
    empty = sub / "New note.MD"
    empty.touch()
    v = window(empty)
    assert v.path == empty and v.reader.path == empty and not v.reader.active
    assert v.editable and v.code.cget("state") == "normal"
    v.code.insert("1.0", "# Draft")
    v.refresh_workspace()
    assert v.code.get("1.0", "end-1c") == "# Draft" and not v.reader.active
    assert v.save()
    v.refresh_workspace()
    assert not v.reader.active
    empty.write_text("# Changed on disk", encoding="utf-8")
    v.refresh_workspace()
    assert not v.reader.active and v.code.get("1.0", "end-1c") == "# Changed on disk"
    v.quit_editor()

    v = window(file)
    render(v)
    assert v.path == file and v.reader.bar.winfo_ismapped()
    v.reader.toggle_flow()
    v.refresh_workspace()
    assert v.reader.flow
    v.quit_editor()
    v = window()
    render(v)
    assert v.path == file
    v.quit_editor()

    empty.write_bytes(b"")
    v = window("--split", empty, file)
    render(v)
    assert v.path == file and v.workspace.pin.winfo_ismapped()
    assert abs(v.workspace.pin.winfo_width() - v.work.winfo_width()) < 20, (
        v.workspace.pin.winfo_width(), v.work.winfo_width()
    )
    v.quit_editor()
    print("PASS direct Markdown, empty Source, refresh, explicit Flow, restore and empty split")
    m["remember_session"](folder, sub / "missing.md")
    assert m["startup_session"]() == (folder, None)
    setting.with_name("session.json").write_text("bad")
    assert m["startup_session"]() == (folder, None)
    print(
        "PASS legacy folder, Explorer reader, cancel, save, nested restore, checkbox, empty tab, missing file, corrupt session"
    )
