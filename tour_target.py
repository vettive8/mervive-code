import json
from pathlib import Path
from queue import Empty, SimpleQueue
import sys
from threading import Thread

from code_tour import SOURCE_SUFFIXES, highlight_range, is_tour

TAG = "code-tour-highlight"


def attach(viewer, folder):
    """Run only in an editor opened by Tour Player over private process pipes."""
    code = viewer.code
    code.tag_configure(TAG, background="#514519")
    requests = SimpleQueue()

    def read_requests():
        try:
            for line in sys.stdin.buffer:
                requests.put(line)
        finally:
            requests.put(None)

    def poll():
        try:
            line = requests.get_nowait()
        except Empty:
            viewer.root.after(40, poll)
            return
        if line is None:
            code.tag_remove(TAG, "1.0", "end")
            return
        try:
            command = json.loads(line)
            if command["action"] != "show":
                raise ValueError("Unknown tour command.")
            file = (folder / command["file"]).resolve()
            if (not file.is_relative_to(folder) or file.suffix.lower() not in SOURCE_SUFFIXES
                    or is_tour(file) or not file.is_file()):
                raise ValueError("The tour source must be a text file inside its folder.")
            if viewer.editable and code.get("1.0", "end-1c") != viewer.original:
                raise ValueError("Save your changes in Mervive Code, then resume the tour.")
            viewer.show(file, focus_editor=False)
            if viewer.path != file:
                raise ValueError("Mervive Code did not open the requested file.")
            first, last = highlight_range(code.get("1.0", "end-1c"), command["anchor"])
            code.tag_remove(TAG, "1.0", "end")
            code.tag_add(TAG, f"{first}.0", f"{last + 1}.0")
            code.yview(f"{max(1, first - 3)}.0")
            code.xview_moveto(0)
            response = {"lines": [first, last]}
        except (OSError, ValueError, KeyError, TypeError) as error:
            response = {"error": str(error)}
        try:
            sys.stdout.buffer.write((json.dumps(response) + "\n").encode())
            sys.stdout.buffer.flush()
        except OSError:
            code.tag_remove(TAG, "1.0", "end")
            return
        viewer.root.after(40, poll)

    Thread(target=read_requests, daemon=True).start()
    viewer.root.after(0, poll)

