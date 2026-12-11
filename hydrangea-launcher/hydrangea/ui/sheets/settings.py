from __future__ import annotations
import platform
import tkinter as tk
from typing import TYPE_CHECKING, Callable

from hydrangea.constants import APP_VERSION
from hydrangea.java_runtime import discover_java_runtimes
from hydrangea.ui.sheets.base import BaseSheet
from hydrangea.ui.widgets import LumenButton, LumenRow, ScrollFrame, SheetHeader
from hydrangea.utils.system import open_folder_native

if TYPE_CHECKING:
    from hydrangea.app import HydrangeaApp


class SettingsSheet(BaseSheet):
    route, label, badge = "settings", "settings", "08"

    def __init__(self, master: tk.Misc, app: "HydrangeaApp") -> None:
        super().__init__(master, app)
        self.cat = "java"
        self.refresh()

    def refresh(self) -> None:
        for w in self.winfo_children():
            w.destroy()
        self.configure(bg=self.theme.bg)
        SheetHeader(self, self.theme, self.fonts, self.badge, "settings.", "every click writes its sentence").pack(fill="x")

        body = tk.Frame(self, bg=self.theme.bg)
        body.pack(fill="both", expand=True)
        side = tk.Frame(body, width=165, bg=self.theme.bg)
        side.pack(side="left", fill="y", padx=(14, 0), pady=12)
        side.pack_propagate(False)
        for c in ("java", "game", "display", "appearance", "versions", "auth", "storage", "about"):
            sel = self.cat == c
            b = tk.Label(side, text=c, font=self.fonts.mono(9, sel), bg=self.theme.selection_bg if sel else self.theme.bg, fg=self.theme.selection_fg if sel else self.theme.fg_muted, anchor="w", padx=10, pady=6, cursor="hand2")
            b.pack(fill="x")
            b.bind("<Button-1>", lambda _e, cc=c: (setattr(self, "cat", cc), self.refresh()))

        tk.Frame(body, width=1, bg=self.theme.border).pack(side="left", fill="y", padx=12)
        right = ScrollFrame(body, self.theme)
        right.pack(side="left", fill="both", expand=True, padx=(0, 18), pady=12)
        p = right.inner
        tk.Label(p, text=f"{self.cat}.", font=self.fonts.mono(18, True), bg=self.theme.bg, fg=self.theme.fg, anchor="w").pack(fill="x", pady=(0, 12))
        s = self.app.config.settings

        def row(lbl: str, desc: str, ctrl_builder: Callable[[tk.Frame], None]) -> None:
            r = tk.Frame(p, bg=self.theme.bg)
            r.pack(fill="x", pady=6)
            tk.Label(r, text=lbl, font=self.fonts.mono(9, True), bg=self.theme.bg, fg=self.theme.fg, width=18, anchor="w").pack(side="left")
            tk.Label(r, text=desc, font=self.fonts.mono(8), bg=self.theme.bg, fg=self.theme.fg_muted, anchor="w").pack(side="left", fill="x", expand=True)
            box = tk.Frame(r, bg=self.theme.bg)
            box.pack(side="right")
            ctrl_builder(box)

        if self.cat == "java":
            rts = discover_java_runtimes(self.app.config.runtime_dir)
            row("active path", "runtime selected for launch", lambda b: tk.Label(b, text=str(s.get("java_path", "auto"))[-34:], font=self.fonts.mono(8), bg=self.theme.bg, fg=self.theme.accent).pack())
            row("auto-select", "pick matching JDK per MC version", lambda b: LumenButton(b, self.theme, self.fonts, "set auto", lambda: self.app.commands.execute("set java.path auto", True)).pack())
            row("install temurin", "download Adoptium OpenJDK", lambda b: [LumenButton(b, self.theme, self.fonts, f"jdk {m}", lambda mj=m: self.app.commands.execute(f"install java {mj}", True), padx=8, pady=3).pack(side="left", padx=3) for m in (8, 17, 21)])
            tk.Label(p, text=f"detected runtimes ({len(rts)}):", font=self.fonts.mono(8), bg=self.theme.bg, fg=self.theme.fg_dim, anchor="w").pack(fill="x", pady=(10, 4))
            for rt in rts:
                LumenRow(p, self.theme, self.fonts, f"Java {rt.major} ({rt.vendor})", rt.version_str, "use", selected=(s.get("java_path") == rt.path), on_click=lambda path=rt.path: self.app.commands.execute(f'set java.path "{path}"', True)).pack(fill="x")

        elif self.cat == "game":
            row("max memory", f"current: {s.get('ram_mb')} MB", lambda b: [LumenButton(b, self.theme, self.fonts, f"{mb//1024}G", lambda v=mb: self.app.commands.execute(f"set game.ram {v}", True), accent=(s.get("ram_mb") == mb), padx=8, pady=3).pack(side="left", padx=2) for mb in (2048, 4096, 6144, 8192)])
            row("hide on launch", "minimize Hydrangea while playing", lambda b: LumenButton(b, self.theme, self.fonts, "true" if s.get("hide_on_launch") else "false", lambda: self.app.commands.execute(f"set game.hide_on_launch {str(not s.get('hide_on_launch')).lower()}", True), accent=bool(s.get("hide_on_launch"))).pack())
            jvm_v = tk.StringVar(value=str(s.get("jvm_args", "")))
            tk.Label(p, text="jvm arguments:", font=self.fonts.mono(8), bg=self.theme.bg, fg=self.theme.fg_muted, anchor="w").pack(fill="x", pady=(10, 4))
            tk.Entry(p, textvariable=jvm_v, font=self.fonts.mono(9), bg=self.theme.bg_elevated, fg=self.theme.fg, insertbackground=self.theme.accent, bd=0, highlightthickness=1, highlightbackground=self.theme.border).pack(fill="x", ipady=4, pady=(0, 6))
            LumenButton(p, self.theme, self.fonts, "apply jvm args", lambda: self.app.commands.execute(f'set game.jvm_args "{jvm_v.get()}"', True), accent=True).pack(anchor="e")

        elif self.cat == "display":
            cur = f"{s.get('width')}x{s.get('height')}" if s.get("custom_resolution") else "auto"
            row("resolution", f"current: {cur}", lambda b: [LumenButton(b, self.theme, self.fonts, r, lambda rr=r: self.app.commands.execute(f"set game.resolution {rr}", True), accent=(cur == r), padx=7, pady=3).pack(side="left", padx=2) for r in ("auto", "1280x720", "1920x1080")])
            row("fullscreen", "launch in fullscreen mode", lambda b: LumenButton(b, self.theme, self.fonts, "true" if s.get("fullscreen") else "false", lambda: self.app.commands.execute(f"set game.fullscreen {str(not s.get('fullscreen')).lower()}", True), accent=bool(s.get("fullscreen"))).pack())

        elif self.cat == "appearance":
            cur_t = s.get("theme", "dark")
            row("theme", "dark (lumen void) or light (paper)", lambda b: [LumenButton(b, self.theme, self.fonts, t, lambda tt=t: self.app.commands.execute(f"set appearance.theme {tt}", True), accent=(cur_t == t), padx=10, pady=3).pack(side="left", padx=3) for t in ("dark", "light")])

        elif self.cat == "versions":
            row("snapshots", "include development snapshots", lambda b: LumenButton(b, self.theme, self.fonts, "on" if s.get("show_snapshots") else "off", lambda: self.app.commands.execute(f"set versions.snapshots {str(not s.get('show_snapshots')).lower()}", True), accent=bool(s.get("show_snapshots"))).pack())
            row("historical", "include old_beta / old_alpha", lambda b: LumenButton(b, self.theme, self.fonts, "on" if s.get("show_historical") else "off", lambda: self.app.commands.execute(f"set versions.historical {str(not s.get('show_historical')).lower()}", True), accent=bool(s.get("show_historical"))).pack())

        elif self.cat == "auth":
            cid_v = tk.StringVar(value=str(s.get("ms_client_id", "")))
            tk.Label(p, text="Azure OAuth2 Client ID (for Microsoft login):", font=self.fonts.mono(8), bg=self.theme.bg, fg=self.theme.fg_muted, anchor="w").pack(fill="x")
            tk.Entry(p, textvariable=cid_v, font=self.fonts.mono(9), bg=self.theme.bg_elevated, fg=self.theme.fg, insertbackground=self.theme.accent, bd=0, highlightthickness=1, highlightbackground=self.theme.border).pack(fill="x", ipady=4, pady=6)
            LumenButton(p, self.theme, self.fonts, "save client id", lambda: self.app.commands.execute(f"set auth.ms_client_id {cid_v.get().strip()}", True), accent=True).pack(anchor="e")

        elif self.cat == "storage":
            row("root folder", str(self.app.config.root_dir), lambda b: LumenButton(b, self.theme, self.fonts, "open", lambda: open_folder_native(self.app.config.root_dir)).pack())
            row("verify active", "check SHA-1 of libraries & assets", lambda b: LumenButton(b, self.theme, self.fonts, "verify", lambda: self.app.commands.execute("verify", True)).pack())

        elif self.cat == "about":
            for k, v in [("launcher", f"Hydrangea {APP_VERSION}"), ("design", "Lumen OS ('Verb') UI"), ("runtime", f"Python {platform.python_version()} / Tkinter"), ("os", f"{platform.system()} {platform.machine()}")]:
                row(k, "", lambda b, val=v: tk.Label(b, text=val, font=self.fonts.mono(9), bg=self.theme.bg, fg=self.theme.fg).pack())
