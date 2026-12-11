from __future__ import annotations
import tkinter as tk
from datetime import datetime
from typing import Callable, List, Optional, Tuple

from hydrangea.commands import CommandSuggestion
from hydrangea.ui.theme import FontBook, ThemePalette


class ScrollFrame(tk.Frame):
    def __init__(self, master: tk.Misc, theme: ThemePalette) -> None:
        super().__init__(master, bg=theme.bg, bd=0, highlightthickness=0)
        self.theme = theme
        self.canvas = tk.Canvas(self, bg=theme.bg, bd=0, highlightthickness=0, yscrollincrement=20)
        self.inner = tk.Frame(self.canvas, bg=theme.bg, bd=0, highlightthickness=0)
        self._wid = self.canvas.create_window((0, 0), window=self.inner, anchor="nw")
        self._track = tk.Canvas(self, width=3, bg=theme.bg, bd=0, highlightthickness=0)
        self._thumb = self._track.create_rectangle(0, 0, 3, 20, fill=theme.border_strong, outline="")
        self.canvas.pack(side="left", fill="both", expand=True)
        self._track.pack(side="right", fill="y")

        self.inner.bind("<Configure>", lambda _e: self._sync())
        self.canvas.bind("<Configure>", self._on_ccfg)
        self.canvas.bind("<Enter>", self._bind_w)
        self.canvas.bind("<Leave>", self._unbind_w)

    def _on_ccfg(self, e) -> None:
        self.canvas.itemconfigure(self._wid, width=e.width)
        self._sync()

    def _sync(self) -> None:
        if not self.canvas.winfo_exists():
            return
        self.canvas.configure(scrollregion=self.canvas.bbox("all"))
        f, l = self.canvas.yview()
        h = max(1, self._track.winfo_height())
        if l - f >= 0.999:
            self._track.coords(self._thumb, 0, 0, 3, 0)
        else:
            y0 = int(f * h)
            self._track.coords(self._thumb, 0, y0, 3, max(y0 + 16, int(l * h)))

    def _wheel(self, e) -> None:
        if not self.canvas.winfo_exists():
            return
        d = -3 if getattr(e, "num", 0) == 4 else 3 if getattr(e, "num", 0) == 5 else (-1 if e.delta > 0 else 1)
        self.canvas.yview_scroll(d, "units")
        self._sync()

    def _bind_w(self, _e=None) -> None:
        self.canvas.bind_all("<MouseWheel>", self._wheel)
        self.canvas.bind_all("<Button-4>", self._wheel)
        self.canvas.bind_all("<Button-5>", self._wheel)

    def _unbind_w(self, _e=None) -> None:
        self.canvas.unbind_all("<MouseWheel>")
        self.canvas.unbind_all("<Button-4>")
        self.canvas.unbind_all("<Button-5>")

    def scroll_to_bottom(self) -> None:
        self.canvas.update_idletasks()
        self.canvas.yview_moveto(1.0)
        self._sync()


class SheetHeader(tk.Frame):
    def __init__(self, master: tk.Misc, theme: ThemePalette, fonts: FontBook, badge: str, title: str, subtitle: str = "") -> None:
        super().__init__(master, bg=theme.bg, bd=0, highlightthickness=0)
        top = tk.Frame(self, bg=theme.bg)
        top.pack(fill="x", padx=18, pady=(10, 8))
        tk.Label(top, text=badge, font=fonts.mono(8, True), bg=theme.accent, fg=theme.accent_fg, padx=5, pady=1).pack(side="left", padx=(0, 8))
        tk.Label(top, text=title, font=fonts.mono(10, True), bg=theme.bg, fg=theme.fg).pack(side="left")
        if subtitle:
            tk.Label(top, text=f"  {subtitle}", font=fonts.mono(9), bg=theme.bg, fg=theme.fg_muted).pack(side="left")
        self.right_box = tk.Frame(top, bg=theme.bg)
        self.right_box.pack(side="right")
        tk.Frame(self, height=1, bg=theme.border).pack(fill="x")


