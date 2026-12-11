from __future__ import annotations
import shlex
from dataclasses import dataclass
from typing import TYPE_CHECKING, List

from hydrangea.java_runtime import install_adoptium_jdk

if TYPE_CHECKING:
    from hydrangea.app import HydrangeaApp


# ===========================================================================
# 10. I FORGOT TO NAME IT
# ===========================================================================

@dataclass
class CommandSuggestion:
    command: str
    description: str
    hint: str = "enter"


SHEET_ALIASES = {
    "home": "home", "versions": "versions", "mods": "catalog", "catalog": "catalog",
    "modpacks": "catalog:modpack", "resourcepacks": "catalog:resourcepack", "shaders": "catalog:shader",
    "instances": "instances", "profiles": "instances", "accounts": "accounts", "users": "accounts",
    "servers": "servers", "files": "files", "monitor": "monitor", "console": "monitor",
    "log": "monitor", "settings": "settings", "tour": "tour", "help": "help",
}

SETTINGS_KEYS = [
    ("appearance.theme", "dark or light UI theme"),
    ("game.ram", "max RAM in MB (e.g. 4096)"),
    ("game.min_ram", "min RAM in MB (e.g. 512)"),
    ("game.resolution", "WxH or auto"),
    ("game.fullscreen", "true or false"),
    ("game.hide_on_launch", "true or false"),
    ("game.jvm_args", "custom JVM flags"),
    ("java.path", "java binary path or auto"),
    ("versions.snapshots", "true or false"),
    ("versions.historical", "true or false"),
    ("auth.ms_client_id", "Azure OAuth2 Client ID"),
    ("instance", "switch active instance"),
    ("account", "switch active account"),
]

BASE_COMMANDS = [
    CommandSuggestion("launch", "launch active Minecraft instance", "enter"),
    CommandSuggestion("show versions", "install vanilla, fabric, forge, neoforge, quilt", "tab >"),
    CommandSuggestion("show mods", "browse Modrinth mods, modpacks & shaders", "tab >"),
    CommandSuggestion("show instances", "manage isolated game instances", "tab >"),
    CommandSuggestion("show accounts", "accounts & pure-Python skin preview", "tab >"),
    CommandSuggestion("show servers", "servers.dat manager & live TCP ping", "tab >"),
    CommandSuggestion("show files", "browse instance files & previews", "tab >"),
    CommandSuggestion("show monitor", "live process monitor & game log", "tab >"),
    CommandSuggestion("show settings", "java, memory, display, appearance", "tab >"),
    CommandSuggestion("show tour", "guided 7-step introduction", "enter"),
    CommandSuggestion("show help", "verb grammar & shortcuts", "enter"),
    CommandSuggestion("install fabric ", "install Fabric loader", "tab >"),
    CommandSuggestion("install forge ", "install Forge loader", "tab >"),
    CommandSuggestion("install neoforge ", "install NeoForge loader", "tab >"),
    CommandSuggestion("install quilt ", "install Quilt loader", "tab >"),
    CommandSuggestion("install java ", "download Adoptium JDK (8/17/21)", "tab >"),
    CommandSuggestion("find ", "search Modrinth mods & versions", "enter"),
    CommandSuggestion("set ", "change a setting", "tab >"),
    CommandSuggestion("new instance ", "create new isolated instance", "tab >"),
    CommandSuggestion("login offline ", "create/switch offline account", "tab >"),
    CommandSuggestion("verify", "verify SHA-1 integrity of active version", "enter"),
    CommandSuggestion("backup", "zip backup of active instance", "enter"),
    CommandSuggestion("split", "open split sheet view", "enter"),
    CommandSuggestion("unsplit", "exit split view", "enter"),
    CommandSuggestion("kill", "terminate running Minecraft process", "enter"),
    CommandSuggestion("clear", "clear console log buffer", "enter"),
    CommandSuggestion("close", "close focused sheet", "enter"),
    CommandSuggestion("quit", "exit Hydrangea Launcher", "enter"),
]


