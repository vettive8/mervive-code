"""Mervive Code search dialog for a locally indexed knowledge folder."""
import tkinter as tk
from tkinter import ttk
from pathlib import Path
from queue import Queue, Empty
import threading
from knowledge_search import evidence

def show(editor):
    root=editor.root
    win=getattr(editor,'knowledge_window',None)
    if win and win.winfo_exists():
        win.lift()
        return win
    folder=editor.folder.resolve()
    win=editor.knowledge_window=tk.Toplevel(root)
    win.title('Knowledge search  ·  '+folder.name)
    bg='#191a1c'
    win.configure(bg=bg,padx=20,pady=16)
    win.geometry('850x610')
    win.minsize(580,440)
    win.transient(root)
    win.bind('<Escape>',lambda e:win.destroy())
    def label(text):
        x=tk.Label(win,bg=bg,fg='#dccabf',font=('Segoe UI',10),text=text,anchor='w')
        x.pack(fill='x',pady=6)
        return x
    label('Search passages     /     '+folder.name)
    entry=tk.Entry(win,bg='#292b2e',fg='white',insertbackground='white',relief='flat',font=('Segoe UI',14))
    entry.pack(fill='x',ipady=8)
    status=label('Press Enter to search. Use quotes for a phrase.')
    results=tk.Listbox(win,bg='#202123',fg='#eee',selectbackground='#804329',relief='flat',
                       font=('Segoe UI',11),exportselection=False,activestyle='none',height=9)
    results.pack(fill='both',expand=True)
    location=label('Select a result to read its source.')
    body=tk.Text(win,height=9,bg='#121315',fg='#e8e8e8',wrap='word',font=('Segoe UI',11),relief='flat',padx=12,pady=10)
    body.pack(fill='both',expand=True)
    hits=[]
    def selected():
        ix=results.curselection()
        return hits[ix[0]] if ix else None
    def preview(event=None):
        row=selected()
        body.configure(state='normal')
        body.delete('1.0','end')
        if row:body.insert('1.0',row['body'])
        body.configure(state='disabled')
        location.config(text=(row['source']+'   ·   '+row['locator']) if row else '')
    def jump(event=None):
        row=selected()
        if not row:return
        path=(folder/'Lessons'/(row['lesson']+'.md')).resolve()
        if not path.is_relative_to(folder) or editor.folder.resolve()!=folder or not path.is_file():
            status.config(text='Lesson page unavailable. Reopen search from the original folder.')
            return
        win.destroy()
        editor.reveal_document(path)
    ttk.Button(win,text='Open lesson',command=jump).pack(anchor='e',pady=(12,0))
    def search(event=None):
        text=entry.get().strip()
        if not text:return
        results.delete(0,'end');hits.clear();preview()
        entry.config(state='disabled')
        status.config(text='Searching local passages…')
        q=Queue()
        def worker():
            try:q.put(evidence(folder,text,limit=35))
            except Exception as exc:q.put(str(exc))
        def finish():
            try:value=q.get_nowait()
            except Empty:
                win.after(60,finish)
                return
            entry.config(state='normal')
            entry.focus_set()
            if isinstance(value,str):
                status.config(text=value)
                return
            hits.extend(value)
            for hit in hits:
                results.insert('end',hit['lesson']+'    '+hit['title'][:60]+'    /    '+hit['locator'])
            status.config(text=f'{len(hits)} passages shown' if hits else 'No matching evidence in this library.')
            if hits:
                results.selection_set(0)
                preview()
        threading.Thread(target=worker,daemon=True).start()
        win.after(60,finish)
    entry.bind('<Return>',search)
    results.bind('<<ListboxSelect>>',preview)
    results.bind('<Double-Button-1>',jump)
    results.bind('<Return>',jump)
    win.after(80,entry.focus_set)
    return win
