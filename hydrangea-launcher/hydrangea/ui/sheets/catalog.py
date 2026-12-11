from __future__ import annotations
import threading
import tkinter as tk
from pathlib import Path
from tkinter import filedialog
from typing import TYPE_CHECKING, Any, List

from hydrangea.ui.sheets.base import BaseSheet
from hydrangea.ui.widgets import LumenButton, ScrollFrame, SheetHeader
from hydrangea.utils.system import format_bytes

if TYPE_CHECKING:
    from hydrangea.app import HydrangeaApp


class CatalogSheet(BaseSheet):
    route, label, badge = "catalog", "mods", "02"

    def __init__(self, master: tk.Misc, app: "HydrangeaApp") -> None:
        super().__init__(master, app)
        self.mode = "mod"
        self.qvar = tk.StringVar()
        self.results: List[Any] = []
        self.status = "querying modrinth..."
        self.refresh()
        self.trigger_search("")

    def set_mode(self, mode: str) -> None:
        self.mode = mode
        if mode == "installed":
            self.refresh()
        else:
            self.trigger_search(self.qvar.get())

    def trigger_search(self, query: str) -> None:
        self.qvar.set(query)
        if self.mode == "installed":
            self.mode = "mod"
        self.status = "searching api.modrinth.com..."
        self.refresh()
        inst = self.app.config.get_active_instance()
        pt = self.mode

        def _work() -> None:
            try:
                res = self.app.catalog.search(query, pt, inst.version if pt != "modpack" else None, inst.loader if pt in ("mod", "modpack") else None)
                self.app.logger.post_ui(lambda: self._apply(res, f"{len(res)} results ({inst.version} / {inst.loader})"))
            except Exception as exc:
                self.app.logger.post_ui(lambda: self._apply([], f"error: {exc}"))

        threading.Thread(target=_work, daemon=True).start()

    def _apply(self, res: List[Any], msg: str) -> None:
        self.results, self.status = res, msg
        self.refresh()

    def refresh(self) -> None:
        for w in self.winfo_children():
            w.destroy()
        self.configure(bg=self.theme.bg)
        inst = self.app.config.get_active_instance()
        hdr = SheetHeader(self, self.theme, self.fonts, self.badge, "catalog.", f"target: {inst.name} ({inst.version}/{inst.loader})")
        hdr.pack(fill="x")
        LumenButton(hdr.right_box, self.theme, self.fonts, "import .mrpack", self._import_mrpack).pack(side="left")

        body = tk.Frame(self, bg=self.theme.bg)
        body.pack(fill="both", expand=True)
        side = tk.Frame(body, width=165, bg=self.theme.bg)
        side.pack(side="left", fill="y", padx=(14, 0), pady=12)
        side.pack_propagate(False)
        for k, lbl in [("mod", "mods"), ("modpack", "modpacks"), ("resourcepack", "resource packs"), ("shader", "shaders"), ("datapack", "data packs"), ("installed", "installed files")]:
            sel = self.mode == k
            b = tk.Label(side, text=lbl, font=self.fonts.mono(9, sel), bg=self.theme.selection_bg if sel else self.theme.bg, fg=self.theme.selection_fg if sel else self.theme.fg_muted, anchor="w", padx=10, pady=6, cursor="hand2")
            b.pack(fill="x")
            b.bind("<Button-1>", lambda _e, m=k: self.set_mode(m))

        tk.Frame(body, width=1, bg=self.theme.border).pack(side="left", fill="y", padx=10)
        right = tk.Frame(body, bg=self.theme.bg)
        right.pack(side="left", fill="both", expand=True, padx=(0, 16), pady=12)

        if self.mode != "installed":
            bar = tk.Frame(right, bg=self.theme.bg)
            bar.pack(fill="x", pady=(0, 8))
            ent = tk.Entry(bar, textvariable=self.qvar, font=self.fonts.mono(9), bg=self.theme.bg_elevated, fg=self.theme.fg, insertbackground=self.theme.accent, bd=0, highlightthickness=1, highlightbackground=self.theme.border)
            ent.pack(side="left", fill="x", expand=True, padx=(0, 8), ipady=4)
            ent.bind("<Return>", lambda _e: self.trigger_search(self.qvar.get()))
            LumenButton(bar, self.theme, self.fonts, "search", lambda: self.trigger_search(self.qvar.get()), accent=True).pack(side="left")
            tk.Label(right, text=self.status, font=self.fonts.mono(8), bg=self.theme.bg, fg=self.theme.fg_dim, anchor="w").pack(fill="x", pady=(0, 6))

            sf = ScrollFrame(right, self.theme)
            sf.pack(fill="both", expand=True)
            for item in self.results:
                row = tk.Frame(sf.inner, bg=self.theme.bg, highlightthickness=1, highlightbackground=self.theme.border)
                row.pack(fill="x", pady=(0, 6))
                inf = tk.Frame(row, bg=self.theme.bg)
                inf.pack(side="left", fill="x", expand=True, padx=10, pady=7)
                tk.Label(inf, text=f"{item.title}  ({item.author})", font=self.fonts.mono(10, True), bg=self.theme.bg, fg=self.theme.fg, anchor="w").pack(fill="x")
                tk.Label(inf, text=item.description[:95], font=self.fonts.mono(8), bg=self.theme.bg, fg=self.theme.fg_muted, anchor="w").pack(fill="x")
                act = tk.Frame(row, bg=self.theme.bg)
                act.pack(side="right", padx=10)
                tk.Label(act, text=f"{item.downloads:,} dl", font=self.fonts.mono(8), bg=self.theme.bg, fg=self.theme.fg_dim).pack(side="left", padx=(0, 8))
                LumenButton(act, self.theme, self.fonts, "install", lambda it=item: self._install_item(it), accent=True, padx=8, pady=3).pack(side="left")
        else:
            sf = ScrollFrame(right, self.theme)
            sf.pack(fill="both", expand=True)
            for folder in ("mods", "resourcepacks", "shaderpacks", "datapacks"):
                files = self.app.catalog.list_local(inst.name, folder)
                tk.Label(sf.inner, text=f"{folder}/ ({len(files)})", font=self.fonts.mono(9, True), bg=self.theme.bg, fg=self.theme.accent, anchor="w").pack(fill="x", pady=(8, 4))
                for f in files:
                    row = tk.Frame(sf.inner, bg=self.theme.bg)
                    row.pack(fill="x", pady=1)
                    tk.Label(row, text=f.name, font=self.fonts.mono(9), bg=self.theme.bg, fg=self.theme.fg if f.enabled else self.theme.fg_dim, anchor="w").pack(side="left", fill="x", expand=True, padx=(8, 6))
                    tk.Label(row, text=format_bytes(f.size), font=self.fonts.mono(8), bg=self.theme.bg, fg=self.theme.fg_muted).pack(side="left", padx=(0, 8))
                    LumenButton(row, self.theme, self.fonts, "disable" if f.enabled else "enable", lambda fp=f.path: (self.app.catalog.toggle_local(fp), self.refresh()), padx=7, pady=2).pack(side="left", padx=(0, 4))
                    LumenButton(row, self.theme, self.fonts, "del", lambda fp=f.path: (fp.unlink(missing_ok=True), self.refresh()), danger=True, padx=7, pady=2).pack(side="left")

    def _install_item(self, item: Any) -> None:
        inst = self.app.config.get_active_instance()
        self.app.run_bg(f"install {item.slug}", lambda cb: self.app.catalog.install_project(item.slug, inst, item.project_type, cb))

    def _import_mrpack(self) -> None:
        p = filedialog.askopenfilename(title="Select .mrpack modpack", filetypes=[("Modrinth Pack", "*.mrpack")])
        if p:
            self.app.run_bg(f"import {Path(p).name}", lambda cb: self.app.catalog.install_mrpack(Path(p), progress_cb=cb))
