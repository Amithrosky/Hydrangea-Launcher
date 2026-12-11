from __future__ import annotations
import tkinter as tk
import tkinter.font as tkfont
from dataclasses import dataclass
from typing import Tuple


@dataclass(frozen=True)
class ThemePalette:
    name: str
    bg: str
    bg_elevated: str
    bg_hover: str
    border: str
    border_strong: str
    fg: str
    fg_muted: str
    fg_dim: str
    accent: str
    accent_fg: str
    selection_bg: str
    selection_fg: str
    danger: str
    warn: str
    info: str


DARK_THEME = ThemePalette(
    "dark", "#0B0B0C", "#121215", "#1B1B20", "#232328", "#3E3E48",
    "#F2F2F2", "#82828C", "#50505A", "#C8FF00", "#0B0B0C",
    "#FFFFFF", "#0B0B0C", "#FF4A4A", "#FFB020", "#38BDF8",
)
LIGHT_THEME = ThemePalette(
    "light", "#F3F3EE", "#FFFFFF", "#E6E6DF", "#D2D2CA", "#96968D",
    "#111112", "#62625C", "#96968E", "#72A600", "#FFFFFF",
    "#111112", "#F3F3EE", "#D62828", "#C27400", "#0284C7",
)
THEMES = {"dark": DARK_THEME, "light": LIGHT_THEME}


class FontBook:
    def __init__(self, root: tk.Tk) -> None:
        avail = set(tkfont.families(root))
        self.mono_fam = next(
            (f for f in ("IBM Plex Mono", "JetBrains Mono", "Cascadia Mono", "SF Mono", "Consolas", "Menlo", "DejaVu Sans Mono", "Courier New") if f in avail),
            "Courier",
        )

    def mono(self, size: int = 10, bold: bool = False) -> Tuple[str, int, str]:
        return (self.mono_fam, size, "bold" if bold else "normal")
