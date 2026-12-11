from __future__ import annotations
import tkinter as tk
from typing import TYPE_CHECKING

from hydrangea.ui.sheets.base import BaseSheet
from hydrangea.ui.widgets import LumenButton, ScrollFrame, SheetHeader
from hydrangea.utils.system import open_folder_native

if TYPE_CHECKING:
    from hydrangea.app import HydrangeaApp


class InstancesSheet(BaseSheet):
    route, label, badge = "instances", "instances", "03"

    def __init__(self, master: tk.Misc, app: "HydrangeaApp") -> None:
        super().__init__(master, app)
        self.name_var = tk.StringVar()
        self.ver_var = tk.StringVar(value="1.21.4")
        self.refresh()

    def refresh(self) -> None:
        for w in self.winfo_children():
            w.destroy()
        self.configure(bg=self.theme.bg)
        hdr = SheetHeader(self, self.theme, self.fonts, self.badge, "instances.", "isolated game profiles")
        hdr.pack(fill="x")
        active = self.app.config.get_active_instance()
        LumenButton(hdr.right_box, self.theme, self.fonts, "backup zip", lambda: self.app.commands.execute(f"backup {active.name}", True)).pack(side="left", padx=(0, 6))
        LumenButton(hdr.right_box, self.theme, self.fonts, "open folder", lambda: open_folder_native(self.app.config.get_instance_dir(active.name))).pack(side="left")

        body = tk.Frame(self, bg=self.theme.bg)
        body.pack(fill="both", expand=True, padx=18, pady=12)

        create_bar = tk.Frame(body, bg=self.theme.bg)
        create_bar.pack(fill="x", pady=(0, 12))
        tk.Label(create_bar, text="new name:", font=self.fonts.mono(9), bg=self.theme.bg, fg=self.theme.fg_muted).pack(side="left")
        tk.Entry(create_bar, textvariable=self.name_var, font=self.fonts.mono(9), bg=self.theme.bg_elevated, fg=self.theme.fg, insertbackground=self.theme.accent, bd=0, highlightthickness=1, highlightbackground=self.theme.border, width=16).pack(side="left", padx=(6, 10), ipady=3)
        tk.Label(create_bar, text="mc ver:", font=self.fonts.mono(9), bg=self.theme.bg, fg=self.theme.fg_muted).pack(side="left")
        tk.Entry(create_bar, textvariable=self.ver_var, font=self.fonts.mono(9), bg=self.theme.bg_elevated, fg=self.theme.fg, insertbackground=self.theme.accent, bd=0, highlightthickness=1, highlightbackground=self.theme.border, width=10).pack(side="left", padx=(6, 10), ipady=3)
        LumenButton(create_bar, self.theme, self.fonts, "+ create", self._create, accent=True).pack(side="left")

        sf = ScrollFrame(body, self.theme)
        sf.pack(fill="both", expand=True)
        for name, inst in self.app.config.instances.items():
            sel = name == active.name
            row = tk.Frame(sf.inner, bg=self.theme.selection_bg if sel else self.theme.bg, highlightthickness=1, highlightbackground=self.theme.border)
            row.pack(fill="x", pady=(0, 5))
            fg = self.theme.selection_fg if sel else self.theme.fg
            sfg = self.theme.selection_fg if sel else self.theme.fg_muted
            bg = self.theme.selection_bg if sel else self.theme.bg

            lt = tk.Frame(row, bg=bg, cursor="hand2")
            lt.pack(side="left", fill="x", expand=True, padx=10, pady=7)
            t1 = tk.Label(lt, text=f"{'* ' if sel else ''}{name}", font=self.fonts.mono(10, True), bg=bg, fg=fg, anchor="w")
            t1.pack(fill="x")
            t2 = tk.Label(lt, text=f"version: {inst.effective_version_id()} ({inst.loader}) · created {inst.created_at}", font=self.fonts.mono(8), bg=bg, fg=sfg, anchor="w")
            t2.pack(fill="x")
            for w in (lt, t1, t2):
                w.bind("<Button-1>", lambda _e, n=name: self.app.commands.execute(f"set instance {n}", True))

            rt = tk.Frame(row, bg=bg)
            rt.pack(side="right", padx=10)
            LumenButton(rt, self.theme, self.fonts, "launch", lambda n=name: self.app.commands.execute(f"launch {n}", True), accent=True, padx=8, pady=3).pack(side="left", padx=(0, 5))
            if len(self.app.config.instances) > 1:
                LumenButton(rt, self.theme, self.fonts, "delete", lambda n=name: self.app.commands.execute(f"delete instance {n}", True), danger=True, padx=8, pady=3).pack(side="left")

    def _create(self) -> None:
        n = self.name_var.get().strip()
        v = self.ver_var.get().strip() or "1.21.4"
        if n:
            self.name_var.set("")
            self.app.commands.execute(f"new instance {n} {v}", True)
