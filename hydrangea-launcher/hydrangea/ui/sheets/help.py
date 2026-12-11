from __future__ import annotations
import tkinter as tk
from typing import TYPE_CHECKING

from hydrangea.ui.sheets.base import BaseSheet
from hydrangea.ui.widgets import LumenRow, ScrollFrame, SheetHeader

if TYPE_CHECKING:
    from hydrangea.app import HydrangeaApp


class HelpSheet(BaseSheet):
    route, label, badge = "help", "help", "10"

    def __init__(self, master: tk.Misc, app: "HydrangeaApp") -> None:
        super().__init__(master, app)
        self.refresh()

    def refresh(self) -> None:
        for w in self.winfo_children():
            w.destroy()
        self.configure(bg=self.theme.bg)
        SheetHeader(self, self.theme, self.fonts, self.badge, "help.", "verbs & keyboard shortcuts").pack(fill="x")
        sf = ScrollFrame(self, self.theme)
        sf.pack(fill="both", expand=True, padx=24, pady=14)
        rows = [
            ("launch [instance] [--server ip]", "Install missing files and launch Minecraft"),
            ("show <sheet>", "home | versions | mods | instances | accounts | servers | files | monitor | settings | tour"),
            ("install <target> [mc_ver]", "Install vanilla version, fabric, quilt, forge, neoforge, java <8|17|21>, or mod <slug>"),
            ("find <query>", "Search Modrinth catalog & open results"),
            ("set <key> <value>", "appearance.theme | game.ram | game.resolution | java.path | instance | account"),
            ("new instance <name> [ver]", "Create a new isolated game profile"),
            ("login offline <username>", "Switch/create offline local profile"),
            ("split [sheet] / unsplit", "Show two sheets side-by-side (Ctrl+Tab switches focus)"),
            ("verify / backup / kill", "Check SHA-1 integrity / zip backup / terminate game"),
            ("Ctrl+K  or  /", "Focus The Line command bar from anywhere"),
        ]
        for cmd, desc in rows:
            LumenRow(sf.inner, self.theme, self.fonts, cmd, desc).pack(fill="x")
