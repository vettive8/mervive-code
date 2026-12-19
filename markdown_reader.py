"""Offline Markdown view. The editor remains the only writable document."""
from desktop_style import CHROME, HOVER, INK, MUTED
import bisect
import json
import re
import tkinter as tk
from mervive_scrollbar import MerviveScrollbar, ReadingPosition
import webbrowser
from urllib.parse import unquote, urlsplit
from tkinter import messagebox
from PIL import Image, ImageTk
from pygments import lex
from pygments.lexers import get_lexer_by_name
from pygments.token import Keyword, String, Comment, Number
from pygments.util import ClassNotFound
import run_config
from concurrent.futures import ThreadPoolExecutor
from markdown_it import MarkdownIt

THEMES = {
    "Night": ("#191919", "#e5e5e5", "#fafafa", "#80cdba", "#252c34"),
    "Paper": ("#fafafa", "#31363e", "#161c23", "#096956", "#e7edf1"),
    "Sepia": ("#f6efdf", "#494033", "#292117", "#8b5021", "#e9dec8"),
}
TASK = re.compile(r"^(\s*(?:[-*+]|\d+[.)])\s+\[)([ xX])\](?:\s|$)")


def slug(title):
    return re.sub(r"[^\w -]", "", title.strip().lower()).replace(" ", "-")


def code_spans(text, language):
    try:
        lexer = get_lexer_by_name(language, stripnl=False, ensurenl=False)
    except ClassNotFound:
        return [(text, ())]
    colors = [(Keyword, "keyword"), (String, "literal"), (Comment, "comment"), (Number, "number")]
    return [(value, tuple(tag for family,tag in colors if kind in family))
            for kind,value in lex(text,lexer)]


def blocks(source):
    """Yield source line, style, text spans, and optional checkbox column."""
    lines = source.split("\n")
    stack = []
    marker = None
    quote = 0
    kind = "p"
    tokens = MarkdownIt("commonmark").enable(["table", "strikethrough"]).parse(source)
    for t in tokens:
        typ = t.type
        if typ in ("bullet_list_open", "ordered_list_open"):
            stack.append(t.attrGet("start") if t.attrGet("start") is not None else (1 if typ == "ordered_list_open" else None))
        elif typ == "list_item_open":
            marker = "•" if stack[-1] is None else str(stack[-1]) + "."
            if stack[-1] is not None:
                stack[-1] += 1
        elif typ == "list_item_close":
            marker = None
        elif typ in ("bullet_list_close", "ordered_list_close"):
            stack.pop()
        elif typ == "blockquote_open":
            quote += 1
        elif typ == "blockquote_close":
            quote -= 1
        elif typ in ("heading_open", "paragraph_open"):
            kind = t.tag
        elif typ == "table_open":
            table = []
        elif typ == "table_close":
            widths = [max(len(cell) for cell in col) for col in zip(*(cells for _,cells in table))]
            for i,(line,cells) in enumerate(table):
                values = "  │  ".join(cell.ljust(width) for cell,width in zip(cells,widths))
                yield line, "table", [(values, ("table_head",) if not i else ())], None
        elif typ == "tr_open":
            row = []
            row_line = t.map[0] + 1
        elif typ in ("th_open", "td_open"):
            kind = t.tag
        elif typ == "tr_close":
            table.append((row_line,row))
        elif typ in ("fence", "code_block", "html_block", "hr"):
            text = "─" * 24 if typ == "hr" else t.content.rstrip("\n")
            marker = None
            language = (t.info.strip().split() or [""])[0].lower() if typ == "fence" else ""
            if language in ("python","py","python3"):
                yield t.map[0]+1, "run", [("▷  Review & run Python", ("executable",))], None
            yield t.map[0]+1, "code", code_spans(text, language) if language else [(text, ())], None
        elif typ == "inline":
            line = t.map[0] + 1
            spans = []
            tags = []
            column = None
            if stack and kind not in ("th", "td"):
                kind = "list" + str(min(len(stack), 6))
                match = TASK.match(lines[line-1])
                if marker and match and t.content.startswith("["):
                    column = match.end(1)
                    kind = "task"
                    spans.append(("☐  " if match[2] == " " else "☑  ", ("box",)))
                elif marker:
                    spans.append((marker + "  ", ("accent",)))
                marker = None
            elif quote:
                kind = "quote"
            skip = column is not None
            for c in t.children:
                if c.type.endswith("_open"):
                    tags.append("url:" + c.attrGet("href") if c.type == "link_open" else c.tag)
                elif c.type.endswith("_close"):
                    tags.pop()
                else:
                    value = {"softbreak": " ", "hardbreak": "\n", "image": f"[Image: {c.content}]"}.get(c.type, c.content)
                    if c.type == "image":
                        spans.append((value, ("image:" + c.attrGet("src"),)))
                        continue
                    if skip:
                        value = value[3:].lstrip()
                        skip = False
                    spans.append((value, tuple(tags) + (("mono",) if c.type == "code_inline" else ())))
            if kind in ("th", "td"):
                row.append("".join(value for value,_ in spans))
            else:
                yield line, kind, spans, column


