from __future__ import annotations
import re
import shlex
import subprocess
import threading
import zipfile
from datetime import datetime
from pathlib import Path
from typing import List, Optional

from hydrangea.auth import AuthManager
from hydrangea.config import Account, ConfigManager, Instance
from hydrangea.constants import APP_NAME, APP_VERSION
from hydrangea.java_runtime import discover_java_runtimes, required_java_major, select_best_java
from hydrangea.logger import HydrangeaLogger
from hydrangea.server_ping import parse_host_port
from hydrangea.utils.system import check_rules, get_cp_sep, get_os_name, get_win_flags
from hydrangea.versions import VersionManager, maven_name_to_path


# ===========================================================================
# 9. GAME RUNNER & CRASH DETECTOR
# ===========================================================================

class GameRunner:
    def __init__(self, config: ConfigManager, versions: VersionManager, auth: AuthManager, logger: HydrangeaLogger) -> None:
        self.config, self.versions, self.auth, self.logger = config, versions, auth, logger
        self._proc: Optional[subprocess.Popen] = None
        self._vpid: Optional[int] = None
        self._lock = threading.Lock()

    def is_running(self) -> bool:
        with self._lock:
            return self._proc is not None and self._proc.poll() is None

    def kill_game(self) -> bool:
        with self._lock:
            if self._proc and self._proc.poll() is None:
                self._proc.terminate()
                self.logger.log("runner", "WARN", f"Terminated pid {self._proc.pid}")
                return True
        return False

    def build_cmd(self, inst: Instance, acc: Account, server_override: Optional[str] = None, progress_cb=None) -> List[str]:
        vid = inst.effective_version_id()
        merged = self.versions.ensure_version_installed(vid, progress_cb=progress_cb)
        gdir = self.config.ensure_instance_dirs(inst)
        req_j = required_java_major(inst.version, merged.get("javaVersion", {}).get("majorVersion"))
        rt = select_best_java(discover_java_runtimes(self.config.runtime_dir), req_j, str(self.config.settings.get("java_path", "auto")))
        if not rt:
            raise RuntimeError(f"No Java runtime found (requires Java {req_j}). Run 'install java {req_j}'.")

        ndir = (self.config.versions_dir / vid / "natives").resolve()
        ndir.mkdir(parents=True, exist_ok=True)
        cp, seen = [], set()
        for lib in merged.get("libraries", []):
            if not check_rules(lib.get("rules")) or lib.get("natives"):
                continue
            art = lib.get("downloads", {}).get("artifact")
            rel = art["path"] if (art and art.get("path")) else (maven_name_to_path(lib["name"]) if "name" in lib else None)
            if rel:
                fp = str((self.config.libraries_dir / rel).resolve())
                if fp not in seen and Path(fp).is_file():
                    seen.add(fp)
                    cp.append(fp)
        cjar = str((self.config.versions_dir / merged["_jar_id"] / f"{merged['_jar_id']}.jar").resolve())
        if cjar not in seen and Path(cjar).is_file():
            cp.append(cjar)
        cp_str = get_cp_sep().join(cp)

        cust_res = bool(self.config.settings.get("custom_resolution", False))
        w, h = str(self.config.settings.get("width", 1280)), str(self.config.settings.get("height", 720))
        feats = {"is_demo_user": False, "has_custom_resolution": cust_res}
        subs = {
            "auth_player_name": acc.username, "version_name": vid, "game_directory": str(gdir.resolve()),
            "assets_root": str(self.config.assets_dir.resolve()),
            "assets_index_name": merged.get("assets") or merged.get("assetIndex", {}).get("id", "legacy"),
            "auth_uuid": acc.uuid.replace("-", ""), "auth_access_token": acc.access_token or "0",
            "user_type": "msa" if acc.type == "microsoft" else "mojang", "version_type": merged.get("type", "release"),
            "user_properties": "{}", "auth_session": f"token:{acc.access_token or '0'}:{acc.uuid.replace('-', '')}",
            "clientid": "0", "auth_xuid": "0", "natives_directory": str(ndir),
            "launcher_name": APP_NAME, "launcher_version": APP_VERSION, "classpath": cp_str,
            "classpath_separator": get_cp_sep(), "library_directory": str(self.config.libraries_dir.resolve()),
        }

        def sub(s: str) -> str:
            for k, v in subs.items():
                s = s.replace(f"${{{k}}}", v)
            return s

        cmd = [rt.path]
        if acc.type == "yggdrasil" and acc.auth_server:
            cmd.append(f"-javaagent:{self.auth.ensure_authlib_injector().resolve()}={acc.auth_server}")

        ram = int(inst.ram_mb or self.config.settings.get("ram_mb", 4096))
        mram = int(self.config.settings.get("min_ram_mb", 512))
        extra = shlex.split(inst.jvm_args.strip() or str(self.config.settings.get("jvm_args", "")))
        if not any(a.startswith("-Xmx") for a in extra):
            cmd.append(f"-Xmx{ram}M")
        if not any(a.startswith("-Xms") for a in extra):
            cmd.append(f"-Xms{min(mram, ram)}M")
        cmd.append("-Dlog4j2.formatMsgNoLookups=true")
        cmd.extend(extra)
        if get_os_name() == "osx" and "-XstartOnFirstThread" not in cmd:
            cmd.append("-XstartOnFirstThread")

        raw_jvm = merged.get("arguments", {}).get("jvm", [])
        if raw_jvm:
            for it in raw_jvm:
                if isinstance(it, str):
                    cmd.append(sub(it))
                elif isinstance(it, dict) and check_rules(it.get("rules"), feats):
                    vals = [it["value"]] if isinstance(it.get("value"), str) else it.get("value", [])
                    cmd.extend(sub(v) for v in vals)
        else:
            cmd.extend([f"-Djava.library.path={ndir}", "-cp", cp_str])
        if "-cp" not in cmd and "-classpath" not in cmd:
            cmd.extend(["-cp", cp_str])
        cmd.append(merged["mainClass"])

        raw_game = merged.get("arguments", {}).get("game", [])
        if raw_game:
            for it in raw_game:
                if isinstance(it, str):
                    cmd.append(sub(it))
                elif isinstance(it, dict) and check_rules(it.get("rules"), feats):
                    vals = [it["value"]] if isinstance(it.get("value"), str) else it.get("value", [])
                    cmd.extend(sub(v) for v in vals)
        elif merged.get("minecraftArguments"):
            cmd.extend(sub(t) for t in merged["minecraftArguments"].split())

        if cust_res and "--width" not in cmd:
            cmd.extend(["--width", w, "--height", h])
        if self.config.settings.get("fullscreen") and "--fullscreen" not in cmd:
            cmd.append("--fullscreen")

        srv = (server_override if server_override is not None else inst.server).strip()
        if srv:
            host, port = parse_host_port(srv)
            m = re.match(r"^1\.(\d+)", inst.version)
            if not m or int(m.group(1)) >= 20:
                cmd.extend(["--quickPlayMultiplayer", f"{host}:{port}"])
            else:
                cmd.extend(["--server", host, "--port", str(port)])
        return cmd

    def launch_async(self, inst: Optional[Instance] = None, server_override: Optional[str] = None, progress_cb=None, on_start=None, on_exit=None) -> None:
        if self.is_running():
            raise RuntimeError("Minecraft is already running")
        inst = inst or self.config.get_active_instance()
        acc = self.config.get_active_account()
        ram = int(inst.ram_mb or self.config.settings.get("ram_mb", 4096))

        def _worker() -> None:
            try:
                cmd = self.build_cmd(inst, acc, server_override, progress_cb)
                self.logger.log("runner", "KERNEL", f"Starting '{inst.name}' ({inst.effective_version_id()}) as {acc.username}")
                proc = subprocess.Popen(
                    cmd, cwd=str(self.config.get_instance_dir(inst.name)),
                    stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
                    encoding="utf-8", errors="replace", bufsize=1, creationflags=get_win_flags(),
                )
                with self._lock:
                    self._proc = proc
                    self._vpid = self.logger.register_process(f"mc:{inst.name}", "game", ram, proc.pid, inst.effective_version_id())
                if on_start:
                    self.logger.post_ui(lambda: on_start(proc.pid))

                tail: List[str] = []
                assert proc.stdout is not None
                for ln in proc.stdout:
                    s = ln.rstrip("\r\n")
                    if s:
                        lvl = "ERROR" if ("ERROR" in s or "Exception" in s) else "WARN" if "WARN" in s else "GAME"
                        self.logger.log("mc", lvl, s)
                        tail = (tail + [s])[-35:]
                rc = proc.wait()
                if self._vpid is not None:
                    self.logger.update_process(self._vpid, "exited" if rc == 0 else "failed", rc)
                if rc != 0:
                    j = "\n".join(tail)
                    diag = (
                        "OutOfMemoryError — try 'set game.ram 6144'." if "OutOfMemoryError" in j else
                        "Java mismatch — try 'install java 21'." if "UnsupportedClassVersionError" in j else
                        "Mod dependency error — check Mods tab." if "ModResolutionException" in j else
                        "Check 'show monitor' for stack trace."
                    )
                    self.logger.log("runner", "ERROR", f"Exited ({rc}): {diag}")
                else:
                    self.logger.log("runner", "INFO", "Game exited cleanly (0)")
                with self._lock:
                    self._proc = None
                if on_exit:
                    self.logger.post_ui(lambda: on_exit(rc))
            except Exception as exc:
                self.logger.log("runner", "ERROR", f"Launch error: {exc}")
                if on_exit:
                    self.logger.post_ui(lambda: on_exit(-1))

        threading.Thread(target=_worker, daemon=True).start()

    def backup_instance(self, name: str) -> Path:
        idir = self.config.get_instance_dir(name)
        out = self.config.backups_dir / f"{name}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.zip"
        with zipfile.ZipFile(out, "w", compression=zipfile.ZIP_DEFLATED) as zf:
            for p in idir.rglob("*"):
                if p.is_file():
                    zf.write(p, p.relative_to(idir))
        self.logger.log("runner", "KERNEL", f"Backup saved -> {out.name}")
        return out
