from __future__ import annotations
import threading
import tkinter as tk
import webbrowser
from pathlib import Path
from tkinter import filedialog
from typing import TYPE_CHECKING, Optional

from hydrangea.ui.sheets.base import BaseSheet
from hydrangea.ui.widgets import LumenButton, LumenRow, ScrollFrame, SheetHeader
from hydrangea.utils.skin import render_skin_front_rows

if TYPE_CHECKING:
    from hydrangea.app import HydrangeaApp


class AccountsSheet(BaseSheet):
    route, label, badge = "accounts", "accounts", "04"

    def __init__(self, master: tk.Misc, app: "HydrangeaApp") -> None:
        super().__init__(master, app)
        self.off_var = tk.StringVar()
        self.ygg_url = tk.StringVar(value="https://authserver.ely.by/api/authlib-injector")
        self.ygg_user = tk.StringVar()
        self.ygg_pass = tk.StringVar()
        self.ms_status = ""
        self._skin_img: Optional[tk.PhotoImage] = None
        self.refresh()

    def refresh(self) -> None:
        for w in self.winfo_children():
            w.destroy()
        self.configure(bg=self.theme.bg)
        acc = self.app.config.get_active_account()
        SheetHeader(self, self.theme, self.fonts, self.badge, "accounts.", f"signed in as {acc.username} ({acc.type})").pack(fill="x")

        body = tk.Frame(self, bg=self.theme.bg)
        body.pack(fill="both", expand=True, padx=18, pady=12)

        # Left column: Skin Preview + Account List
        left = tk.Frame(body, bg=self.theme.bg)
        left.pack(side="left", fill="both", expand=True, padx=(0, 14))

        preview = tk.Frame(left, bg=self.theme.bg_elevated, highlightthickness=1, highlightbackground=self.theme.border)
        preview.pack(fill="x", pady=(0, 12))
        skin_rows = render_skin_front_rows(Path(acc.skin_path) if acc.skin_path else None, self.theme.bg_elevated, scale=3)
        img = tk.PhotoImage(width=48, height=96)
        img.put(" ".join(skin_rows))
        self._skin_img = img
        tk.Label(preview, image=img, bg=self.theme.bg_elevated).pack(side="left", padx=14, pady=10)

        meta = tk.Frame(preview, bg=self.theme.bg_elevated)
        meta.pack(side="left", fill="x", expand=True, pady=10)
        tk.Label(meta, text=acc.username, font=self.fonts.mono(12, True), bg=self.theme.bg_elevated, fg=self.theme.fg, anchor="w").pack(fill="x")
        tk.Label(meta, text=f"type: {acc.type} · uuid: {acc.uuid}", font=self.fonts.mono(8), bg=self.theme.bg_elevated, fg=self.theme.fg_muted, anchor="w").pack(fill="x", pady=(2, 8))
        btn_row = tk.Frame(meta, bg=self.theme.bg_elevated)
        btn_row.pack(anchor="w")
        LumenButton(btn_row, self.theme, self.fonts, "load skin .png", self._pick_skin, padx=8, pady=3).pack(side="left", padx=(0, 6))
        if acc.type == "microsoft":
            LumenButton(btn_row, self.theme, self.fonts, "upload to mojang", self._upload_skin, accent=True, padx=8, pady=3).pack(side="left")

        sf = ScrollFrame(left, self.theme)
        sf.pack(fill="both", expand=True)
        for aid, a in self.app.config.accounts.items():
            sel = aid == acc.id
            LumenRow(sf.inner, self.theme, self.fonts, a.username, f"{a.type} · {a.uuid[:8]}", "ACTIVE" if sel else "switch", selected=sel, on_click=lambda un=a.username: self.app.commands.execute(f"login offline {un}" if a.type == "offline" else f"set account {un}", True)).pack(fill="x")

       
        right = tk.Frame(body, width=290, bg=self.theme.bg)
        right.pack(side="right", fill="y")
        right.pack_propagate(False)

        tk.Label(right, text="offline / local profile", font=self.fonts.mono(9, True), bg=self.theme.bg, fg=self.theme.fg, anchor="w").pack(fill="x")
        r1 = tk.Frame(right, bg=self.theme.bg)
        r1.pack(fill="x", pady=(4, 14))
        tk.Entry(r1, textvariable=self.off_var, font=self.fonts.mono(9), bg=self.theme.bg_elevated, fg=self.theme.fg, insertbackground=self.theme.accent, bd=0, highlightthickness=1, highlightbackground=self.theme.border).pack(side="left", fill="x", expand=True, ipady=4, padx=(0, 6))
        LumenButton(r1, self.theme, self.fonts, "add", lambda: self._add_offline(), accent=True).pack(side="left")

        tk.Label(right, text="microsoft oauth2 (device code)", font=self.fonts.mono(9, True), bg=self.theme.bg, fg=self.theme.fg, anchor="w").pack(fill="x")
        LumenButton(right, self.theme, self.fonts, "sign in with microsoft", self._start_ms_login).pack(fill="x", pady=(4, 4))
        if self.ms_status:
            tk.Label(right, text=self.ms_status, font=self.fonts.mono(8), bg=self.theme.bg, fg=self.theme.accent, wraplength=280, justify="left").pack(fill="x", pady=(2, 8))

        tk.Frame(right, height=1, bg=self.theme.border).pack(fill="x", pady=10)
        tk.Label(right, text="yggdrasil / ely.by / authlib-injector", font=self.fonts.mono(9, True), bg=self.theme.bg, fg=self.theme.fg, anchor="w").pack(fill="x")
        for lbl, var, show in [("server url:", self.ygg_url, ""), ("email/user:", self.ygg_user, ""), ("password:", self.ygg_pass, "*")]:
            tk.Label(right, text=lbl, font=self.fonts.mono(8), bg=self.theme.bg, fg=self.theme.fg_muted, anchor="w").pack(fill="x", pady=(4, 1))
            tk.Entry(right, textvariable=var, show=show, font=self.fonts.mono(9), bg=self.theme.bg_elevated, fg=self.theme.fg, insertbackground=self.theme.accent, bd=0, highlightthickness=1, highlightbackground=self.theme.border).pack(fill="x", ipady=3)
        LumenButton(right, self.theme, self.fonts, "login yggdrasil", self._login_ygg, accent=True).pack(fill="x", pady=(8, 0))

    def _add_offline(self) -> None:
        u = self.off_var.get().strip()
        if u:
            self.off_var.set("")
            self.app.commands.execute(f"login offline {u}", True)

    def _login_ygg(self) -> None:
        u, p, url = self.ygg_user.get().strip(), self.ygg_pass.get(), self.ygg_url.get().strip()
        if u and p and url:
            self.ygg_pass.set("")
            self.app.run_bg("yggdrasil login", lambda _cb: self.app.auth.login_yggdrasil(url, u, p))

    def _start_ms_login(self) -> None:
        cid = str(self.app.config.settings.get("ms_client_id", "")).strip()
        if not cid:
            self.ms_status = "Set Azure Client ID in Settings -> Auth or via 'set auth.ms_client_id <id>'"
            self.refresh()
            return

        def _work() -> None:
            try:
                dc = self.app.auth.start_microsoft_device_code(cid)
                msg = f"Open {dc['verification_uri']} and enter code: {dc['user_code']}"
                self.app.logger.post_ui(lambda: self._set_ms_status(msg))
                webbrowser.open(dc["verification_uri"])
                self.app.auth.poll_microsoft_device_code(cid, dc["device_code"], int(dc.get("interval", 5)), lambda s: self.app.logger.post_ui(lambda: self._set_ms_status(s)))
                self.app.logger.post_ui(lambda: (self._set_ms_status("Signed in!"), self.app.refresh_sheets()))
            except Exception as exc:
                self.app.logger.post_ui(lambda: self._set_ms_status(f"Error: {exc}"))

        threading.Thread(target=_work, daemon=True).start()

    def _set_ms_status(self, txt: str) -> None:
        self.ms_status = txt
        self.refresh()

    def _pick_skin(self) -> None:
        p = filedialog.askopenfilename(title="Select 64x64 Skin PNG", filetypes=[("PNG images", "*.png")])
        if p:
            self.app.auth.set_local_skin(self.app.config.get_active_account(), Path(p))
            self.refresh()

    def _upload_skin(self) -> None:
        p = filedialog.askopenfilename(title="Select 64x64 Skin PNG to Upload", filetypes=[("PNG images", "*.png")])
        if p:
            acc = self.app.config.get_active_account()
            self.app.run_bg("upload skin", lambda _cb: self.app.auth.upload_mojang_skin(acc, Path(p)))