class CommandEngine:
    def __init__(self, app: "HydrangeaApp") -> None:
        self.app = app

    def get_suggestions(self, raw_text: str) -> List[CommandSuggestion]:
        text = raw_text.lstrip()
        low = text.lower()
        if not low:
            return BASE_COMMANDS[:8]
        out: List[CommandSuggestion] = []
        if low.startswith("show ") or low.startswith("open "):
            v = low.split()[0]
            rest = low[len(v) + 1 :]
            for a, t in SHEET_ALIASES.items():
                if a.startswith(rest):
                    out.append(CommandSuggestion(f"{v} {a}", f"open {t} sheet", "enter"))
        elif low.startswith("set "):
            rest = text[4:]
            if " " not in rest:
                for k, d in SETTINGS_KEYS:
                    if k.startswith(rest.lower()):
                        out.append(CommandSuggestion(f"set {k} ", d, "tab >"))
            else:
                k, vp = rest.split(" ", 1)
                if k == "appearance.theme":
                    for opt in ("dark", "light"):
                        if opt.startswith(vp.lower()):
                            out.append(CommandSuggestion(f"set appearance.theme {opt}", "apply theme", "enter"))
                elif k == "instance":
                    for n in self.app.config.instances:
                        if n.lower().startswith(vp.lower()):
                            out.append(CommandSuggestion(f"set instance {n}", "activate instance", "enter"))
                elif k == "account":
                    for a in self.app.config.accounts.values():
                        if a.username.lower().startswith(vp.lower()):
                            out.append(CommandSuggestion(f"set account {a.username}", a.type, "enter"))
        elif low.startswith("launch "):
            rest = low[7:]
            for n, i in self.app.config.instances.items():
                if n.lower().startswith(rest):
                    out.append(CommandSuggestion(f"launch {n}", f"{i.version} ({i.loader})", "enter"))
        elif low.startswith("install "):
            v = self.app.config.get_active_instance().version
            for c, d in [
                (f"install {v}", "install vanilla"), (f"install fabric {v}", "install Fabric"),
                (f"install quilt {v}", "install Quilt"), (f"install forge {v}", "install Forge"),
                (f"install neoforge {v}", "install NeoForge"), ("install java 21", "Adoptium JDK 21"),
                ("install java 17", "Adoptium JDK 17"), ("install java 8", "Adoptium JDK 8"),
            ]:
                if c.startswith(low):
                    out.append(CommandSuggestion(c, d, "enter"))

        for b in BASE_COMMANDS:
            if b.command.lower().startswith(low) and all(x.command != b.command for x in out):
                out.append(b)
        if not out:
            out.append(CommandSuggestion(f"find {text.strip()}", f'no verb "{text.strip()}" — search Modrinth', "enter"))
        return out[:8]

    def execute(self, raw_cmd: str, from_click: bool = False) -> None:
        raw = raw_cmd.strip()
        if not raw:
            return
        self.app.config.set_setting("last_command", raw)
        if from_click:
            self.app.show_sentence_toast(raw)
        self.app.logger.log("line", "INFO", f"> {raw}")
        try:
            tokens = shlex.split(raw)
        except ValueError:
            tokens = raw.split()
        if not tokens:
            return
        verb, args = tokens[0].lower(), tokens[1:]
        try:
            self._dispatch(verb, args)
        except Exception as exc:
            self.app.logger.log("line", "ERROR", str(exc))
            self.app.show_sentence_toast(f"error: {exc}", is_error=True)

    def _dispatch(self, verb: str, args: List[str]) -> None:
        if verb in ("quit", "exit"):
            self.app.root.quit()
        elif verb in ("show", "open"):
            tgt = args[0].lower() if args else "home"
            mapped = SHEET_ALIASES.get(tgt)
            if not mapped:
                raise ValueError(f"Unknown sheet '{tgt}'")
            self.app.open_sheet_route(mapped)
        elif verb == "split":
            tgt = SHEET_ALIASES.get(args[0].lower(), "monitor") if args else "monitor"
            self.app.enable_split(tgt)
        elif verb == "unsplit":
            self.app.disable_split()
        elif verb == "close":
            self.app.close_focused_sheet()
        elif verb in ("launch", "play", "run"):
            srv, iname, i = None, None, 0
            while i < len(args):
                if args[i] in ("--server", "-s") and i + 1 < len(args):
                    srv = args[i + 1]
                    i += 2
                else:
                    iname = args[i]
                    i += 1
            if iname:
                if iname not in self.app.config.instances:
                    raise ValueError(f"Instance '{iname}' not found")
                self.app.config.set_setting("active_instance", iname)
            self.app.launch_instance(server_override=srv)
        elif verb == "kill":
            if self.app.runner.kill_game():
                self.app.show_sentence_toast("terminated Minecraft process")
            else:
                self.app.show_sentence_toast("no running game process", is_error=True)
        elif verb == "clear":
            self.app.logger.clear_entries()
            self.app.refresh_sheets()
        elif verb == "find":
            q = " ".join(args).strip()
            self.app.open_sheet_route("catalog")
            self.app.trigger_catalog_search(q)
        elif verb == "set":
            if len(args) < 2:
                raise ValueError("Usage: set <key> <value>")
            self._handle_set(args[0].lower(), " ".join(args[1:]))
        elif verb == "new" and args and args[0].lower() == "instance":
            if len(args) < 2:
                raise ValueError("Usage: new instance <name> [version]")
            self.app.config.create_instance(args[1], args[2] if len(args) > 2 else "1.21.4")
            self.app.open_sheet_route("instances")
        elif verb == "delete" and len(args) >= 2:
            kind, tgt = args[0].lower(), args[1]
            if kind == "instance" and len(self.app.config.instances) > 1:
                self.app.config.instances.pop(tgt, None)
                if self.app.config.settings["active_instance"] == tgt:
                    self.app.config.settings["active_instance"] = next(iter(self.app.config.instances))
                self.app.config.save()
            elif kind == "version":
                self.app.versions.delete_version(tgt)
            elif kind == "account" and len(self.app.config.accounts) > 1:
                self.app.config.accounts.pop(tgt, None)
                if self.app.config.settings["active_account"] == tgt:
                    self.app.config.settings["active_account"] = next(iter(self.app.config.accounts))
                self.app.config.save()
            self.app.refresh_sheets()
        elif verb == "login" and args:
            m = args[0].lower()
            if m == "offline" and len(args) >= 2:
                self.app.auth.login_offline(args[1])
                self.app.refresh_sheets()
            elif m == "yggdrasil" and len(args) >= 4:
                self.app.run_bg("yggdrasil login", lambda _cb: self.app.auth.login_yggdrasil(args[1], args[2], args[3]))
            else:
                self.app.open_sheet_route("accounts")
        elif verb == "install" and args:
            self._handle_install(args)
        elif verb == "verify":
            vid = args[0] if args else self.app.config.get_active_instance().effective_version_id()
            self.app.run_bg(f"verify {vid}", lambda cb: self.app.versions.ensure_version_installed(vid, True, cb))
        elif verb == "backup":
            n = args[0] if args else self.app.config.get_active_instance().name
            self.app.run_bg(f"backup {n}", lambda _cb: self.app.runner.backup_instance(n))
        elif verb == "help":
            self.app.open_sheet_route("help")
        else:
            raise ValueError(f"Unknown verb '{verb}'. Try: launch, show, install, find, set, split, help")

    def _handle_set(self, key: str, val: str) -> None:
        bval = val.lower() in ("1", "true", "yes", "on")
        if key == "appearance.theme":
            t = val.lower()
            if t not in ("dark", "light"):
                raise ValueError("Theme must be 'dark' or 'light'")
            self.app.config.set_setting("theme", t)
            self.app.apply_theme(t)
            return
        if key == "game.ram":
            self.app.config.set_setting("ram_mb", max(512, int(val)))
        elif key == "game.min_ram":
            self.app.config.set_setting("min_ram_mb", max(256, int(val)))
        elif key == "game.resolution":
            if val.lower() == "auto":
                self.app.config.set_setting("custom_resolution", False)
            else:
                w, h = val.lower().split("x", 1)
                self.app.config.set_setting("custom_resolution", True)
                self.app.config.set_setting("width", int(w))
                self.app.config.set_setting("height", int(h))
        elif key == "game.fullscreen":
            self.app.config.set_setting("fullscreen", bval)
        elif key == "game.hide_on_launch":
            self.app.config.set_setting("hide_on_launch", bval)
        elif key == "game.jvm_args":
            self.app.config.set_setting("jvm_args", val)
        elif key == "java.path":
            self.app.config.set_setting("java_path", val)
        elif key == "versions.snapshots":
            self.app.config.set_setting("show_snapshots", bval)
        elif key == "versions.historical":
            self.app.config.set_setting("show_historical", bval)
        elif key == "auth.ms_client_id":
            self.app.config.set_setting("ms_client_id", val)
        elif key == "instance":
            if val not in self.app.config.instances:
                raise ValueError(f"Instance '{val}' not found")
            self.app.config.set_setting("active_instance", val)
        elif key == "account":
            m = next((a for a in self.app.config.accounts.values() if a.id == val or a.username.lower() == val.lower()), None)
            if not m:
                raise ValueError(f"Account '{val}' not found")
            self.app.config.set_setting("active_account", m.id)
        else:
            raise ValueError(f"Unknown setting '{key}'")
        self.app.refresh_sheets()

    def _handle_install(self, args: List[str]) -> None:
        tgt = args[0].lower()
        inst = self.app.config.get_active_instance()
        mc_ver = args[1] if len(args) > 1 else inst.version
        if tgt == "java":
            major = int(args[1]) if len(args) > 1 else 21
            self.app.run_bg(f"install java {major}", lambda cb: self.app.config.set_setting("java_path", install_adoptium_jdk(major, self.app.config.runtime_dir, self.app.logger, cb).path))
        elif tgt in ("fabric", "quilt", "forge", "neoforge"):
            lver = args[2] if len(args) > 2 else None

            def _lj(cb):
                if tgt == "fabric":
                    vid = self.app.versions.install_fabric(mc_ver, lver, cb)
                elif tgt == "quilt":
                    vid = self.app.versions.install_quilt(mc_ver, lver, cb)
                elif tgt == "forge":
                    vid = self.app.versions.install_forge(mc_ver, lver, cb)
                else:
                    vid = self.app.versions.install_neoforge(mc_ver, lver, cb)
                inst.version, inst.loader, inst.resolved_version_id = mc_ver, tgt, vid
                self.app.config.save()

            self.app.run_bg(f"install {tgt} {mc_ver}", _lj)
        elif tgt == "mod" and len(args) >= 2:
            self.app.run_bg(f"install mod {args[1]}", lambda cb: self.app.catalog.install_project(args[1], inst, "mod", cb))
        else:
            def _vj(cb):
                self.app.versions.ensure_version_installed(tgt, progress_cb=cb)
                inst.version, inst.loader, inst.resolved_version_id = tgt, "vanilla", tgt
                self.app.config.save()

            self.app.run_bg(f"install {tgt}", _vj)
