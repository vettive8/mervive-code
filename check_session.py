import os
import runpy
import tempfile
import time
from pathlib import Path
from unittest.mock import patch

m = runpy.run_path("viewer.pyw")


def window():
    root = m["TkinterDnD"].Tk()
    root.attributes("-alpha", 0)
    app = m["Viewer"](root)
    folder, path = m["startup_session"]()
    app.browse(folder)
    if path:
        app.reveal_document(path)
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
    m["remember_session"](folder, sub / "missing.md")
    assert m["startup_session"]() == (folder, None)
    setting.with_name("session.json").write_text("bad")
    assert m["startup_session"]() == (folder, None)
    print(
        "PASS legacy folder, Explorer reader, cancel, save, nested restore, checkbox, empty tab, missing file, corrupt session"
    )