class Reader:
    def __init__(self, editor, tabs, settings):
        self.editor = editor
        self.settings = settings
        self.pool = ThreadPoolExecutor(max_workers=1)
        self.job = None
        self.active = False
        self.path = None
        self.flow = False
        self.complete = False
        self.outline_open = False
        self.flash_timer = None
        self.tabs = tabs
        # The same widgets can cover either the editor body or the whole window.
        self.frame = tk.Frame(editor.root)
        self.bar = tk.Frame(editor.root, bg=CHROME)
        self.text = w = tk.Text(self.frame, wrap="word", borderwidth=0, highlightthickness=0,
                                cursor="xterm", state="disabled", pady=18, selectbackground="#305f80")
        self.scroll = MerviveScrollbar(self.frame, surface=THEMES["Night"][0], command=w.yview)
        self.scroll.pack(side="right", fill="y")
        w.pack(fill="both", expand=True)
        self.toast = tk.Label(self.frame, bg="#303030", fg="#ededed", padx=14, pady=7)
        self.outline = tk.Menu(self.bar, tearoff=False)
        self.nav = tk.Frame(self.frame,bg="#202124")
        tk.Button(self.nav, text="Outline                       ×", anchor="w", padx=12,
                  bg="#202124",fg="white",bd=0,pady=10,command=self.toggle_outline).pack(fill="x")
        self.headings = tk.Listbox(self.nav, width=28, font=("Segoe UI",-14), bd=0,highlightthickness=0,
                                  bg="#202124",fg="#d2d6dc",selectbackground="#345268",activestyle="none",
                                  exportselection=False)
        nav_scroll=MerviveScrollbar(self.nav,surface="#202124",command=self.headings.yview)
        nav_scroll.pack(side="right",fill="y")
        self.headings.configure(yscrollcommand=nav_scroll.set)
        self.headings.pack(fill="both",expand=True)
        self.headings.bind("<<ListboxSelect>>",self.jump)
        self.progress = tk.Label(self.bar, bg=CHROME, fg=MUTED, width=5)
        self.progress.pack(side="left")

        def scrolled(first, last):
            self.scroll.set(first, last)
            if self.active and getattr(self,"anchors",None) and self.outline_open:
                top = int(w.index("@0,0").split(".")[0])
                n = max(0,bisect.bisect_right(self.anchors,top)-1)
                if self.headings.curselection()!=(n,):
                    self.headings.selection_clear(0,"end")
                    self.headings.selection_set(n)
                    self.headings.see(n)
            self.progress.config(text=f"{round(100*float(last))}%")

        w.config(yscrollcommand=scrolled)
        self.position_bar = ReadingPosition(w, THEMES["Night"][0], lambda: self.size * 48)
        self.frame.bind("<Motion>", self.reveal_controls)
        self.frame.bind("<Configure>", lambda e: self.position_bar.layout() if self.flow else None)
        w.bind("<Button-1>", self.click)
        for tag in ("box", "link","executable"):
            w.tag_bind(tag, "<Enter>", lambda e: w.config(cursor="hand2"))
            w.tag_bind(tag, "<Leave>", lambda e: w.config(cursor="xterm"))
        self.theme, self.size, self.positions = "Night", 18, {}
        try:
            prefs = json.loads(settings.read_text(encoding="utf8"))
            self.outline_open = isinstance(prefs,dict) and prefs.get("outline") is True
            if prefs["theme"] in THEMES and 14 <= int(prefs["size"]) <= 30 and isinstance(prefs["positions"], dict):
                self.theme, self.size, self.positions = prefs["theme"], int(prefs["size"]), prefs["positions"]
        except (OSError, ValueError, TypeError, KeyError):
            pass
        self.controls = []
        for title, action in [("Outline", self.toggle_outline), ("A−", lambda: self.style(-2)),
                              ("A+", lambda: self.style(2)), (self.theme, self.cycle), ("Source", self.toggle)]:
            b = tk.Button(self.bar, text=title, command=action, relief="flat", bd=0, padx=10,
                          bg=CHROME, fg=INK, activebackground=HOVER,
                          activeforeground="white", cursor="hand2", font=("Segoe UI", -14))
            b.pack(side="left", fill="y")
            self.controls.append(b)
        self.flow_button = tk.Button(self.bar, text="Flow   F11", command=self.toggle_flow,
                                     bd=0, padx=12, bg=CHROME, fg=INK,
                                     activebackground=HOVER, activeforeground="white",
                                     cursor="hand2", font=("Segoe UI", -14))
        self.flow_button.pack(side="left", fill="y")
        editor.root.bind("<F11>", self.toggle_flow)
        editor.root.bind("<Escape>", self.escape, add="+")
        w.bind("<Motion>", self.reveal_controls)
        w.bind("<Control-MouseWheel>", self.zoom)
        editor.root.bind("<Control-Shift-M>", lambda e: self.toggle())
        self.style(0)

    def flash(self, message):
        if self.flash_timer:
            self.frame.after_cancel(self.flash_timer)
        self.toast.config(text=message)
        self.toast.place(relx=.5, rely=1, y=-22, anchor="s")
        self.toast.lift()
        self.flash_timer = self.frame.after(1800, self.toast.place_forget)

    def zoom(self, event):
        if event.delta:
            self.style(2 if event.delta > 0 else -2)
        return "break"

    def escape(self, event):
        if self.editor.findbar.winfo_manager():
            self.editor.close_find()
        elif self.flow:
            self.set_flow(False)

    def toggle_flow(self, event=None):
        if self.path:
            if not self.active:
                self.toggle()
            self.set_flow(not self.flow)
        return "break"

    def set_flow(self, enabled):
        if self.flow == enabled or not self.active:
            return
        root = self.editor.root
        self.editor.close_find()
        # Do not force a full paint at WM_SIZE while panels still have their
        # previous geometry. Finish layout before refreshing the child windows.
        root.changing_flow = True
        try:
            self._layout_flow(enabled)
            root.update_idletasks()
        finally:
            root.changing_flow = False
            self.editor.caption.redraw()

    def _layout_flow(self, enabled):
        root = self.editor.root
        self.editor.caption.fullscreen(enabled)
        self.flow = enabled
        if enabled:
            self.nav.pack_forget()
            self.position_bar.pack_forget()
            self.bar.pack_forget()
            self.flow_button.config(text="Exit   Esc")
            self.scroll.pack_forget()
            self.frame.place(in_=root, x=0, y=0, relwidth=1, relheight=1)
        else:
            self.position_bar.place_forget()
            self.position_bar.pack(side="bottom", fill="x", before=self.text)
            self.sync_outline()
            self.toast.place_forget()
            self.bar.place_forget()
            self.bar.pack(in_=self.tabs, side="right", fill="y", before=self.editor.workspace.strip)
            self.flow_button.config(text="Flow   F11")
            self.scroll.place_forget()
            self.scroll.pack(before=self.text, side="right", fill="y")
            self.frame.place(in_=self.editor.body, x=0, y=0, relwidth=1, relheight=1)
        self.editor.header.reader_layout()
        self.frame.lift()
        self.text.focus_set()

    def reveal_controls(self, event):
        if not self.flow or event.state & 0x100:
            return
        x = event.x_root - self.frame.winfo_rootx()
        if event.y <= 8 and not self.editor.findbar.winfo_manager():
            self.bar.place(relx=.5, y=0, anchor="n", height=38)
            self.bar.lift()
        elif event.y > 48:
            self.bar.place_forget()
        if event.y >= self.frame.winfo_height() - 24:
            self.position_bar.place(x=0, rely=1, anchor="sw", relwidth=1)
            self.position_bar.lift()
        else:
            self.position_bar.place_forget()
        if x >= self.frame.winfo_width() - 24:
            self.scroll.place(relx=1, anchor="ne", relheight=1)
            self.scroll.lift()
        else:
            self.scroll.place_forget()

    def cycle(self):
        names = list(THEMES)
        self.theme = names[(names.index(self.theme)+1) % len(names)]
        self.style(0)

    def style(self, delta):
        w = self.text
        bg, fg, title, accent, panel = THEMES[self.theme]
        self.controls[-2].config(text=self.theme)
        self.size = s = max(14, min(30, self.size+delta))
        self.scroll.set_surface(bg)
        self.frame.config(bg=bg)
        self.position_bar.set_surface(bg)
        w.config(bg=bg, fg=fg, font=("Segoe UI", -s), spacing2=4, spacing3=6)
        for i, extra in enumerate([16, 10, 6, 4, 2, 0], 1):
            w.tag_configure(f"h{i}", font=("Segoe UI", -s-extra, "bold"), foreground=title,
                            spacing1=20, spacing3=10)
        for i in range(1, 7):
            w.tag_configure(f"list{i}", lmargin1=20*(i-1), lmargin2=20*i)
        w.tag_configure("p", spacing3=10)
        w.tag_configure("task", font=("Segoe UI Semibold", -s-1), spacing1=15, spacing3=8, foreground=title)
        w.tag_configure("strong", font=("Segoe UI", -s, "bold"))
        w.tag_configure("em", font=("Segoe UI", -s, "italic"))
        w.tag_configure("s", overstrike=True)
        w.tag_configure("quote", foreground=accent, lmargin1=22, lmargin2=22)
        for tag in ("code", "mono", "table"):
            w.tag_configure(tag, font=("Consolas", -s+1), background=panel)
        w.tag_configure("accent", foreground=fg)
        w.tag_configure("box", foreground=fg, font=("Segoe UI Symbol", -s-1))
        w.tag_configure("link", foreground=accent, underline=True)
        w.tag_configure("match", background="#936323", foreground="white")
        dark=self.theme=="Night"
        for tag,color in {"keyword":"#c59cff" if dark else "#633ba2","literal":"#eab088" if dark else "#944c1e",
                          "comment":"#99a5b1" if dark else "#56616a","number":accent,"table_head":title}.items():
            w.tag_configure(tag,foreground=color)
        w.tag_configure("table_head", font=("Consolas",-s+1,"bold"))
        w.tag_configure("executable",foreground=accent,spacing1=14,spacing3=6,font=("Segoe UI Semibold",-s+2))
        w.tag_raise("sel")
        if w.winfo_width() > 1:
            self.position_bar.layout()

    def sync_outline(self):
        if self.outline_open and self.anchors and not self.flow:
            self.nav.pack(side="left",fill="y",before=self.position_bar)
        else:
            self.nav.pack_forget()

    def toggle_outline(self):
        if not self.active:
            return
        if self.flow:
            button=self.controls[0]
            self.outline.tk_popup(button.winfo_rootx(),button.winfo_rooty()+button.winfo_height())
        else:
            self.outline_open = not self.outline_open
            self.sync_outline()

    def jump(self,event):
        selected=self.headings.curselection()
        if selected:
            self.text.yview(f"{self.anchors[selected[0]]}.0")

    def local(self,url):
        parsed=urlsplit(url)
        if parsed.scheme or parsed.netloc or not parsed.path:
            return None
        path=(self.path.parent / unquote(parsed.path)).resolve()
        return path if path.is_relative_to(self.editor.folder.resolve()) and path.is_file() else None

    def review(self,source):
        editor=self.editor
        cwd=self.path.parent
        dialog=tk.Toplevel(editor.root)
        dialog.title("Review Python   /   "+self.path.name)
        dialog.configure(bg="#191919")
        dialog.transient(editor.root)
        tk.Label(dialog,text=f"Runs locally in {cwd} with access to your files. Only run code you trust.",
                 fg="#efca90",bg="#191919",pady=12).pack()
        draft=tk.Text(dialog,width=76,height=18,bg="#232323",fg="#ededed",insertbackground="white",
                      bd=0,padx=12,pady=10,font=("Consolas",-16),undo=True)
        draft.pack(fill="both",expand=True)
        draft.insert("1.0",source)
        def run():
            code=draft.get("1.0","end-1c")
            if editor.run_console.running() or len(code.encode("utf8"))>12000:
                messagebox.showwarning("Run","Stop the current run first. Examples are limited to 12 KB.",parent=dialog)
                return
            dialog.destroy()
            editor.launch_run(run_config.Command([str(run_config.python_program()),"-I","-c",code],cwd,None),
                              "Markdown · Python")
        tk.Button(dialog,text="Run Python",command=run,bg="#78dfc4",fg="#08261e",bd=0,padx=16,pady=6).pack(side="right",padx=10,pady=9)
        tk.Button(dialog,text="Cancel",command=dialog.destroy,bg="#191919",fg="white",bd=0).pack(side="right")
        dialog.bind("<Escape>",lambda e:dialog.destroy())
        dialog.grab_set()
        draft.focus_set()

    def position(self):
        if not self.lines or self.target > 1:
            return self.target
        top = int(self.text.index("@0,0").split(".")[0])
        return self.lines[max(0, bisect.bisect_right(self.rows, top)-1)]

    def remember(self):
        if not self.path:
            return
        if self.active:
            self.positions[str(self.path)] = self.position()
        try:
            self.settings.parent.mkdir(exist_ok=True, parents=True)
            data = dict(theme=self.theme, size=self.size, outline=self.outline_open, positions=dict(list(self.positions.items())[-200:]))
            self.settings.write_text(json.dumps(data), encoding="utf8")
        except OSError:
            pass

    def hide(self):
        self.set_flow(False)
        self.remember()
        if self.job:
            self.job.cancel()
            self.job = None
        self.frame.place_forget()
        self.bar.pack_forget()
        self.path = None
        self.active = False

    def open(self, path, focus, source=False):
        if path.suffix.lower() not in (".md", ".markdown") or self.editor.tour_window:
            return
        self.path = path
        self.editor.header.reader_layout()
        # A new empty file should accept typing immediately, even from Explorer.
        if source or (self.editor.editable and self.editor.code.compare("end-1c", "==", "1.0")):
            self.controls[-1].config(text="Reader")
            return
        target = self.positions.get(str(path), 1)
        self.read(target if isinstance(target, int) else 1, focus)

    def toggle(self):
        if not self.path:
            return
        if not self.active:
            self.read(int(self.editor.code.index("@0,0").split(".")[0]))
            return
        self.set_flow(False)
        line = self.position()
        self.remember()
        self.active = False
        self.frame.place_forget()
        self.controls[-1].config(text="Reader")
        self.editor.code.yview(f"{line}.0")
        self.editor.code.mark_set("insert", f"{line}.0")
        self.editor.code.focus_set()
        self.editor.start = "1.0"

    def read(self, target, focus=True):
        self.target = target
        self.active = True
        self.controls[-1].config(text="Source")
        self.editor.start = "1.0"
        self.frame.place(in_=self.editor.body, x=0, y=0, relwidth=1, relheight=1)
        self.frame.lift()
        w = self.text
        if focus:
            w.focus_set()
        self.pending_search=False
        self.complete=False
        self.anchors,self.links,self.examples,self.images=[],{},{},[]
        self.headings.delete(0,"end")
        self.sync_outline()
        self.lines, self.rows, self.tasks = [], [], {}
        self.outline.delete(0, "end")
        w.config(state="normal")
        w.delete("1.0", "end")
        w.insert("end", "Opening document…")
        w.config(state="disabled")
        source = self.editor.code.get("1.0", "end-1c")
        self.job = job = self.pool.submit(lambda: list(blocks(source)))

        def poll():
            if self.job is not job or not self.active:
                return
            if not job.done():
                w.after(25, poll)
                return
            try:
                result = job.result()
            except Exception as error:
                self.toggle()
                self.editor.refresh_feedback(f"Markdown preview failed: {error}")
                return
            w.config(state="normal")
            w.delete("1.0", "end")
            w.config(state="disabled")
            self.append(job, result, 0)
        poll()

    def append(self, job, result, offset):
        if self.job is not job or not self.active:
            return
        w = self.text
        w.config(state="normal")
        for i,(line, kind, spans, column) in enumerate(result[offset:offset+100],offset):
            index = w.index("end-1c")
            row = int(index.split(".")[0])
            self.rows.append(row)
            self.lines.append(line)
            if column is not None:
                self.tasks[row] = (line, column)
            if kind=="run":
                self.examples[row]="".join(value for value,_ in result[i+1][2])
            if kind.startswith("h"):
                title = "".join(value for value, _ in spans)
                self.anchors.append(row)
                self.headings.insert("end","  "*int(kind[1])+re.sub(r"^Module (\d+): ", r"\1  ",title))
                self.links.setdefault(slug(title),index)
                self.outline.add_command(label="    "*(int(kind[1])-1)+title[:76],
                                         command=lambda i=index: w.yview(i))
            args = []
            for value, tags in spans:
                if tags and tags[0].startswith("image:"):
                    try:
                        path=self.local(tags[0][6:])
                        if path and path.suffix.lower() in (".png",".jpg",".jpeg",".webp",".gif") and len(self.images)<24:
                            with Image.open(path) as img:
                                if img.width*img.height<16000000:
                                    img.thumbnail((560,320))
                                    photo=ImageTk.PhotoImage(img, master=w)
                                    self.images.append(photo)
                                    if args:
                                        w.insert("end",*args)
                                        args=[]
                                    w.image_create("end",image=photo)
                                    continue
                    except (ValueError,OSError,Image.DecompressionBombError):
                        pass
                if any(tag.startswith("url:") for tag in tags):
                    tags += ("link",)
                args.extend((value, (kind, *tags)))
            w.insert("end", *args, "\n", (kind,))
        w.config(state="disabled")
        if self.target > 1 and self.lines and (self.lines[-1] >= self.target or offset+100 >= len(result)):
            row = self.rows[max(0, bisect.bisect_right(self.lines, self.target)-1)]
            w.yview(f"{row}.0")
            self.target = 1
        if offset+100 < len(result):
            w.after(1, self.append, job, result, offset+100)
        else:
            self.complete=True
            self.sync_outline()
            if self.pending_search:
                self.editor.find()
            self.controls[0].config(state="normal" if self.anchors or self.outline_open else "disabled")

    def click(self, event):
        w = self.text
        index = w.index(f"@{event.x},{event.y}")
        tags = w.tag_names(index)
        if "executable" in tags:
            self.review(self.examples[int(index.split(".")[0])])
            return "break"
        for tag in tags:
            if tag.startswith(("url:https://", "url:http://")):
                webbrowser.open(tag[4:])
                return "break"
            if tag.startswith("url:"):
                url=tag[4:]
                if url.startswith("#") and unquote(url[1:]) in self.links:
                    w.yview(self.links[unquote(url[1:])])
                else:
                    try:
                        path=self.local(url)
                        if path and path.suffix.lower() not in (".mp3",".wav",".mp4",".exe",".bat",".cmd") and not path.name.lower().endswith(".codetour.json"):
                            self.editor.reveal_document(path)
                        else:
                            self.flash("Link unavailable in this project")
                    except (ValueError,OSError):
                        self.flash("Cannot open link")
                return "break"
        row = int(index.split(".")[0])
        if "box" not in tags or row not in self.tasks or not self.editor.editable:
            return
        line, column = self.tasks[row]
        code = self.editor.code
        pos = f"{line}.{column}"
        checked = code.get(pos) == " "
        code.edit_separator()
        code.replace(pos, pos+"+1c", "x" if checked else " ")
        code.edit_separator()
        w.config(state="normal")
        w.replace(f"{row}.0", f"{row}.1", "☑" if checked else "☐", ("task", "box"))
        w.config(state="disabled")
        self.editor.refresh_feedback("Lesson updated · Ctrl+S to save")
        return "break"

