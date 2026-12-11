from __future__ import annotations
import tkinter as tk
from pathlib import Path
from typing import TYPE_CHECKING

from hydrangea.ui.sheets.base import BaseSheet
from hydrangea.ui.widgets import LumenButton, LumenRow, ScrollFrame, SheetHeader
from hydrangea.utils.system import format_bytes, open_folder_native

if TYPE_CHECKING:
    from hydrangea.app import HydrangeaApp


class FilesSheet(BaseSheet):
    route, label, badge = "files", "files", "06"

    def __init__(self, master: tk.Misc, app: "HydrangeaApp") -> None:
        super().__init__(master, app)
        self.cur_dir: Path = app.config.get_instance_dir()
        self.preview_title = ""
        self.preview_text = "select a file to preview"
        self.refresh()

    def refresh(self) -> None:
        for w in self.winfo_children():
            w.destroy()
        self.configure(bg=self.theme.bg)
        root_dir = self.app.config.get_instance_dir()
        if not self.cur_dir.is_dir():
            self.cur_dir = root_dir

        hdr = SheetHeader(self, self.theme, self.fonts, self.badge, "files.", str(self.cur_dir))
        hdr.pack(fill="x")
        if self.cur_dir != root_dir and self.cur_dir.parent.is_dir():
            LumenButton(hdr.right_box, self.theme, self.fonts, ".. up", lambda: self._cd(self.cur_dir.parent)).pack(side="left", padx=(0, 6))
        LumenButton(hdr.right_box, self.theme, self.fonts, "open os folder", lambda: open_folder_native(self.cur_dir)).pack(side="left")

        body = tk.Frame(self, bg=self.theme.bg)
        body.pack(fill="both", expand=True)

        sf = ScrollFrame(body, self.theme)
        sf.pack(side="left", fill="both", expand=True, padx=(14, 0), pady=12)

        items = sorted(self.cur_dir.iterdir(), key=lambda p: (not p.is_dir(), p.name.lower()))
        for p in items:
            if p.is_dir():
                LumenRow(sf.inner, self.theme, self.fonts, f"{p.name}/", "folder", "", on_click=lambda d=p: self._cd(d)).pack(fill="x")
            else:
                LumenRow(sf.inner, self.theme, self.fonts, p.name, format_bytes(p.stat().st_size), "file", selected=(p.name == self.preview_title), on_click=lambda fp=p: self._preview(fp)).pack(fill="x")

        tk.Frame(body, width=1, bg=self.theme.border).pack(side="left", fill="y", padx=10)
        prev = tk.Frame(body, width=320, bg=self.theme.bg)
        prev.pack(side="right", fill="y", padx=(0, 16), pady=12)
        prev.pack_propagate(False)
        tk.Label(prev, text=self.preview_title or "preview", font=self.fonts.mono(9, True), bg=self.theme.bg, fg=self.theme.fg, anchor="w").pack(fill="x", pady=(0, 6))
        txt = tk.Text(prev, font=self.fonts.mono(8), bg=self.theme.bg_elevated, fg=self.theme.fg_muted, bd=0, highlightthickness=1, highlightbackground=self.theme.border, wrap="word")
        txt.pack(fill="both", expand=True)
        txt.insert("1.0", self.preview_text)
        txt.configure(state="disabled")

    def _cd(self, d: Path) -> None:
        self.cur_dir = d
        self.refresh()

    def _preview(self, p: Path) -> None:
        self.preview_title = p.name
        try:
            if p.suffix.lower() in (".txt", ".json", ".toml", ".cfg", ".yml", ".yaml", ".log", ".md", ".properties"):
                self.preview_text = p.read_text(encoding="utf-8", errors="replace")[:4000]
            else:
                self.preview_text = f"File: {p.name}\nSize: {format_bytes(p.stat().st_size)}\nPath: {p}"
        except Exception as exc:
            self.preview_text = f"Error: {exc}"
        self.refresh()
