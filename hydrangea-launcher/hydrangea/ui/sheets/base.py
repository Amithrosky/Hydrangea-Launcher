from __future__ import annotations
import tkinter as tk
from typing import TYPE_CHECKING

from hydrangea.ui.theme import FontBook, ThemePalette

if TYPE_CHECKING:
    from hydrangea.app import HydrangeaApp


# ===========================================================================
# 12. SAME AS 10
# ===========================================================================

class BaseSheet(tk.Frame):
    route, label, badge = "base", "sheet", "00"

    def __init__(self, master: tk.Misc, app: "HydrangeaApp") -> None:
        super().__init__(master, bg=app.theme.bg, bd=0, highlightthickness=0)
        self.app = app

    @property
    def theme(self) -> ThemePalette:
        return self.app.theme

    @property
    def fonts(self) -> FontBook:
        return self.app.fonts

    def refresh(self) -> None:
        pass