class LumenButton(tk.Label):
    def __init__(
        self, master: tk.Misc, theme: ThemePalette, fonts: FontBook, text: str,
        command: Callable[[], None], accent: bool = False, danger: bool = False, padx: int = 10, pady: int = 4,
    ) -> None:
        bg = theme.accent if accent else theme.bg_elevated
        fg = theme.accent_fg if accent else (theme.danger if danger else theme.fg)
        bd_col = theme.accent if accent else (theme.danger if danger else theme.border)
        super().__init__(
            master, text=text, font=fonts.mono(9, accent), bg=bg, fg=fg,
            padx=padx, pady=pady, bd=0, highlightthickness=1, highlightbackground=bd_col, cursor="hand2",
        )
        self.bind("<Button-1>", lambda _e: command())
        self.bind("<Enter>", lambda _e: self.configure(bg=theme.accent if accent else theme.bg_hover))
        self.bind("<Leave>", lambda _e: self.configure(bg=bg))


class LumenRow(tk.Frame):
    def __init__(
        self, master: tk.Misc, theme: ThemePalette, fonts: FontBook,
        title: str, subtitle: str = "", right_text: str = "", selected: bool = False,
        on_click: Optional[Callable[[], None]] = None, on_double_click: Optional[Callable[[], None]] = None,
    ) -> None:
        bg = theme.selection_bg if selected else theme.bg
        fg = theme.selection_fg if selected else theme.fg
        sfg = theme.selection_fg if selected else theme.fg_muted
        super().__init__(master, bg=bg, bd=0, highlightthickness=0, cursor="hand2")
        ws: List[tk.Misc] = [self]
        l1 = tk.Label(self, text=title, font=fonts.mono(10, selected), bg=bg, fg=fg, anchor="w")
        l1.pack(side="left", padx=(10, 8), pady=5)
        ws.append(l1)
        if subtitle:
            l2 = tk.Label(self, text=subtitle, font=fonts.mono(9), bg=bg, fg=sfg, anchor="w")
            l2.pack(side="left", fill="x", expand=True, pady=5)
            ws.append(l2)
        if right_text:
            l3 = tk.Label(self, text=right_text, font=fonts.mono(9), bg=bg, fg=sfg, anchor="e")
            l3.pack(side="right", padx=(8, 10), pady=5)
            ws.append(l3)
        for w in ws:
            if on_click:
                w.bind("<Button-1>", lambda _e: on_click())
            if on_double_click:
                w.bind("<Double-Button-1>", lambda _e: on_double_click())
            if not selected:
                w.bind("<Enter>", lambda _e, targets=ws: [t.configure(bg=theme.bg_hover) for t in targets])
                w.bind("<Leave>", lambda _e, targets=ws: [t.configure(bg=bg) for t in targets])


class AutocompletePopup(tk.Frame):
    def __init__(self, master: tk.Misc, theme: ThemePalette, fonts: FontBook, on_pick: Callable[[CommandSuggestion], None]) -> None:
        super().__init__(master, bg=theme.bg_elevated, bd=0, highlightthickness=1, highlightbackground=theme.border_strong)
        self.theme, self.fonts, self.on_pick = theme, fonts, on_pick
        self.items: List[CommandSuggestion] = []
        self.idx = 0

    def update_items(self, items: List[CommandSuggestion], theme: ThemePalette) -> None:
        self.theme, self.items, self.idx = theme, items, 0
        self.configure(bg=theme.bg_elevated, highlightbackground=theme.border_strong)
        self._render()

    def move(self, delta: int) -> None:
        if self.items:
            self.idx = (self.idx + delta) % len(self.items)
            self._render()

    def current(self) -> Optional[CommandSuggestion]:
        return self.items[self.idx] if 0 <= self.idx < len(self.items) else None

    def _render(self) -> None:
        for w in self.winfo_children():
            w.destroy()
        for i, it in enumerate(self.items):
            sel = i == self.idx
            bg = self.theme.selection_bg if sel else self.theme.bg_elevated
            fg = self.theme.selection_fg if sel else self.theme.fg
            sfg = self.theme.selection_fg if sel else self.theme.fg_muted
            row = tk.Frame(self, bg=bg, cursor="hand2")
            row.pack(fill="x")
            a = tk.Label(row, text=it.command, font=self.fonts.mono(10, sel), bg=bg, fg=fg, width=24, anchor="w")
            a.pack(side="left", padx=(10, 8), pady=5)
            b = tk.Label(row, text=it.description, font=self.fonts.mono(9), bg=bg, fg=sfg, anchor="w")
            b.pack(side="left", fill="x", expand=True, pady=5)
            c = tk.Label(row, text=it.hint, font=self.fonts.mono(8), bg=bg, fg=sfg, anchor="e")
            c.pack(side="right", padx=(8, 10), pady=5)
            for w in (row, a, b, c):
                w.bind("<Button-1>", lambda _e, s=it: self.on_pick(s))


