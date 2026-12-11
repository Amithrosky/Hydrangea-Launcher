from __future__ import annotations
import threading
import tkinter as tk
from pathlib import Path
from typing import TYPE_CHECKING, Any, Dict, List

from hydrangea.nbt import read_servers_dat, write_servers_dat
from hydrangea.server_ping import ping_minecraft_server
from hydrangea.ui.sheets.base import BaseSheet
from hydrangea.ui.widgets import LumenButton, ScrollFrame, SheetHeader

if TYPE_CHECKING:
    from hydrangea.app import HydrangeaApp


class ServersSheet(BaseSheet):
    route, label, badge = "servers", "servers", "05"

    def __init__(self, master: tk.Misc, app: "HydrangeaApp") -> None:
        super().__init__(master, app)
        self.name_var = tk.StringVar()
        self.ip_var = tk.StringVar()
        self.pings: Dict[str, Any] = {}
        self.refresh()

    def _dat_path(self) -> Path:
        return self.app.config.get_instance_dir() / "servers.dat"

    def refresh(self) -> None:
        for w in self.winfo_children():
            w.destroy()
        self.configure(bg=self.theme.bg)
        inst = self.app.config.get_active_instance()
        servers = read_servers_dat(self._dat_path())

        hdr = SheetHeader(self, self.theme, self.fonts, self.badge, "servers.", f"{inst.name}/servers.dat ({len(servers)})")
        hdr.pack(fill="x")
        LumenButton(hdr.right_box, self.theme, self.fonts, "ping all", lambda: self._ping_all(servers)).pack(side="left")

        body = tk.Frame(self, bg=self.theme.bg)
        body.pack(fill="both", expand=True, padx=18, pady=12)

        add = tk.Frame(body, bg=self.theme.bg)
        add.pack(fill="x", pady=(0, 12))
        tk.Label(add, text="name:", font=self.fonts.mono(9), bg=self.theme.bg, fg=self.theme.fg_muted).pack(side="left")
        tk.Entry(add, textvariable=self.name_var, font=self.fonts.mono(9), bg=self.theme.bg_elevated, fg=self.theme.fg, insertbackground=self.theme.accent, bd=0, highlightthickness=1, highlightbackground=self.theme.border, width=16).pack(side="left", padx=(6, 10), ipady=3)
        tk.Label(add, text="address:", font=self.fonts.mono(9), bg=self.theme.bg, fg=self.theme.fg_muted).pack(side="left")
        tk.Entry(add, textvariable=self.ip_var, font=self.fonts.mono(9), bg=self.theme.bg_elevated, fg=self.theme.fg, insertbackground=self.theme.accent, bd=0, highlightthickness=1, highlightbackground=self.theme.border, width=22).pack(side="left", padx=(6, 10), ipady=3)
        LumenButton(add, self.theme, self.fonts, "+ add server", lambda: self._add(servers), accent=True).pack(side="left")

        sf = ScrollFrame(body, self.theme)
        sf.pack(fill="both", expand=True)
        for idx, srv in enumerate(servers):
            ip = srv.get("ip", "")
            pr = self.pings.get(ip)
            status_txt = f"{pr.players_online}/{pr.players_max} · {pr.latency_ms}ms" if (pr and pr.online) else ("offline" if pr else "not pinged")
            motd = pr.motd if (pr and pr.online and pr.motd) else ip

            row = tk.Frame(sf.inner, bg=self.theme.bg, highlightthickness=1, highlightbackground=self.theme.border)
            row.pack(fill="x", pady=(0, 6))
            lt = tk.Frame(row, bg=self.theme.bg)
            lt.pack(side="left", fill="x", expand=True, padx=10, pady=7)
            tk.Label(lt, text=f"{srv.get('name', 'Server')}  [{ip}]", font=self.fonts.mono(10, True), bg=self.theme.bg, fg=self.theme.fg, anchor="w").pack(fill="x")
            tk.Label(lt, text=motd, font=self.fonts.mono(8), bg=self.theme.bg, fg=self.theme.fg_muted, anchor="w").pack(fill="x")
            rt = tk.Frame(row, bg=self.theme.bg)
            rt.pack(side="right", padx=10)
            tk.Label(rt, text=status_txt, font=self.fonts.mono(8), bg=self.theme.bg, fg=self.theme.accent if (pr and pr.online) else self.theme.fg_dim).pack(side="left", padx=(0, 8))
            LumenButton(rt, self.theme, self.fonts, "connect", lambda addr=ip: self.app.commands.execute(f"launch --server {addr}", True), accent=True, padx=8, pady=3).pack(side="left", padx=(0, 4))
            LumenButton(rt, self.theme, self.fonts, "del", lambda i=idx, s=servers: self._remove(s, i), danger=True, padx=7, pady=3).pack(side="left")

    def _add(self, servers: List[Dict[str, Any]]) -> None:
        ip = self.ip_var.get().strip()
        if not ip:
            return
        name = self.name_var.get().strip() or ip
        servers.append({"name": name, "ip": ip})
        write_servers_dat(self._dat_path(), servers)
        self.name_var.set("")
        self.ip_var.set("")
        self.app.show_sentence_toast(f"added server {ip}")
        self.refresh()

    def _remove(self, servers: List[Dict[str, Any]], idx: int) -> None:
        servers.pop(idx)
        write_servers_dat(self._dat_path(), servers)
        self.refresh()

    def _ping_all(self, servers: List[Dict[str, Any]]) -> None:
        def _work() -> None:
            for s in servers:
                ip = s.get("ip", "")
                if ip:
                    res = ping_minecraft_server(ip)
                    self.app.logger.post_ui(lambda a=ip, r=res: (self.pings.__setitem__(a, r), self.refresh()))

        threading.Thread(target=_work, daemon=True).start()
