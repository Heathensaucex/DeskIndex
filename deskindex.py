"""DeskIndex desktop search. All user data stays in the home directory."""
from contextlib import closing
import re
import sqlite3
import tkinter as tk
from pathlib import Path
from tkinter import messagebox, scrolledtext

from search import load_notes, search_notes

SAMPLES = """# Blue hour photography
Keywords: light, camera, guide
Pack a tripod and arrive before sunset. Take a test photo while the sky is still bright. Compare exposures as the light fades.

# Bicycle field guide
Keywords: cycling, repair
For a weekend trip, bring a pump, tire levers and a spare tube. Check your tire size before buying a replacement.

# Windowsill gardening
Keywords: plants, herbs
Rotate the pots each week for even growth. Label the basil and mint with the planting date.

# Mint lemonade
Keywords: recipe, ingredients
For two glasses, combine the juice of one lemon with two cups of cold water. Add fresh mint, ice and sugar to taste.
"""

BG, PANEL, TEXT, MINT = "#10141c", "#192231", "#edf2fa", "#80e1cf"


class DeskIndex:
    def __init__(self, root, folder):
        self.root, self.folder = root, folder
        root.title("DeskIndex")
        root.geometry("860x640")
        root.minsize(460, 360)
        root.configure(bg=BG, padx=18, pady=14)
        self.timer = None
        self.size = 12
        self.filter = "All"
        self.query = tk.StringVar()
        self.query.trace_add("write", self.delay)
        if not folder.exists():
            folder.mkdir(parents=True)
            (folder / "Fieldbook.md").write_text(SAMPLES, encoding="utf-8")
        with closing(sqlite3.connect(folder.parent / "library.sqlite")) as db, db:
            db.execute("CREATE TABLE IF NOT EXISTS saved(source, title, seen, star DEFAULT 0, PRIMARY KEY(source,title))")
        header = self.row()
        self.button(header, "Reload", self.reload, "right")
        self.button(header, "A+", lambda: self.zoom(1), "right")
        self.button(header, "A−", lambda: self.zoom(-1), "right")
        tk.Label(header, text="DeskIndex", font=("Segoe UI", 19, "bold"),
                 fg=TEXT, bg=BG).pack(side="left")
        entry = tk.Entry(root, textvariable=self.query, font=("Segoe UI", 14),
                         bg=PANEL, fg=TEXT, insertbackground=MINT, relief="flat")
        entry.pack(fill="x", ipady=9, pady=10)
        entry.focus_set()
        entry.bind("<Escape>", lambda e: self.query.set(""))
        root.bind("<Control-l>", lambda e: (entry.focus_set(), entry.select_range(0, "end")))
        nav = self.row()
        self.tabs = {}
        for name in ("All", "Favorites", "Recent"):
            self.tabs[name] = self.button(nav, name, lambda n=name: self.switch(n))
        self.status = tk.Label(root, bg=BG, fg=MINT, anchor="w", font=("Segoe UI", 10))
        self.status.pack(fill="x", pady=7)
        self.box = scrolledtext.ScrolledText(root, bg=PANEL, fg=TEXT, wrap="word",
                                             padx=18, pady=10, relief="flat", spacing2=4)
        self.box.pack(fill="both", expand=True)
        self.box.tag_configure("meta", foreground="#adc0db", spacing3=6)
        self.box.tag_configure("star", foreground=MINT)
        self.box.tag_configure("match", background="#254f50")
        self.box.tag_bind("star", "<Button-1>", self.star)
        self.box.bind("<Button-1>", self.read, add="+")
        self.zoom(0)
        self.reload()

    def row(self):
        frame = tk.Frame(self.root, bg=BG)
        frame.pack(fill="x")
        return frame

    def button(self, parent, text, action, side="left"):
        widget = tk.Button(parent, text=text, command=action, bg=PANEL, fg=TEXT,
                           activebackground=MINT, activeforeground=BG, relief="flat",
                           font=("Segoe UI", 10), padx=9, pady=5)
        widget.pack(side=side, padx=2)
        return widget

    def zoom(self, step):
        self.size = min(20, max(10, self.size + step))
        self.box.configure(font=("Segoe UI", self.size))
        self.box.tag_configure("title", font=("Segoe UI", self.size+2, "bold"), spacing1=12)

    def reload(self):
        self.records = load_notes(self.folder)
        self.render()

    def delay(self, *_):
        if self.timer:
            self.root.after_cancel(self.timer)
        self.timer = self.root.after(160, self.render)

    def switch(self, name):
        self.filter = name
        self.render()

    def key_at(self, event):
        line = int(self.box.index(f"@{event.x},{event.y}").split(".")[0])
        return next((key for start, end, key in self.ranges if start <= line < end), None)

    def save(self, key, toggle):
        if key:
            with closing(sqlite3.connect(self.folder.parent / "library.sqlite")) as db, db:
                db.execute("INSERT OR IGNORE INTO saved(source,title) VALUES(?,?)", key)
                if toggle:
                    db.execute("UPDATE saved SET star=1-star WHERE source=? AND title=?", key)
                else:
                    db.execute("UPDATE saved SET seen=julianday('now') WHERE source=? AND title=?", key)

    def star(self, event):
        self.save(self.key_at(event), True)
        self.render()
        return "break"

    def read(self, event):
        self.save(self.key_at(event), False)

    def render(self):
        query = self.query.get().strip()
        rows = search_notes(self.records, query, self.folder, max(1, len(self.records)))
        with closing(sqlite3.connect(self.folder.parent / "library.sqlite")) as db, db:
            saved = {(s, h): (seen or 0, star) for s, h, seen, star in db.execute("SELECT * FROM saved")}
        for name, tab in self.tabs.items():
            tab.configure(bg=MINT if name == self.filter else PANEL,
                          fg=BG if name == self.filter else TEXT)
        items = []
        for row in rows:
            key = row["source"], row["heading"]
            seen, star = saved.get(key, (0, 0))
            if self.filter == "Recent" and not seen or self.filter == "Favorites" and not star:
                continue
            items.append((seen, star, key, row["content"]))
        if self.filter == "Recent":
            items.sort(key=lambda item: -item[0])
        self.status.configure(text=f"{len(items)} sections   /   {self.filter}   ·   Click a star to save")
        box = self.box
        box.configure(state="normal")
        box.delete("1.0", "end")
        self.ranges = []
        for _, star, key, content in items[:60]:
            start = int(box.index("end-1c").split(".")[0])
            box.insert("end", "★  " if star else "☆  ", "star")
            box.insert("end", key[1]+"\n", "title")
            box.insert("end", key[0]+"\n", "meta")
            body = box.index("end-1c")
            box.insert("end", content+"\n\n")
            for term in re.findall(r"\w{3,}", query)[:3]:
                match = box.search(term, body, stopindex="end", nocase=True)
                if match:
                    box.tag_add("match", match, f"{match}+{len(term)}c")
            self.ranges.append((start, int(box.index("end-1c").split(".")[0]), key))
        if not items:
            box.insert("end", "No results in this view. Try All or shorten the search.")
        if len(items) > 60:
            box.insert("end", "Showing the first 60 results. Refine your query to see more.")
        box.configure(state="disabled")
        box.yview_moveto(0)


if __name__ == "__main__":
    window = tk.Tk()
    try:
        DeskIndex(window, Path.home() / ".deskindex" / "notes")
    except (OSError, sqlite3.Error) as error:
        messagebox.showerror("Could not open the local index", str(error))
        window.destroy()
    else:
        window.mainloop()
