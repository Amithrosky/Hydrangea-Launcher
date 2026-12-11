from __future__ import annotations
import threading
import tkinter as tk
from typing import Any, Callable, Dict, Optional

from hydrangea.auth import AuthManager
from hydrangea.catalog import CatalogManager
from hydrangea.commands import CommandEngine, CommandSuggestion
from hydrangea.config import ConfigManager
from hydrangea.logger import HydrangeaLogger
from hydrangea.runner import GameRunner
from hydrangea.ui.sheets import (
    AccountsSheet,
    BaseSheet,
    CatalogSheet,
    FilesSheet,
    HelpSheet,
    HomeSheet,
    InstancesSheet,
    MonitorSheet,
    ServersSheet,
    SettingsSheet,
    TourSheet,
    VersionsSheet,
)
from hydrangea.ui.theme import DARK_THEME, FontBook, THEMES, ThemePalette
from hydrangea.ui.widgets import AutocompletePopup, TheLine
from hydrangea.utils.system import get_os_name
from hydrangea.versions import VersionManager


# ===========================================================================
# 13. MAIN APP class
# ===========================================================================

class HydrangeaApp:
    SHEET_CLASSES = {
        "home": HomeSheet,
        "versions": VersionsSheet,
        "catalog": CatalogSheet,
        "instances": InstancesSheet,
        "accounts": AccountsSheet,
        "servers": ServersSheet,
        "files": FilesSheet,
        "monitor": MonitorSheet,
        "settings": SettingsSheet,
        "tour": TourSheet,
        "help": HelpSheet,
    }

    def __init__(self, config: ConfigManager, logger: HydrangeaLogger, auto_launch: Optional[str] = None) -> None:
        self.config, self.logger = config, logger
        self.versions = VersionManager(config, logger)
        self.auth = AuthManager(config, logger)
        self.catalog = CatalogManager(config, self.versions, logger)
        self.runner = GameRunner(config, self.versions, self.auth, logger)
        self.commands = CommandEngine(self)

        
        if get_os_name() == "windows":
            try:
                import ctypes

                ctypes.windll.shcore.SetProcessDpiAwareness(1)
            except Exception:
                pass

        self.root = tk.Tk()
        self.root.title("Hydrangea Launcher")
        self.root.geometry("1120x700")
        self.root.minsize(860, 540)

        self.theme: ThemePalette = THEMES.get(str(config.settings.get("theme", "dark")), DARK_THEME)
        self.fonts = FontBook(self.root)
        self.root.configure(bg=self.theme.bg)

        self.primary_route = "home"
        self.secondary_route: Optional[str] = None
        self.sheets: Dict[str, BaseSheet] = {}

        
        self.prog_frame = tk.Frame(self.root, bg=self.theme.bg_elevated, height=22)
        self.prog_lbl = tk.Label(self.prog_frame, text="", font=self.fonts.mono(8), bg=self.theme.bg_elevated, fg=self.theme.accent, anchor="w")
        self.prog_lbl.pack(side="left", padx=12)

        
        self.viewport = tk.Frame(self.root, bg=self.theme.bg, bd=0, highlightthickness=0)
        self.viewport.pack(fill="both", expand=True)

       
        self.line = TheLine(
            self.root, self.theme, self.fonts,
            on_execute=lambda cmd: self._exec_from_line(cmd),
            on_change=self._on_line_change,
            on_tab=self._on_line_tab,
            on_nav=self._on_line_nav,
            on_tab_click=self.open_sheet_route,
        )
        self.line.pack(side="bottom", fill="x")

      
        self.popup = AutocompletePopup(self.root, self.theme, self.fonts, on_pick=self._on_popup_pick)
        self.toast_lbl = tk.Label(
            self.root, text="", font=self.fonts.mono(9), bg=self.theme.bg_elevated, fg=self.theme.fg,
            padx=10, pady=4, bd=0, highlightthickness=1, highlightbackground=self.theme.accent,
        )
        self._toast_after_id: Optional[str] = None

       
        self.root.bind("<Control-k>", lambda _e: self._focus_line())
        self.root.bind("<Control-Tab>", lambda _e: self._cycle_tabs())
        self.root.bind("<Escape>", self._on_escape)
        self.root.bind("/", self._slash_focus)

        self.open_sheet_route("home")
        self._focus_line()
        self.root.after(40, self._pump_loop)

        if auto_launch:
            self.root.after(200, lambda: self.commands.execute(f"launch {auto_launch}"))

    def _pump_loop(self) -> None:
        self.logger.drain_ui()
        for sh in self.sheets.values():
            if isinstance(sh, MonitorSheet) and sh.winfo_ismapped():
                sh.sync_logs()
        self.root.after(40, self._pump_loop)

    def _focus_line(self) -> None:
        self.line.entry.focus_set()

    def _slash_focus(self, event) -> Optional[str]:
        if isinstance(event.widget, tk.Entry):
            return None
        self._focus_line()
        return "break"

    def _on_escape(self, _e=None) -> None:
        if self.popup.winfo_ismapped():
            self.popup.place_forget()
        elif self.secondary_route:
            self.disable_split()
        elif self.primary_route != "home":
            self.open_sheet_route("home")

    def _cycle_tabs(self) -> str:
        order = ["home", "versions", "catalog", "instances", "accounts", "servers", "files", "monitor", "settings"]
        idx = (order.index(self.primary_route) + 1) % len(order) if self.primary_route in order else 0
        self.open_sheet_route(order[idx])
        return "break"

    def _on_line_change(self, text: str) -> None:
        if not text.strip():
            self.popup.place_forget()
            self.line.hint_lbl.configure(text="")
            return
        items = self.commands.get_suggestions(text)
        if items:
            self.popup.update_items(items, self.theme)
            h = min(260, len(items) * 30 + 6)
            w = min(680, max(440, self.root.winfo_width() - 80))
            self.popup.place(x=12, y=self.root.winfo_height() - 40 - h, width=w, height=h)
            self.popup.lift()
            self.line.hint_lbl.configure(text="tab completes · enter runs")
        else:
            self.popup.place_forget()

    def _on_line_tab(self) -> None:
        if not self.popup.winfo_ismapped():
            self._on_line_change(self.line.var.get() or " ")
            return
        cur = self.popup.current()
        if cur:
            self.line.var.set(cur.command)
            self.line.entry.icursor("end")

    def _on_line_nav(self, delta: int) -> None:
        if self.popup.winfo_ismapped():
            self.popup.move(delta)

    def _on_popup_pick(self, item: CommandSuggestion) -> None:
        self.popup.place_forget()
        if item.command.endswith(" "):
            self.line.var.set(item.command)
            self.line.entry.icursor("end")
            self._focus_line()
        else:
            self.line.var.set("")
            self.commands.execute(item.command)

    def _exec_from_line(self, cmd: str) -> None:
        self.popup.place_forget()
        self.commands.execute(cmd, from_click=False)

    def show_sentence_toast(self, text: str, is_error: bool = False) -> None:
        if self._toast_after_id:
            self.root.after_cancel(self._toast_after_id)
        self.toast_lbl.configure(
            text=text if is_error else f"> {text}",
            bg=self.theme.bg_elevated,
            fg=self.theme.danger if is_error else self.theme.fg,
            highlightbackground=self.theme.danger if is_error else self.theme.accent,
        )
        self.toast_lbl.place(relx=1.0, y=self.root.winfo_height() - 48, x=-14, anchor="se")
        self.toast_lbl.lift()
        self._toast_after_id = self.root.after(2600, self.toast_lbl.place_forget)

    def _get_sheet(self, route: str) -> BaseSheet:
        base_route = route.split(":")[0]
        if base_route not in self.sheets:
            cls = self.SHEET_CLASSES.get(base_route, HomeSheet)
            self.sheets[base_route] = cls(self.viewport, self)
        sh = self.sheets[base_route]
        if ":" in route and isinstance(sh, CatalogSheet):
            sh.set_mode(route.split(":")[1])
        return sh

    def open_sheet_route(self, route: str) -> None:
        base = route.split(":")[0]
        self.primary_route = base
        self._get_sheet(route)
        self._render_viewport()

    def enable_split(self, second_route: str = "monitor") -> None:
        self.secondary_route = second_route.split(":")[0]
        self._get_sheet(self.secondary_route)
        self._render_viewport()

    def disable_split(self) -> None:
        self.secondary_route = None
        self._render_viewport()

    def close_focused_sheet(self) -> None:
        if self.secondary_route:
            self.disable_split()
        else:
            self.open_sheet_route("home")

    def _render_viewport(self) -> None:
        for child in self.viewport.winfo_children():
            child.pack_forget()
        s1 = self._get_sheet(self.primary_route)
        s1.refresh()
        if self.secondary_route and self.secondary_route != self.primary_route:
            s1.pack(side="left", fill="both", expand=True)
            sep = tk.Frame(self.viewport, width=1, bg=self.theme.border)
            sep.pack(side="left", fill="y")
            s2 = self._get_sheet(self.secondary_route)
            s2.refresh()
            s2.pack(side="left", fill="both", expand=True)
        else:
            s1.pack(fill="both", expand=True)

        tabs = [
            ("home", "home", self.primary_route == "home"),
            ("versions", "versions", self.primary_route == "versions"),
            ("catalog", "mods", self.primary_route == "catalog"),
            ("instances", "instances", self.primary_route == "instances"),
            ("accounts", "accounts", self.primary_route == "accounts"),
            ("servers", "servers", self.primary_route == "servers"),
            ("monitor", "monitor", self.primary_route == "monitor"),
            ("settings", "settings", self.primary_route == "settings"),
        ]
        self.line.update_tabs(tabs)

    def refresh_sheets(self) -> None:
        self._render_viewport()

    def trigger_catalog_search(self, query: str) -> None:
        sh = self._get_sheet("catalog")
        if isinstance(sh, CatalogSheet):
            sh.trigger_search(query)

    def apply_theme(self, theme_name: str) -> None:
        self.theme = THEMES.get(theme_name, DARK_THEME)
        self.root.configure(bg=self.theme.bg)
        self.viewport.configure(bg=self.theme.bg)
        self.prog_frame.configure(bg=self.theme.bg_elevated)
        self.prog_lbl.configure(bg=self.theme.bg_elevated, fg=self.theme.accent)
        self.line.apply_theme(self.theme)
        self.refresh_sheets()

    def _set_progress(self, label: str, done: int, total: int) -> None:
        if not self.prog_frame.winfo_ismapped():
            self.prog_frame.pack(side="bottom", fill="x", before=self.line)
        pct = int((done / max(1, total)) * 100)
        self.prog_lbl.configure(text=f"[task] {label}  {done}/{total} ({pct}%)")

    def _clear_progress(self) -> None:
        if self.prog_frame.winfo_ismapped():
            self.prog_frame.pack_forget()

    def run_bg(self, label: str, fn: Callable[[Callable[[str, int, int], None]], Any]) -> None:
        vpid = self.logger.register_process(label, "download")

        def progress_cb(item: str, done: int, total: int) -> None:
            self.logger.post_ui(lambda: self._set_progress(f"{label}: {item}", done, total))

        def _worker() -> None:
            try:
                self.logger.post_ui(lambda: self._set_progress(label, 0, 1))
                fn(progress_cb)
                self.logger.update_process(vpid, "exited", 0)
                self.logger.post_ui(lambda: (self._clear_progress(), self.show_sentence_toast(f"done: {label}"), self.refresh_sheets()))
            except Exception as exc:
                self.logger.update_process(vpid, "failed", 1)
                self.logger.log("task", "ERROR", f"{label} failed: {exc}")
                self.logger.post_ui(lambda: (self._clear_progress(), self.show_sentence_toast(f"error: {exc}", True), self.refresh_sheets()))

        threading.Thread(target=_worker, daemon=True).start()

    def launch_instance(self, server_override: Optional[str] = None) -> None:
        inst = self.config.get_active_instance()
        self.open_sheet_route("monitor")

        def progress_cb(item: str, done: int, total: int) -> None:
            self.logger.post_ui(lambda: self._set_progress(f"preparing {inst.name}: {item}", done, total))

        def on_start(pid: int) -> None:
            self._clear_progress()
            self.show_sentence_toast(f"launched {inst.name} (pid {pid})")
            if self.config.settings.get("hide_on_launch"):
                self.root.withdraw()
            self.refresh_sheets()

        def on_exit(rc: int) -> None:
            self._clear_progress()
            if self.config.settings.get("hide_on_launch"):
                self.root.deiconify()
            self.refresh_sheets()

        try:
            self.runner.launch_async(inst, server_override, progress_cb, on_start, on_exit)
        except Exception as exc:
            self._clear_progress()
            self.show_sentence_toast(str(exc), True)

    def run(self) -> None:
        self.root.mainloop()
