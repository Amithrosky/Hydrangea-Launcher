from __future__ import annotations
import tkinter as tk
from pathlib import Path
from tkinter import filedialog
from typing import TYPE_CHECKING

from hydrangea.ui.sheets.base import BaseSheet
from hydrangea.ui.widgets import LumenButton, LumenRow, ScrollFrame, SheetHeader

if TYPE_CHECKING:
    from hydrangea.app import HydrangeaApp


class VersionsSheet(BaseSheet):
    route, label, badge = "versions", "versions", "01"

    def __init__(self, master: tk.Misc, app: "HydrangeaApp") -> None:
        super().__init__(master, app)
        self.kind = "all"
        self.qvar = tk.StringVar()
        self.qvar.trace_add("write", lambda *_: self._fill())
        self.refresh()

    def refresh(self) -> None:
        for w in self.winfo_children():
            w.destroy()
        self.configure(bg=self.theme.bg)
        hdr = SheetHeader(self, self.theme, self.fonts, self.badge, "versions.", "vanilla & mod loaders")
        hdr.pack(fill="x")
        LumenButton(hdr.right_box, self.theme, self.fonts, "optifine .jar", self._pick_optifine).pack(side="left", padx=(0, 6))
        LumenButton(hdr.right_box, self.theme, self.fonts, "refresh", lambda: self.app.run_bg("refresh manifest", lambda _cb: self.app.versions.fetch_vanilla_manifest(True))).pack(side="left")

        body = tk.Frame(self, bg=self.theme.bg)
        body.pack(fill="both", expand=True)
        side = tk.Frame(body, width=165, bg=self.theme.bg)
        side.pack(side="left", fill="y", padx=(14, 0), pady=12)
        side.pack_propagate(False)
        for k, lbl in [("all", "all builds"), ("installed", "installed"), ("release", "releases"), ("snapshot", "snapshots"), ("custom", "modded")]:
            sel = self.kind == k
            b = tk.Label(side, text=lbl, font=self.fonts.mono(9, sel), bg=self.theme.selection_bg if sel else self.theme.bg, fg=self.theme.selection_fg if sel else self.theme.fg_muted, anchor="w", padx=10, pady=6, cursor="hand2")
            b.pack(fill="x")
            b.bind("<Button-1>", lambda _e, kk=k: self._set_kind(kk))

        tk.Frame(body, width=1, bg=self.theme.border).pack(side="left", fill="y", padx=10)
        right = tk.Frame(body, bg=self.theme.bg)
        right.pack(side="left", fill="both", expand=True, padx=(0, 16), pady=12)

        bar = tk.Frame(right, bg=self.theme.bg)
        bar.pack(fill="x", pady=(0, 8))
        tk.Label(bar, text="filter:", font=self.fonts.mono(9), bg=self.theme.bg, fg=self.theme.fg_muted).pack(side="left")
        tk.Entry(bar, textvariable=self.qvar, font=self.fonts.mono(9), bg=self.theme.bg_elevated, fg=self.theme.fg, insertbackground=self.theme.accent, bd=0, highlightthickness=1, highlightbackground=self.theme.border, width=16).pack(side="left", padx=(6, 12), ipady=3)
        inst = self.app.config.get_active_instance()
        for ldr in ("fabric", "quilt", "forge", "neoforge"):
            LumenButton(bar, self.theme, self.fonts, f"+ {ldr}", lambda l=ldr: self.app.commands.execute(f"install {l} {inst.version}", True), padx=8, pady=3).pack(side="left", padx=(0, 5))

        self.scroll = ScrollFrame(right, self.theme)
        self.scroll.pack(fill="both", expand=True)
        self._fill()

    def _set_kind(self, k: str) -> None:
        self.kind = k
        if k == "snapshot" and not self.app.config.settings.get("show_snapshots"):
            self.app.commands.execute("set versions.snapshots true", True)
            return
        self.refresh()

    def _pick_optifine(self) -> None:
        p = filedialog.askopenfilename(title="Select OptiFine .jar", filetypes=[("JAR files", "*.jar")])
        if p:
            inst = self.app.config.get_active_instance()
            as_mod = inst.name if inst.loader in ("forge", "fabric") else None
            self.app.run_bg(f"install optifine {Path(p).name}", lambda _cb: self.app.versions.install_optifine_jar(Path(p), as_mod))

    def _fill(self) -> None:
        for w in self.scroll.inner.winfo_children():
            w.destroy()
        snaps = bool(self.app.config.settings.get("show_snapshots")) or self.kind == "snapshot"
        hist = bool(self.app.config.settings.get("show_historical"))
        q = self.qvar.get().strip().lower()
        avid = self.app.config.get_active_instance().effective_version_id()
        cnt = 0
        for e in self.app.versions.list_versions(snaps, hist):
            if self.kind == "installed" and not e.installed:
                continue
            if self.kind in ("release", "snapshot", "custom") and e.type != self.kind:
                continue
            if q and q not in e.id.lower():
                continue
            st = "ACTIVE" if e.id == avid else ("installed" if e.installed else e.type)
            LumenRow(self.scroll.inner, self.theme, self.fonts, e.id, f"{e.loader} · {e.release_time}", st, selected=(e.id == avid), on_click=lambda v=e.id: self._pick_ver(v)).pack(fill="x")
            cnt += 1
            if cnt >= 100:
                break

    def _pick_ver(self, vid: str) -> None:
        inst = self.app.config.get_active_instance()
        if vid in self.app.versions.list_installed_ids():
            inst.resolved_version_id = vid
            if not any(t in vid.lower() for t in ("fabric", "quilt", "forge", "neoforge")):
                inst.version, inst.loader = vid, "vanilla"
            self.app.config.save()
            self.app.show_sentence_toast(f"set version {vid} on {inst.name}")
            self.app.refresh_sheets()
        else:
            self.app.commands.execute(f"install {vid}", True)
