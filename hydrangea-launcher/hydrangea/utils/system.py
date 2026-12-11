from __future__ import annotations
import os
import platform
import re
import subprocess
from pathlib import Path
from typing import Any, Dict, List, Optional


def get_os_name() -> str:
    s = platform.system().lower()
    if s == "windows":
        return "windows"
    if s == "darwin":
        return "osx"
    return "linux"


def get_arch_name() -> str:
    m = platform.machine().lower()
    if m in ("arm64", "aarch64"):
        return "arm64"
    if m in ("x86_64", "amd64"):
        return "x86_64"
    if m in ("i386", "i686", "x86"):
        return "x86"
    return m or "x86_64"


def get_cp_sep() -> str:
    return ";" if get_os_name() == "windows" else ":"


def get_win_flags() -> int:
    return getattr(subprocess, "CREATE_NO_WINDOW", 0) if get_os_name() == "windows" else 0


def get_system_ram_mb() -> int:
    os_name = get_os_name()
    try:
        if os_name == "linux":
            with open("/proc/meminfo", "r", encoding="utf-8") as f:
                for line in f:
                    if line.startswith("MemTotal:"):
                        return max(1024, int(line.split()[1]) // 1024)
        elif os_name == "osx":
            out = subprocess.check_output(["sysctl", "-n", "hw.memsize"], text=True).strip()
            return max(1024, int(out) // (1024 * 1024))
        elif os_name == "windows":
            import ctypes

            class MEMSTAT(ctypes.Structure):
                _fields_ = [
                    ("dwLength", ctypes.c_ulong), ("dwMemoryLoad", ctypes.c_ulong),
                    ("ullTotalPhys", ctypes.c_ulonglong), ("ullAvailPhys", ctypes.c_ulonglong),
                    ("ullTotalPageFile", ctypes.c_ulonglong), ("ullAvailPageFile", ctypes.c_ulonglong),
                    ("ullTotalVirtual", ctypes.c_ulonglong), ("ullAvailVirtual", ctypes.c_ulonglong),
                    ("ullAvailExtendedVirtual", ctypes.c_ulonglong),
                ]

            st = MEMSTAT()
            st.dwLength = ctypes.sizeof(MEMSTAT)
            if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(st)):
                return max(1024, st.ullTotalPhys // (1024 * 1024))
    except Exception:
        pass
    return 8192


def check_rules(rules: Optional[List[Dict[str, Any]]], features: Optional[Dict[str, bool]] = None) -> bool:
    if not rules:
        return True
    features = features or {}
    os_name = get_os_name()
    arch = get_arch_name()
    os_ver = platform.release()
    allowed = False
    for rule in rules:
        ok = True
        os_r = rule.get("os")
        if os_r:
            if "name" in os_r and os_r["name"] != os_name:
                ok = False
            if ok and "arch" in os_r:
                ra = os_r["arch"]
                if ra == "x86" and arch not in ("x86", "x86_64"):
                    ok = False
                elif ra != "x86" and ra != arch:
                    ok = False
            if ok and "version" in os_r:
                try:
                    if not re.search(os_r["version"], os_ver):
                        ok = False
                except re.error:
                    pass
        feat_r = rule.get("features")
        if ok and feat_r:
            for fk, fv in feat_r.items():
                if bool(features.get(fk, False)) != bool(fv):
                    ok = False
                    break
        if ok:
            allowed = rule.get("action", "allow") == "allow"
    return allowed


def format_bytes(n: int) -> str:
    val = float(n)
    for unit in ("B", "KB", "MB", "GB"):
        if val < 1024.0 or unit == "GB":
            return f"{int(val)} {unit}" if unit == "B" else f"{val:.1f} {unit}"
        val /= 1024.0
    return f"{val:.1f} GB"


def open_folder_native(path: Path) -> None:
    path.mkdir(parents=True, exist_ok=True)
    os_name = get_os_name()
    if os_name == "windows":
        os.startfile(str(path))
    elif os_name == "osx":
        subprocess.Popen(["open", str(path)])
    else:
        subprocess.Popen(["xdg-open", str(path)])
