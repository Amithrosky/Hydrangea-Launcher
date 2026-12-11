from __future__ import annotations
import tkinter as tk
from datetime import datetime
from typing import TYPE_CHECKING

from hydrangea.constants import APP_VERSION
from hydrangea.ui.sheets.base import BaseSheet
from hydrangea.ui.widgets import LumenRow

if TYPE_CHECKING:
    from hydrangea.app import HydrangeaApp


class HomeSheet(BaseSheet):
    route, label, badge = "home", "home", "00"

    def __init__(self, master: tk.Misc, app: "HydrangeaApp") -> None:
        super().__init__(master, app)
        self.refresh()

    def refresh(self) -> None:
        for w in self.winfo_children():
            w.destroy()
        self.configure(bg=self.theme.bg)
        inst = self.app.config.get_active_instance()
        acc = self.app.config.get_active_account()
        running = self.app.runner.is_running()

        top = tk.Frame(self, bg=self.theme.bg)
        top.pack(fill="x", padx=28, pady=(20, 0))
        lt = tk.Frame(top, bg=self.theme.bg)
        lt.pack(side="left")
        tk.Label(lt, text=datetime.now().strftime("%H:%M"), font=self.fonts.mono(34, True), bg=self.theme.bg, fg=self.theme.fg).pack(anchor="w")
        tk.Label(lt, text=f"{datetime.now().strftime('%d %B %Y').lower()} · Hydrangea {APP_VERSION}", font=self.fonts.mono(9), bg=self.theme.bg, fg=self.theme.fg_muted).pack(anchor="w")
        tk.Label(lt, text=f"instance: {inst.name} ({inst.effective_version_id()} / {inst.loader}) · account: {acc.username} ({acc.type})", font=self.fonts.mono(9), bg=self.theme.bg, fg=self.theme.fg_dim).pack(anchor="w", pady=(3, 0))

        wm = tk.Frame(top, bg=self.theme.bg)
        wm.pack(side="right", anchor="ne")
        tk.Label(wm, text="Hydrangea", font=self.fonts.mono(13, True), bg=self.theme.bg, fg=self.theme.fg).pack(side="left")
        tk.Label(wm, text="_", font=self.fonts.mono(13, True), bg=self.theme.bg, fg=self.theme.accent).pack(side="left")

        mid = tk.Frame(self, bg=self.theme.bg)
        mid.pack(expand=True, fill="x", padx=28)
        wr = tk.Frame(mid, bg=self.theme.bg)
        wr.pack(pady=(8, 4))
        tk.Label(wr, text="Hydrangea", font=self.fonts.mono(28, True), bg=self.theme.bg, fg=self.theme.fg).pack(side="left")
        tk.Label(wr, text="_", font=self.fonts.mono(28, True), bg=self.theme.bg, fg=self.theme.accent).pack(side="left")
        tk.Label(mid, text="type a verb below. try: launch · show versions · show mods · show tour", font=self.fonts.mono(9), bg=self.theme.bg, fg=self.theme.fg_muted).pack(pady=(0, 14))

        wrap = tk.Frame(mid, bg=self.theme.bg)
        wrap.pack(fill="x", padx=52)
        tk.Label(wrap, text="actions", font=self.fonts.mono(8), bg=self.theme.bg, fg=self.theme.fg_muted, anchor="w").pack(fill="x", pady=(0, 3))
        tk.Frame(wrap, height=1, bg=self.theme.border).pack(fill="x", pady=(0, 4))

        actions = [
            ("kill" if running else f"launch {inst.name}", "terminate game" if running else f"play {inst.effective_version_id()} ({inst.loader}) as {acc.username}", "kill" if running else "launch"),
            ("show versions", "vanilla, fabric, quilt, forge, neoforge, optifine", "show versions"),
            ("show mods", "Modrinth mods, modpacks, shaders, resourcepacks", "show mods"),
            ("show instances", "manage isolated directories & backups", "show instances"),
            ("show accounts", "microsoft, yggdrasil / ely.by, offline & skin preview", "show accounts"),
            ("show servers", "servers.dat NBT manager, live ping & direct connect", "show servers"),
            ("show files", "browse instance files & previews", "show files"),
            ("show monitor", "live process monitor, game logs & crash analyzer", "show monitor"),
            ("show settings", "java runtime, memory, display, appearance", "show settings"),
            ("show tour", "guided 7-step introduction", "show tour"),
        ]
        for i, (t, s, cmd) in enumerate(actions):
            LumenRow(wrap, self.theme, self.fonts, t, s, "enter" if i == 0 else "", selected=(i == 0), on_click=lambda c=cmd: self.app.commands.execute(c, True)).pack(fill="x")
