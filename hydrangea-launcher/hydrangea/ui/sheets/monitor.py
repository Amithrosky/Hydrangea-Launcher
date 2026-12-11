from __future__ import annotations
import tkinter as tk
from typing import TYPE_CHECKING

from hydrangea.ui.sheets.base import BaseSheet
from hydrangea.ui.widgets import LumenButton, SheetHeader

if TYPE_CHECKING:
    from hydrangea.app import HydrangeaApp


class MonitorSheet(BaseSheet):
    route, label, badge = "monitor", "monitor", "07"

    def __init__(self, master: tk.Misc, app: "HydrangeaApp") -> None:
        super().__init__(master, app)
        self.filter_lvl = "ALL"
        self.last_count = -1
        self.refresh()

    def refresh(self) -> None:
        for w in self.winfo_children():
            w.destroy()
        self.configure(bg=self.theme.bg)
        procs = self.app.logger.get_processes()
        running_cnt = sum(1 for p in procs if p.state == "running")

        hdr = SheetHeader(self, self.theme, self.fonts, self.badge, "monitor.", f"uptime {int(self.app.logger.uptime_s)}s · {running_cnt} running")
        hdr.pack(fill="x")
        if self.app.runner.is_running():
            LumenButton(hdr.right_box, self.theme, self.fonts, "kill mc", lambda: self.app.commands.execute("kill", True), danger=True).pack(side="left", padx=(0, 6))
        LumenButton(hdr.right_box, self.theme, self.fonts, "clear", lambda: self.app.commands.execute("clear", True)).pack(side="left")

        body = tk.Frame(self, bg=self.theme.bg)
        body.pack(fill="both", expand=True, padx=18, pady=10)

        # Process table
        tk.Label(body, text="PID    NAME                  STATE      TIME      MEM", font=self.fonts.mono(8, True), bg=self.theme.bg, fg=self.theme.fg_muted, anchor="w").pack(fill="x")
        tk.Frame(body, height=1, bg=self.theme.border).pack(fill="x", pady=(2, 4))
        for p in procs[:5]:
            line = f"{p.pid:<6} {p.name[:20]:<21} {p.state:<10} {p.elapsed_s:>5.1f}s   {p.memory_mb} MB"
            tk.Label(body, text=line, font=self.fonts.mono(9), bg=self.theme.bg, fg=self.theme.accent if p.state == "running" else self.theme.fg, anchor="w").pack(fill="x")

        # Filter bar
        fbar = tk.Frame(body, bg=self.theme.bg)
        fbar.pack(fill="x", pady=(10, 4))
        tk.Label(fbar, text="kernel & game log:", font=self.fonts.mono(8, True), bg=self.theme.bg, fg=self.theme.fg_muted).pack(side="left", padx=(0, 8))
        for lvl in ("ALL", "KERNEL", "GAME", "WARN", "ERROR"):
            LumenButton(fbar, self.theme, self.fonts, lvl, lambda l=lvl: self._set_filter(l), accent=(self.filter_lvl == lvl), padx=6, pady=2).pack(side="left", padx=(0, 4))

        self.log_box = tk.Text(body, font=self.fonts.mono(9), bg=self.theme.bg_elevated, fg=self.theme.fg, bd=0, highlightthickness=1, highlightbackground=self.theme.border, wrap="none")
        self.log_box.pack(fill="both", expand=True)
        self.log_box.tag_configure("ERROR", foreground=self.theme.danger)
        self.log_box.tag_configure("WARN", foreground=self.theme.warn)
        self.log_box.tag_configure("KERNEL", foreground=self.theme.accent)
        self.log_box.tag_configure("INFO", foreground=self.theme.fg_muted)
        self.log_box.tag_configure("GAME", foreground=self.theme.fg)
        self.sync_logs()

    def _set_filter(self, lvl: str) -> None:
        self.filter_lvl = lvl
        self.last_count = -1
        self.refresh()

    def sync_logs(self) -> None:
        if not hasattr(self, "log_box") or not self.log_box.winfo_exists():
            return
        entries = self.app.logger.get_entries(self.filter_lvl)
        if len(entries) == self.last_count:
            return
        self.last_count = len(entries)
        self.log_box.configure(state="normal")
        self.log_box.delete("1.0", "end")
        for e in entries[-250:]:
            self.log_box.insert("end", f"[{e.uptime_s:6.2f}] [{e.source}] {e.message}\n", e.level)
        self.log_box.see("end")
        self.log_box.configure(state="disabled")
