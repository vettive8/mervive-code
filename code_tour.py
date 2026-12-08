import json
from pathlib import Path
import subprocess
import sys
from tkinter import filedialog, messagebox

SUFFIX = ".codetour.json"
SOURCE_SUFFIXES = {".cs", ".css", ".go", ".h", ".html", ".js", ".jsx", ".json", ".md",
                   ".ps1", ".py", ".pyw", ".rs", ".sh", ".sql", ".ts", ".tsx", ".txt", ".yaml", ".yml"}


def is_tour(path):
    return path.name.lower().endswith(SUFFIX)


def highlight_range(source, anchor):
    start = source.find(anchor)
    if start == -1 or source.find(anchor, start + 1) != -1:
        raise ValueError(f"Expected one match for {anchor!r}")
    first = source.count("\n", 0, start) + 1
    return first, first + anchor.count("\n")


def load_tour(path):
    path = path.resolve()
    data = json.loads(path.read_text(encoding="utf-8-sig"))
    title = data["title"]
    if not isinstance(title, str) or not title.strip() or data.get("version") != 1:
        raise ValueError("A tour needs a title and version 1.")
    steps = []
    for item in data["steps"]:
        file = (path.parent / item["file"]).resolve()
        anchor, text = item["anchor"], item["text"]
        seconds = item.get("seconds", 10)
        if (not file.is_relative_to(path.parent) or is_tour(file)
                or file.suffix.lower() not in SOURCE_SUFFIXES or not file.is_file()):
            raise ValueError(f"Expected a source file inside the tour folder: {item['file']}")
        if (not isinstance(anchor, str) or not anchor.strip() or not isinstance(text, str)
                or not text.strip() or type(seconds) is not int or not 1 <= seconds <= 120):
            raise ValueError("Each step needs an anchor, a caption, and 1 to 120 seconds.")
        highlight_range(file.read_text(encoding="utf-8-sig"), anchor)
        steps.append((file, anchor, text, seconds))
    if not steps:
        raise ValueError("A tour needs at least one step.")
    return title, steps


def open_tour(root, path=None):
    if path is None:
        path = filedialog.askopenfilename(parent=root, title="Open code tour",
                                         filetypes=[("Code tours", "*" + SUFFIX)])
    if not path:
        return
    player = Path(__file__).with_name("tour_player.pyw")
    try:
        subprocess.Popen([sys.executable, str(player), str(path)],
                         creationflags=subprocess.CREATE_NO_WINDOW)
    except OSError as error:
        messagebox.showerror("Open code tour", str(error), parent=root)
