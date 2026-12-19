"""Run from the repository root with python -B check_workspace.py on Windows."""

import os, runpy, tempfile, time, tkinter as tk
from pathlib import Path
from unittest.mock import patch
from PIL import Image
from git_panel import GitPanel, git, entries, preview
from markdown_reader import blocks


def wait(condition=lambda: True, limit=8):
    start = time.monotonic()
    while True:
        root.update()
        if errors:
            raise errors[0][1]
        if condition():
            break
        assert time.monotonic() - start < limit, "timeout"
        time.sleep(0.015)


def create(name, folder=False):
    with patch("workspace.simpledialog.askstring", return_value=name):
        ws.create(folder=folder)
    wait()


def failed(*args, **kw):
    raise AssertionError(str(args))


with (
    tempfile.TemporaryDirectory() as d,
    patch.dict(os.environ, LOCALAPPDATA=d),
    patch("tkinter.messagebox.showerror", side_effect=failed),
):
    folder = Path(d) / "Learning"
    folder.mkdir()
    md = folder / "Lesson.md"
    md.write_text(
        "# A lesson\n\n## Second\n\n- [ ] Task\n\n~~~python\nprint(6 * 7)\n~~~\n\n![test](test.png)\n\n[Next](notes.md)\n",
        encoding="utf8",
    )
    Image.new("RGB", (20, 20), "red").save(folder / "test.png")
    assert list(blocks("1. One\n\n   more\n\n2. Two"))[-1][2][0][0].strip() == "2."
    app = runpy.run_path("viewer.pyw")
    root = app["TkinterDnD"].Tk()
    root.attributes("-alpha", 0)
    errors = []
    root.report_callback_exception = lambda *e: errors.append(e)
    v = app["Viewer"](root)
    ws = v.workspace
    r = v.reader
    v.browse(folder)
    v.show(md)
    wait(lambda: r.complete)
    assert len(r.images) == 1 and len(r.examples) == 1 and len(r.anchors) == 2
    r.toggle_outline()
    wait()
    assert r.nav.winfo_ismapped()
    r.toggle_outline()
    ws.split()
    wait()
    assert ws.pin.winfo_ismapped()
    mixed = folder / "last.md"
    mixed.write_bytes(b"first\nsecond\r\n")
    v.show(mixed)
    assert v.editable
    v.code.insert("1.0", "new ")
    assert v.save() and mixed.read_bytes() == b"new first\nsecond\r\n"
    v.close_file()
    create("notes.md")
    assert v.editable and not r.active and not r.flow and r.path == folder / "notes.md"
    v.code.insert("1.0", "draft")
    v.code.edit_separator()
    first = v.code
    create("scratch", True)
    create("lesson.py")
    v.code.insert("1.0", "print(42)")
    wait()
    v.show(folder / "notes.md")
    wait()
    assert v.code == first and v.code.get("1.0", "end-1c") == "draft"
    v.history("undo")
    assert v.code.get("1.0", "end-1c") == ""
    v.history("redo")
    assert v.save()
    v.files.focus(str(folder / "lesson.py"))
    with patch("workspace.simpledialog.askstring", return_value="example.py"):
        ws.rename()
    wait()
    v.show(folder / "example.py")
    assert v.code.get("1.0", "end-1c") == "print(42)"
    assert v.save()
    ws.split()
    v.code.insert("1.0", "# draft\n")
    v.show(md)
    with patch("tkinter.messagebox.askyesnocancel", return_value=None):
        v.quit_editor()
    assert v.path == folder / "example.py" and v.code.get("1.0", "1.end") == "# draft"
    v.code.delete("1.0", "2.0")
    v.show(md)
    if not r.active:
        r.toggle()
    wait(lambda: r.complete)
    r.review(next(iter(r.examples.values())))
    wait()
    dialog = next(
        x
        for x in root.winfo_children()
        if isinstance(x, tk.Toplevel) and x.title().startswith("Review Python")
    )
    assert not v.run_console.running()
    next(
        b
        for b in dialog.winfo_children()
        if isinstance(b, tk.Button) and b.cget("text") == "Run Python"
    ).invoke()
    wait(lambda: not v.run_console.running())
    output = v.run_console.output.get("1.0", "end")
    print(output)
    assert "42" in output and "code 0" in output
    print("PASS reader, outline, split, create, rename, drafts, undo, Python")
    remote = Path(d) / "remote.git"
    git(folder, "init", "-b", "main")
    git(folder, "init", "--bare", str(remote))
    assert entries(folder)[1] == "main"
    git(folder, "config", "user.name", "Test")
    git(folder, "config", "user.email", "test@example.invalid")
    git(folder, "remote", "add", "origin", str(remote))
    git(folder, "add", "--", "Lesson.md")
    git(folder, "commit", "-m", "Initial")
    git(folder, "push", "-u", "origin", "main")
    panel = GitPanel(root, folder)
    wait(lambda: not panel.busy)

    def select(group):
        idx = next(
            i for i, row in enumerate(panel.rows) if row[:2] == (group, "example.py")
        )
        panel.files.selection_clear(0, "end")
        panel.files.selection_set(idx)
        panel.select()
        wait(lambda: not panel.busy)
        assert "print(42)" in panel.diff.get("1.0", "end")

    select("Working")
    panel.change("Stage")
    wait(lambda: not panel.busy)
    select("Staged")
    panel.change("Unstage")
    wait(lambda: not panel.busy)
    select("Working")
    panel.change("Stage")
    wait(lambda: not panel.busy)
    with patch("git_panel.simpledialog.askstring", return_value="Add example"):
        panel.commit()
    wait(lambda: not panel.busy)
    assert "Add example" in git(folder, "log", "-1", "--oneline")
    with patch("git_panel.messagebox.askyesno", return_value=True):
        panel.push()
    wait(lambda: not panel.busy)
    assert git(folder, "rev-parse", "HEAD").strip() in git(
        folder, "ls-remote", "origin", "refs/heads/main"
    )
    assert "print(42)" in preview(
        folder, next(row for row in entries(folder)[2] if row[0] == "History")
    )
    panel.close()
    v.quit_editor()
    print("PASS working diff, stage, staged diff, unstage, commit, local push, history")
