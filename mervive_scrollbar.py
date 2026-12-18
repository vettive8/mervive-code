"""Mervive desktop scrollbar. Mirrors Party Studio's fine-pointer CSS."""
import ctypes
import sys
from tkinter import ttk

from PIL import Image, ImageColor, ImageDraw, ImageTk


class MerviveScrollbar(ttk.Scrollbar):
    """Use ttk's native bindings and geometry with a rounded, inset thumb."""

    def __init__(self, parent, *, surface, orient="vertical", **options):
        super().__init__(parent, orient=orient, **options)
        self.set_surface(surface)

    def set_surface(self, surface):
        if sys.platform == "win32":
            # SPI_GETHIGHCONTRAST returns two DWORDs and a pointer.
            info = (ctypes.c_uint32 * (2 + ctypes.sizeof(ctypes.c_void_p)//4))()
            info[0] = ctypes.sizeof(info)
            if ctypes.windll.user32.SystemParametersInfoW(0x42, info[0], info, 0) and info[1] & 1:
                self.configure(style="")
                return
        rgb = ImageColor.getrgb(surface)
        muted = (161, 166, 174) if sum(rgb) < 384 else (94, 101, 112)
        vertical = str(self.cget("orient")) == "vertical"
        axis = "Vertical" if vertical else "Horizontal"
        key = f"Mervive{surface[1:]}.{axis}"
        style = ttk.Style(self)
        name = key + ".TScrollbar"
        root = self.winfo_toplevel()
        # Keep images alive for the lifetime of this Tcl interpreter.
        while root.master is not None:
            root = root.master
        images = root.__dict__.setdefault("_mervive_scroll_images", {})
        if key not in images:
            def tile(width, opacity):
                color = tuple(round(a + (b-a)*opacity) for a, b in zip(rgb, muted))
                image = Image.new("RGB", (40, 128), rgb)
                if width:
                    pad = (10-width)*2
                    ImageDraw.Draw(image).rounded_rectangle(
                        (pad, pad, 39-pad, 127-pad), width*2, fill=color)
                image = image.resize((10, 32), Image.Resampling.LANCZOS)
                if not vertical:
                    image = image.transpose(Image.Transpose.TRANSPOSE)
                return ImageTk.PhotoImage(image, master=root)

            track, idle, active = tile(0, 0), tile(4, .28), tile(6, .68)
            images[key] = track, idle, active
            style.element_create(key+".trough", "image", track, sticky="nswe")
            style.element_create(key+".thumb", "image", idle, ("disabled", track),
                                 ("pressed", active), ("active", active),
                                 border=(0, 7) if vertical else (7, 0), sticky="nswe")
            style.layout(name, [(key+".trough", {"sticky": "nswe", "children": [
                (key+".thumb", {"sticky": "nswe"})]})])
        self.configure(style=name)

    def set(self, first, last):
        super().set(first, last)
        self.state(["disabled"] if float(first) <= 0 and float(last) >= 1 else ["!disabled"])
