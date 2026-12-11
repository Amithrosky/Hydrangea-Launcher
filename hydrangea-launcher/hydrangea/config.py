from __future__ import annotations
import hashlib
import json
import uuid
from dataclasses import asdict, dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, Optional

from hydrangea.logger import HydrangeaLogger
from hydrangea.utils.system import get_system_ram_mb


# ===========================================================================
# 3. CONFIGURATION, ACCOUNTS & INSTANCES...(MY FRIEND HELPED ME)
# ===========================================================================

def offline_uuid(username: str) -> str:
    raw = bytearray(hashlib.md5(f"OfflinePlayer:{username}".encode("utf-8")).digest())
    raw[6] = (raw[6] & 0x0F) | 0x30
    raw[8] = (raw[8] & 0x3F) | 0x80
    return str(uuid.UUID(bytes=bytes(raw)))


@dataclass
class Account:
    id: str
    type: str  
    username: str
    uuid: str
    access_token: str = "0"
    refresh_token: str = ""
    auth_server: str = ""
    skin_path: str = ""
    cape_url: str = ""
    expires_at: float = 0.0

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, d: Dict[str, Any]) -> "Account":
        return cls(**{k: v for k, v in d.items() if k in cls.__dataclass_fields__})


@dataclass
class Instance:
    name: str
    version: str = "1.21.4"
    loader: str = "vanilla"
    loader_version: str = ""
    resolved_version_id: str = ""
    ram_mb: Optional[int] = None
    jvm_args: str = ""
    server: str = ""
    description: str = ""
    created_at: str = field(default_factory=lambda: datetime.now().strftime("%Y-%m-%d %H:%M"))

    def effective_version_id(self) -> str:
        return self.resolved_version_id or self.version

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, d: Dict[str, Any]) -> "Instance":
        return cls(**{k: v for k, v in d.items() if k in cls.__dataclass_fields__})


class ConfigManager:
    def __init__(self, root_dir: Path, logger: HydrangeaLogger) -> None:
        self.root_dir = root_dir
        self.logger = logger
        self.versions_dir = root_dir / "versions"
        self.libraries_dir = root_dir / "libraries"
        self.assets_dir = root_dir / "assets"
        self.instances_dir = root_dir / "instances"
        self.runtime_dir = root_dir / "runtime"
        self.cache_dir = root_dir / "cache"
        self.skins_dir = root_dir / "skins"
        self.backups_dir = root_dir / "backups"

        for d in (
            self.root_dir, self.versions_dir, self.libraries_dir, self.assets_dir,
            self.instances_dir, self.runtime_dir, self.cache_dir, self.skins_dir, self.backups_dir,
        ):
            d.mkdir(parents=True, exist_ok=True)

        self._cfg_file = root_dir / "config.json"
        self._acc_file = root_dir / "accounts.json"
        self._inst_file = root_dir / "instances.json"

        sys_ram = get_system_ram_mb()
        self.settings: Dict[str, Any] = {
            "theme": "dark",
            "ram_mb": min(4096, max(1024, sys_ram // 2)),
            "min_ram_mb": 512,
            "jvm_args": "-XX:+UseG1GC -XX:+UnlockExperimentalVMOptions -XX:G1NewSizePercent=20 -XX:G1ReservePercent=20 -XX:MaxGCPauseMillis=50",
            "java_path": "auto",
            "custom_resolution": False,
            "width": 1280,
            "height": 720,
            "fullscreen": False,
            "hide_on_launch": False,
            "show_snapshots": False,
            "show_historical": False,
            "concurrent_downloads": 8,
            "active_instance": "default",
            "active_account": "offline_player",
            "ms_client_id": "",
            "last_command": "",
        }
        self.accounts: Dict[str, Account] = {}
        self.instances: Dict[str, Instance] = {}
        self.load()

    def load(self) -> None:
        if self._cfg_file.is_file():
            try:
                self.settings.update(json.loads(self._cfg_file.read_text(encoding="utf-8")))
            except Exception as exc:
                self.logger.log("config", "WARN", f"config.json read warning: {exc}")
        if self._acc_file.is_file():
            try:
                for d in json.loads(self._acc_file.read_text(encoding="utf-8")):
                    acc = Account.from_dict(d)
                    self.accounts[acc.id] = acc
            except Exception:
                pass
        if not self.accounts:
            acc = Account("offline_player", "offline", "Player", offline_uuid("Player"))
            self.accounts[acc.id] = acc
        if self._inst_file.is_file():
            try:
                for d in json.loads(self._inst_file.read_text(encoding="utf-8")):
                    inst = Instance.from_dict(d)
                    self.instances[inst.name] = inst
            except Exception:
                pass
        if not self.instances:
            inst = Instance("default", "1.21.4", "vanilla", resolved_version_id="1.21.4", description="Default instance")
            self.instances[inst.name] = inst
        if self.settings["active_instance"] not in self.instances:
            self.settings["active_instance"] = next(iter(self.instances))
        if self.settings["active_account"] not in self.accounts:
            self.settings["active_account"] = next(iter(self.accounts))
        self.ensure_instance_dirs(self.get_active_instance())
        self.save()

    def save(self) -> None:
        self._cfg_file.write_text(json.dumps(self.settings, indent=2), encoding="utf-8")
        self._acc_file.write_text(json.dumps([a.to_dict() for a in self.accounts.values()], indent=2), encoding="utf-8")
        self._inst_file.write_text(json.dumps([i.to_dict() for i in self.instances.values()], indent=2), encoding="utf-8")

    def set_setting(self, key: str, value: Any) -> None:
        self.settings[key] = value
        self.save()

    def get_active_instance(self) -> Instance:
        name = self.settings.get("active_instance", "default")
        if name not in self.instances:
            name = next(iter(self.instances))
            self.settings["active_instance"] = name
        return self.instances[name]

    def get_active_account(self) -> Account:
        aid = self.settings.get("active_account", "offline_player")
        if aid not in self.accounts:
            aid = next(iter(self.accounts))
            self.settings["active_account"] = aid
        return self.accounts[aid]

    def get_instance_dir(self, name: Optional[str] = None) -> Path:
        n = name or self.get_active_instance().name
        safe = "".join(c if c.isalnum() or c in ("-", "_", ".") else "_" for c in n)
        return self.instances_dir / safe

    def ensure_instance_dirs(self, inst: Instance) -> Path:
        idir = self.get_instance_dir(inst.name)
        for sub in ("mods", "resourcepacks", "shaderpacks", "datapacks", "saves", "screenshots", "config", "logs"):
            (idir / sub).mkdir(parents=True, exist_ok=True)
        return idir

    def create_instance(
        self, name: str, version: str = "1.21.4", loader: str = "vanilla",
        loader_version: str = "", resolved_version_id: str = "", description: str = "",
    ) -> Instance:
        clean = name.strip()
        if not clean:
            raise ValueError("Instance name cannot be empty")
        if clean in self.instances:
            raise ValueError(f"Instance '{clean}' already exists")
        inst = Instance(
            name=clean, version=version, loader=loader, loader_version=loader_version,
            resolved_version_id=resolved_version_id or version, description=description,
        )
        self.instances[clean] = inst
        self.ensure_instance_dirs(inst)
        self.settings["active_instance"] = clean
        self.save()
        return inst

    def ensure_launcher_profiles_json(self) -> None:
        lp = self.root_dir / "launcher_profiles.json"
        if not lp.is_file():
            lp.write_text(
                json.dumps({"profiles": {"Hydrangea": {"name": "Hydrangea", "type": "custom"}}, "settings": {}, "version": 3}, indent=2),
                encoding="utf-8",
            )