class TheLine(tk.Frame):
    def __init__(
        self, master: tk.Misc, theme: ThemePalette, fonts: FontBook,
        on_execute: Callable[[str], None], on_change: Callable[[str], None],
        on_tab: Callable[[], None], on_nav: Callable[[int], None], on_tab_click: Callable[[str], None],
    ) -> None:
        super().__init__(master, bg=theme.bg, bd=0, highlightthickness=0)
        self.theme, self.fonts = theme, fonts
        self._on_tab_click = on_tab_click
        self.top_line = tk.Frame(self, height=1, bg=theme.border)
        self.top_line.pack(fill="x")
        self.bar = tk.Frame(self, bg=theme.bg, height=38)
        self.bar.pack(fill="x")
        self.bar.pack_propagate(False)

        self.badge = tk.Label(self.bar, text=" > ", font=fonts.mono(10, True), bg=theme.accent, fg=theme.accent_fg, padx=3, pady=1)
        self.badge.pack(side="left", padx=(12, 8), pady=7)

        self.var = tk.StringVar()
        self.entry = tk.Entry(
            self.bar, textvariable=self.var, font=fonts.mono(10), bg=theme.bg, fg=theme.fg,
            insertbackground=theme.accent, insertwidth=2, bd=0, highlightthickness=0, relief="flat",
        )
        self.entry.pack(side="left", fill="x", expand=True, pady=7)

        self.hint_lbl = tk.Label(self.bar, text="", font=fonts.mono(9), bg=theme.bg, fg=theme.fg_dim)
        self.hint_lbl.pack(side="left", padx=(6, 10))
        self.tabs_box = tk.Frame(self.bar, bg=theme.bg)
        self.tabs_box.pack(side="right", padx=(0, 8))
        self.clock_lbl = tk.Label(self.bar, text=datetime.now().strftime("%H:%M"), font=fonts.mono(10), bg=theme.bg, fg=theme.fg_muted)
        self.clock_lbl.pack(side="right", padx=(6, 14))

        self.var.trace_add("write", lambda *_: on_change(self.var.get()))
        self.entry.bind("<Return>", lambda _e: self._submit(on_execute))
        self.entry.bind("<Tab>", lambda _e: (on_tab(), "break")[1])
        self.entry.bind("<Up>", lambda _e: (on_nav(-1), "break")[1])
        self.entry.bind("<Down>", lambda _e: (on_nav(1), "break")[1])
        self._tick()

    def _submit(self, cb: Callable[[str], None]) -> None:
        cmd = self.var.get().strip()
        self.var.set("")
        if cmd:
            cb(cmd)

    def _tick(self) -> None:
        self.clock_lbl.configure(text=datetime.now().strftime("%H:%M"))
        self.after(5000, self._tick)

    def update_tabs(self, tabs: List[Tuple[str, str, bool]]) -> None:
        for w in self.tabs_box.winfo_children():
            w.destroy()
        for i, (r, lbl, act) in enumerate(tabs, 1):
            c = tk.Label(self.tabs_box, text=f"{i:02d} {lbl}", font=self.fonts.mono(9, act), bg=self.theme.bg, fg=self.theme.fg if act else self.theme.fg_muted, padx=6, cursor="hand2")
            c.pack(side="left")
            c.bind("<Button-1>", lambda _e, rt=r: self._on_tab_click(rt))

    def apply_theme(self, theme: ThemePalette) -> None:
        self.theme = theme
        self.configure(bg=theme.bg)
        self.top_line.configure(bg=theme.border)
        self.bar.configure(bg=theme.bg)
        self.badge.configure(bg=theme.accent, fg=theme.accent_fg)
        self.entry.configure(bg=theme.bg, fg=theme.fg, insertbackground=theme.accent)
        self.hint_lbl.configure(bg=theme.bg, fg=theme.fg_dim)
        self.tabs_box.configure(bg=theme.bg)
        self.clock_lbl.configure(bg=theme.bg, fg=theme.fg_muted)
