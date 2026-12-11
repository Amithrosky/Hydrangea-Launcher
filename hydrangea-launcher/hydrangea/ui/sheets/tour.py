from __future__ import annotations
import tkinter as tk
from typing import TYPE_CHECKING

from hydrangea.ui.sheets.base import BaseSheet
from hydrangea.ui.widgets import LumenButton, LumenRow, SheetHeader

if TYPE_CHECKING:
    from hydrangea.app import HydrangeaApp


class TourSheet(BaseSheet):
    route, label, badge = "tour", "tour", "09"

    STEPS = [
        ("Welcome to Hydrangea", "Hydrangea is a lightweight Minecraft launcher inspired by Lumen OS: zero bloat, pure Python, full feature parity.", "show tour", ""),
        ("No clutter. There is The Line.", "The input bar at the bottom of the screen starts every action with a verb: launch, show, install, find, set, split.", "show versions", "open versions sheet"),
        ("Every click writes its sentence", "Click any button, setting, or row and the exact command echoes into The Line and toast pill—teaching the keyboard workflow.", "set appearance.theme light", "try light theme"),
        ("One-click Mod Loaders", "Install Vanilla, Fabric, Quilt, Forge, NeoForge, or OptiFine .jar builds with full SHA-1 verified downloads.", "show versions", "inspect versions"),
        ("Modrinth Catalog & .mrpack", "Browse and install mods, modpacks, shaders, and resource packs directly to your isolated instance—with auto dependencies.", "show mods", "open catalog"),
        ("Split Sheets", "Type 'split monitor' to inspect live Minecraft logs, crash diagnostics, and CPU uptime side-by-side with any sheet.", "split monitor", "try split monitor"),
        ("Ready to Play", "Create offline, Yggdrasil / Ely.by, or Microsoft accounts, ping multiplayer servers in servers.dat, and launch!", "show home", "finish tour"),
    ]

    def __init__(self, master: tk.Misc, app: "HydrangeaApp") -> None:
        super().__init__(master, app)
        self.step = 0
        self.refresh()

    def refresh(self) -> None:
        for w in self.winfo_children():
            w.destroy()
        self.configure(bg=self.theme.bg)
        title, desc, cmd, btn_lbl = self.STEPS[self.step]
        SheetHeader(self, self.theme, self.fonts, "tour", f"introduction · step {self.step+1} of {len(self.STEPS)}").pack(fill="x")

        body = tk.Frame(self, bg=self.theme.bg)
        body.pack(expand=True, fill="x", padx=64)
        tk.Label(body, text=f"{self.step+1:02d} / {len(self.STEPS):02d}", font=self.fonts.mono(10), bg=self.theme.bg, fg=self.theme.fg_muted, anchor="w").pack(fill="x", pady=(0, 8))
        tk.Label(body, text=title, font=self.fonts.mono(22, True), bg=self.theme.bg, fg=self.theme.fg, anchor="w").pack(fill="x", pady=(0, 10))
        tk.Label(body, text=desc, font=self.fonts.mono(10), bg=self.theme.bg, fg=self.theme.fg_muted, wraplength=620, justify="left", anchor="w").pack(fill="x", pady=(0, 22))

        if btn_lbl:
            LumenRow(body, self.theme, self.fonts, cmd, btn_lbl, "enter tries it", selected=True, on_click=lambda c=cmd: self.app.commands.execute(c, True)).pack(fill="x", pady=(0, 12))

        nav = tk.Frame(body, bg=self.theme.bg)
        nav.pack(fill="x", pady=(8, 0))
        if self.step > 0:
            LumenButton(nav, self.theme, self.fonts, "<- back", lambda: (setattr(self, "step", self.step - 1), self.refresh())).pack(side="left", padx=(0, 8))
        if self.step < len(self.STEPS) - 1:
            LumenButton(nav, self.theme, self.fonts, "next ->", lambda: (setattr(self, "step", self.step + 1), self.refresh()), accent=True).pack(side="left")
        else:
            LumenButton(nav, self.theme, self.fonts, "done", lambda: self.app.open_sheet_route("home"), accent=True).pack(side="left")
