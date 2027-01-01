import re
import threading

import tkinter as tk
from tkinter import filedialog, messagebox, simpledialog, ttk

from . import ai, db, theme
from .keys import capture_hotkey
from .notify import toast
from .reload import signal_daemons


class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("calculi")
        self.geometry("960x780")
        theme.apply(self)

        self.profile_var = tk.StringVar()
        self.always_on_var = tk.BooleanVar()
        self.instant_type_var = tk.BooleanVar()

        # --- header ---
        header = ttk.Frame(self)
        header.pack(fill="x", padx=18, pady=(16, 2))
        ttk.Label(header, text="calculi", style="Title.TLabel").pack(side="left")
        ttk.Label(header, text="global math-symbol hotkeys",
                  style="Muted.TLabel").pack(side="left", padx=(12, 0), pady=(5, 0))
        ttk.Checkbutton(header, text="always-on",
                        variable=self.always_on_var,
                        command=self._toggle_always_on).pack(side="right")
        ttk.Checkbutton(header, text="instant type",
                        variable=self.instant_type_var,
                        command=self._toggle_instant_type).pack(side="right", padx=(0, 10))

        # --- profile bar ---
        prof = ttk.Labelframe(self, text="profile", padding=(12, 8))
        prof.pack(fill="x", padx=18, pady=(10, 0))
        ttk.Label(prof, text="active", style="Muted.TLabel").pack(side="left")
        self.profile_box = ttk.Combobox(prof, textvariable=self.profile_var,
                                        state="readonly", width=22)
        self.profile_box.pack(side="left", padx=(10, 8))
        self.profile_box.bind("<<ComboboxSelected>>", self._switch_profile)
        ttk.Button(prof, text="new", width=7, command=self._new_profile).pack(side="left")
        ttk.Button(prof, text="delete", width=9, style="Danger.TButton",
                   command=self._del_profile).pack(side="left", padx=(8, 0))

        # --- shortcuts table ---
        table = ttk.Labelframe(self, text="shortcuts", padding=(12, 8))
        table.pack(fill="both", expand=True, padx=18, pady=(12, 0))
        table.columnconfigure(0, weight=1)
        table.rowconfigure(0, weight=1)
        self.tree = ttk.Treeview(table, columns=("name", "symbol", "hotkey"),
                                 show="headings", selectmode="browse", height=4)
        for col, w, anchor in (("name", 220, "w"), ("symbol", 90, "center"), ("hotkey", 360, "w")):
            self.tree.heading(col, text=col.title())
            self.tree.column(col, width=w, anchor=anchor)
        self.tree.grid(row=0, column=0, sticky="nsew")
        sb = ttk.Scrollbar(table, orient="vertical", command=self.tree.yview)
        sb.grid(row=0, column=1, sticky="ns")
        self.tree.configure(yscrollcommand=sb.set)
        self.tree.bind("<<TreeviewSelect>>", self._on_select)
        self.tree.bind("<Double-1>", self._copy_symbol)
        self.tree.tag_configure("reserved", foreground=theme.SUBTLE)
        self.empty = ttk.Label(table, text="no shortcuts yet — add one below",
                               style="Muted.TLabel")
        self.empty.grid(row=1, column=0, columnspan=2, pady=(10, 0))
        self.empty.grid_remove()

        # --- edit form ---
        form = ttk.Labelframe(self, text="edit shortcut", padding=(12, 8))
        form.pack(fill="x", padx=18, pady=(12, 0))
        form.columnconfigure(1, weight=1)
        form.columnconfigure(3, weight=1)
        form.columnconfigure(5, weight=1)

        ttk.Label(form, text="name", style="Muted.TLabel").grid(
            row=0, column=0, sticky="w")
        self.name = ttk.Entry(form, width=18)
        self.name.grid(row=0, column=1, sticky="ew", padx=(8, 16))

        ttk.Label(form, text="symbol", style="Muted.TLabel").grid(
            row=0, column=2, sticky="w")
        self.symbol = ttk.Entry(form, width=10)
        self.symbol.grid(row=0, column=3, sticky="ew", padx=(8, 16))

        ttk.Label(form, text="hotkey", style="Muted.TLabel").grid(
            row=0, column=4, sticky="w")
        self.hotkey = ttk.Entry(form, width=30)
        self.hotkey.grid(row=0, column=5, sticky="ew", padx=(8, 8))
        self.hotkey.insert(0, "<ctrl>+<alt>+<shift>+")
        ttk.Button(form, text="capture", command=self._capture).grid(
            row=0, column=6, sticky="e")

        # --- primary actions ---
        btns = ttk.Frame(self)
        btns.pack(fill="x", padx=18, pady=(10, 4))
        ttk.Button(btns, text="add", style="Accent.TButton",
                   command=self._add).pack(side="left")
        ttk.Button(btns, text="update", command=self._update).pack(side="left", padx=(10, 0))
        ttk.Button(btns, text="delete", style="Danger.TButton",
                   command=self._delete).pack(side="left", padx=(10, 0))
        ttk.Button(btns, text="copy symbol", command=self._copy_symbol).pack(side="left", padx=(20, 0))

        # --- file actions ---
        file_btns = ttk.Frame(self)
        file_btns.pack(fill="x", padx=18, pady=(0, 4))
        ttk.Button(file_btns, text="import csv", command=self._import_csv).pack(side="left")
        ttk.Button(file_btns, text="export csv", command=self._export_csv).pack(side="left", padx=(10, 0))
        ttk.Button(file_btns, text="ai profile", command=self._ai_profile).pack(side="left", padx=(10, 0))
        ttk.Button(file_btns, text="reload daemon", command=self._reload_daemon).pack(side="left", padx=(10, 0))
        ttk.Button(file_btns, text="refresh", command=self._refresh).pack(side="right")

        # --- symbol search ---
        sf = ttk.Labelframe(self, text="symbol search", padding=(12, 8))
        sf.pack(fill="both", padx=18, pady=(12, 0))
        ttk.Label(sf, text="search unicode symbols", style="Muted.TLabel").pack(side="left")
        self.search_var = tk.StringVar()
        se = ttk.Entry(sf, textvariable=self.search_var, width=32)
        se.pack(side="left", padx=(10, 8), fill="x", expand=True)
        se.bind("<KeyRelease>", self._search)
        ttk.Label(sf, text="click a result to use it", style="Muted.TLabel").pack(side="right")
        self.results = tk.Listbox(self, height=6, activestyle="none",
                                  borderwidth=0, highlightthickness=1)
        self.results.pack(fill="both", padx=18, pady=(6, 0))
        self.results.bind("<<ListboxSelect>>", self._pick_symbol)
        self._search_rows = []

        self.status = ttk.Label(self, text="", anchor="w", style="Status.TLabel")
        self.status.pack(fill="x", side="bottom", padx=18, pady=(10, 4))

        # never smaller than the content, or the results and status bar get cut off
        self.update_idletasks()
        self.minsize(self.winfo_reqwidth(), self.winfo_reqheight())

        self._refresh_profiles()
        self._refresh()

    # --- profiles ---

    def _refresh_profiles(self):
        try:
            profiles = db.list_profiles()
            self.profile_box["values"] = profiles
            self.profile_var.set(db.get_active_profile())
            self.always_on_var.set(db.get_setting("always_on") == "1")
            self.instant_type_var.set(db.get_setting("instant_type") == "1")
        except Exception as e:
            self.status.config(text=f"db error: {e} (did you run init?)")

    def _switch_profile(self, _=None, name=None):
        name = name or self.profile_var.get()
        try:
            db.set_active_profile(name)
            self.profile_var.set(name)
            self._refresh()
            n = signal_daemons()
            toast(f"profile: {name}")
            self.status.config(text=f"switched to '{name}'" + ("" if n else " (daemon not running)"))
        except ValueError as e:
            self.status.config(text=str(e))

    def _new_profile(self):
        name = simpledialog.askstring("new profile", "profile name:", parent=self)
        if not name:
            return
        name = name.strip().lower()
        try:
            db.add_profile(name)
        except Exception as e:
            self.status.config(text=f"add failed: {'name taken' if 'Duplicate' in str(e) else e}")
            return
        self._refresh_profiles()
        self._switch_profile(name=name)

    def _del_profile(self):
        name = self.profile_var.get()
        try:
            if messagebox.askyesno("delete profile", f"delete '{name}' and all its shortcuts?"):
                db.remove_profile(name)
                self._refresh_profiles()
                self._refresh()
        except ValueError as e:
            self.status.config(text=str(e))

    def _toggle_always_on(self):
        on = self.always_on_var.get()
        db.set_setting("always_on", "1" if on else "0")
        signal_daemons()
        toast("ALWAYS-ON ON" if on else "always-on off",
              theme.GREEN if on else theme.RED)

    def _toggle_instant_type(self):
        on = self.instant_type_var.get()
        db.set_setting("instant_type", "1" if on else "0")
        signal_daemons()
        toast("INSTANT TYPE ON" if on else "instant type off",
              theme.GREEN if on else theme.RED)

    # --- shortcuts ---

    def _refresh(self):
        self.tree.delete(*self.tree.get_children())
        try:
            rows = db.list_shortcuts(self.profile_var.get() or None)
        except Exception as e:
            self.status.config(text=f"db error: {e} (did you run init?)")
            return
        if not rows:
            self.empty.grid()
        else:
            self.empty.grid_remove()
            for name, hotkey, symbol in rows:
                tags = ("reserved",) if name in ("always-on-toggle", "next-profile") else ()
                self.tree.insert("", "end", values=(name, symbol, hotkey), tags=tags)

    def _on_select(self, _):
        sel = self.tree.selection()
        if not sel:
            return
        name, symbol, hotkey = self.tree.item(sel[0], "values")
        for entry, val in ((self.name, name), (self.symbol, symbol), (self.hotkey, hotkey)):
            entry.delete(0, "end")
            entry.insert(0, val)

    def _copy_symbol(self, _=None):
        sel = self.tree.selection()
        if sel:
            symbol = self.tree.item(sel[0], "values")[1]
            self.clipboard_clear()
            self.clipboard_append(symbol)
            self.status.config(text=f"copied {symbol}")

    def _capture(self):
        self.status.config(text="press your shortcut keys... (10s timeout)")
        threading.Thread(target=self._capture_worker, daemon=True).start()

    def _capture_worker(self):
        combo = capture_hotkey(
            on_change=lambda s: self.after(0, lambda: self.status.config(text=f"holding: {s}"))
        )
        def fill():
            if combo:
                self.hotkey.delete(0, "end")
                self.hotkey.insert(0, combo)
                self.status.config(text=f"captured {combo}")
            else:
                self.status.config(text="capture timed out or no keyboards readable")
        self.after(0, fill)

    def _add(self):
        name, symbol, hotkey = self.name.get().strip(), self.symbol.get().strip(), self.hotkey.get().strip()
        if not (name and symbol and hotkey):
            self.status.config(text="fill in all three fields")
            return
        if len(symbol) > 4:
            self.status.config(text="symbol should be 1-2 characters, not an essay")
            return
        try:
            db.add_shortcut(name, symbol, hotkey, self.profile_var.get() or None)
            self._refresh()
        except Exception as e:
            msg = str(e)
            if "Duplicate" in msg:
                msg = "name or hotkey already taken in this profile"
            self.status.config(text=f"add failed: {msg}")

    def _update(self):
        sel = self.tree.selection()
        if not sel:
            self.status.config(text="select a row first")
            return
        name = self.tree.item(sel[0], "values")[0]
        symbol, hotkey = self.symbol.get().strip(), self.hotkey.get().strip()
        if not hotkey:
            self.status.config(text="hotkey can't be empty")
            return
        try:
            db.update_shortcut(name, symbol, hotkey, self.profile_var.get() or None)
            self._refresh()
            signal_daemons()
            self.status.config(text=f"updated '{name}'")
        except Exception as e:
            msg = str(e)
            if "Duplicate" in msg:
                msg = "that hotkey is already taken in this profile"
            self.status.config(text=f"update failed: {msg}")

    def _delete(self):
        sel = self.tree.selection()
        if not sel:
            return
        name = self.tree.item(sel[0], "values")[0]
        if messagebox.askyesno("delete", f"delete shortcut '{name}'?"):
            db.remove_shortcut(name, self.profile_var.get() or None)
            self._refresh()

    def _import_csv(self):
        path = filedialog.askopenfilename(
            filetypes=[("csv files", "*.csv"), ("all files", "*")])
        if not path:
            return
        replace = messagebox.askyesno(
            "import", "replace existing shortcuts in this profile?\n"
                      "(no = merge, updating rows with the same name)")
        try:
            n = db.import_csv(path, self.profile_var.get() or None, replace=replace)
            self._refresh()
            signal_daemons()
            self.status.config(text=f"imported {n} shortcuts from {path}")
        except Exception as e:
            self.status.config(text=f"import failed: {e}")

    def _export_csv(self):
        path = filedialog.asksaveasfilename(
            defaultextension=".csv",
            initialfile=f"{self.profile_var.get() or 'shortcuts'}.csv",
            filetypes=[("csv files", "*.csv")])
        if not path:
            return
        try:
            n = db.export_csv(path, self.profile_var.get() or None)
            self.status.config(text=f"exported {n} shortcuts to {path}")
        except Exception as e:
            self.status.config(text=f"export failed: {e}")

    def _reload_daemon(self):
        n = signal_daemons()
        self.status.config(text=f"sent reload to {n} daemon(s)" if n else "no daemon running")

    def _ai_profile(self):
        description = simpledialog.askstring("ai profile",
                                             "describe the profile you want (e.g. 'greek letters for physics'):",
                                             parent=self)
        if not description:
            return
        profile = simpledialog.askstring("ai profile",
                                         "profile name (leave blank to auto-generate):",
                                         parent=self)
        if profile is None:
            return
        profile = profile.strip() or None
        self.status.config(text="asking ai...")
        threading.Thread(target=self._ai_profile_worker,
                         args=(description, profile), daemon=True).start()

    def _ai_profile_worker(self, description, profile):
        try:
            shortcuts, skipped = ai.generate_profile(description)
        except Exception as e:
            self.after(0, lambda err=e: self.status.config(text=f"ai error: {err}"))
            return
        if not profile:
            profile = re.sub(r"[^a-z0-9]+", "-", description.lower()).strip("-") or "ai"
        try:
            db.add_profile(profile)
        except Exception:
            pass  # already exists
        added = 0
        failed = 0
        for s in shortcuts:
            try:
                db.add_shortcut(s["name"], s["symbol"], s["hotkey"], profile)
                added += 1
            except Exception:
                try:
                    db.update_shortcut(s["name"], s["symbol"], s["hotkey"], profile)
                    added += 1
                except Exception:
                    failed += 1
        signal_daemons()

        def done():
            self._refresh_profiles()
            self._refresh()
            parts = [f"ai profile '{profile}': added {added} shortcut(s)"]
            if skipped:
                parts.append(f"skipped {len(skipped)} invalid")
            if failed:
                parts.append(f"failed {failed}")
            self.status.config(text=" | ".join(parts))
        self.after(0, done)

    # --- symbol search ---

    def _search(self, _):
        q = self.search_var.get().strip()
        self.results.delete(0, "end")
        self._search_rows = []
        if len(q) < 2:
            return
        self._search_rows = db.search_symbols(q)
        for symbol, name in self._search_rows:
            self.results.insert("end", f" {symbol}   {name.lower()}")

    def _pick_symbol(self, _):
        sel = self.results.curselection()
        if not sel:
            return
        symbol = self._search_rows[sel[0]][0]
        self.symbol.delete(0, "end")
        self.symbol.insert(0, symbol)
        self.clipboard_clear()
        self.clipboard_append(symbol)
        self.status.config(text=f"picked {symbol} (also on clipboard)")


def run():
    App().mainloop()
