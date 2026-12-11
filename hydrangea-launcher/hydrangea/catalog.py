from __future__ import annotations
import concurrent.futures
import json
import shutil
import urllib.parse
import zipfile
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional

from hydrangea.config import ConfigManager, Instance
from hydrangea.constants import MODRINTH_API
from hydrangea.logger import HydrangeaLogger
from hydrangea.utils.net import download_file, http_get_json
from hydrangea.versions import VersionManager


# ===========================================================================
# 8. MODRINTH AND MORE
# ===========================================================================

@dataclass
class CatalogItem:
    project_id: str
    slug: str
    title: str
    description: str
    project_type: str
    author: str
    downloads: int


@dataclass
class LocalContentFile:
    name: str
    path: Path
    size: int
    enabled: bool
    category: str


class CatalogManager:
    def __init__(self, config: ConfigManager, versions: VersionManager, logger: HydrangeaLogger) -> None:
        self.config, self.versions, self.logger = config, versions, logger

    def search(self, query: str = "", project_type: str = "mod", mc_version: Optional[str] = None, loader: Optional[str] = None, limit: int = 25) -> List[CatalogItem]:
        facets = [[f"project_type:{project_type}"]]
        if mc_version:
            facets.append([f"versions:{mc_version}"])
        if loader and loader != "vanilla" and project_type in ("mod", "modpack"):
            facets.append([f"categories:{loader}"])
        params = urllib.parse.urlencode({"query": query.strip(), "facets": json.dumps(facets), "limit": str(limit)})
        data = http_get_json(f"{MODRINTH_API}/search?{params}")
        return [
            CatalogItem(h["project_id"], h["slug"], h["title"], h.get("description", ""), h.get("project_type", project_type), h.get("author", "?"), int(h.get("downloads", 0)))
            for h in data.get("hits", [])
        ]

    def install_project(
        self, pid_or_slug: str, inst: Instance, project_type: str = "mod",
        progress_cb: Optional[Callable[[str, int, int], None]] = None, _visited: Optional[set] = None,
    ) -> List[Path]:
        if _visited is None:
            _visited = set()
        if pid_or_slug in _visited:
            return []
        _visited.add(pid_or_slug)

        params: Dict[str, str] = {}
        if project_type in ("mod", "modpack") and inst.loader != "vanilla":
            params["loaders"] = json.dumps([inst.loader])
        if inst.version:
            params["game_versions"] = json.dumps([inst.version])
        q = urllib.parse.urlencode(params)
        vers = http_get_json(f"{MODRINTH_API}/project/{pid_or_slug}/version" + (f"?{q}" if q else ""))
        if not vers and params:
            vers = http_get_json(f"{MODRINTH_API}/project/{pid_or_slug}/version")
        if not vers:
            raise RuntimeError(f"No Modrinth files for '{pid_or_slug}'")

        ver_obj = vers[0]
        files = ver_obj.get("files", [])
        prim = next((f for f in files if f.get("primary")), files[0])
        if project_type == "modpack" or prim["filename"].endswith(".mrpack"):
            mp = self.config.cache_dir / prim["filename"]
            download_file(prim["url"], mp)
            self.install_mrpack(mp, progress_cb=progress_cb)
            return [mp]

        sub = {"mod": "mods", "resourcepack": "resourcepacks", "shader": "shaderpacks", "datapack": "datapacks"}.get(project_type, "mods")
        dst = self.config.get_instance_dir(inst.name) / sub / prim["filename"]
        self.logger.log("catalog", "INFO", f"Installing {prim['filename']} -> {inst.name}/{sub}/")
        download_file(prim["url"], dst, expected_size=prim.get("size"), progress_cb=(lambda d, t: progress_cb(prim["filename"], d, t)) if progress_cb else None)
        out = [dst]
        for dep in ver_obj.get("dependencies", []):
            if dep.get("dependency_type") == "required" and dep.get("project_id"):
                try:
                    out.extend(self.install_project(dep["project_id"], inst, project_type, progress_cb, _visited))
                except Exception:
                    pass
        return out

    def install_mrpack(self, mrpack_path: Path, instance_name: Optional[str] = None, progress_cb=None) -> Instance:
        with zipfile.ZipFile(mrpack_path, "r") as zf:
            idx = json.loads(zf.read("modrinth.index.json").decode("utf-8"))
            name = instance_name or idx.get("name") or mrpack_path.stem
            base, n = name, 1
            while name in self.config.instances:
                n += 1
                name = f"{base}-{n}"
            deps = idx.get("dependencies", {})
            mc_ver = deps.get("minecraft", "1.21.4")
            loader, lver, rvid = "vanilla", "", mc_ver
            if "fabric-loader" in deps:
                loader, lver = "fabric", deps["fabric-loader"]
                rvid = self.versions.install_fabric(mc_ver, lver, progress_cb=progress_cb)
            elif "quilt-loader" in deps:
                loader, lver = "quilt", deps["quilt-loader"]
                rvid = self.versions.install_quilt(mc_ver, lver, progress_cb=progress_cb)
            elif "neoforge" in deps:
                loader, lver = "neoforge", deps["neoforge"]
                rvid = self.versions.install_neoforge(mc_ver, lver, progress_cb=progress_cb)
            elif "forge" in deps:
                loader, lver = "forge", deps["forge"]
                rvid = self.versions.install_forge(mc_ver, f"{mc_ver}-{lver}", progress_cb=progress_cb)
            else:
                self.versions.ensure_version_installed(mc_ver, progress_cb=progress_cb)

            inst = self.config.create_instance(name, mc_ver, loader, lver, rvid, idx.get("summary", "Modpack"))
            idir = self.config.get_instance_dir(inst.name)
            dl_files = idx.get("files", [])

            def _dl(entry: Dict[str, Any]) -> None:
                if entry.get("env", {}).get("client") == "unsupported":
                    return
                dst = (idir / entry["path"]).resolve()
                if not str(dst).startswith(str(idir.resolve())) or not entry.get("downloads"):
                    return
                download_file(entry["downloads"][0], dst, expected_sha1=entry.get("hashes", {}).get("sha1"), expected_size=entry.get("fileSize"))

            done, total = 0, max(1, len(dl_files))
            with concurrent.futures.ThreadPoolExecutor(max_workers=8) as pool:
                for fut in concurrent.futures.as_completed([pool.submit(_dl, f) for f in dl_files]):
                    done += 1
                    fut.result()
                    if progress_cb:
                        progress_cb(name, done, total)

            for pref in ("overrides/", "client-overrides/"):
                for m in zf.namelist():
                    if m.startswith(pref) and not m.endswith("/"):
                        dst = (idir / m[len(pref) :]).resolve()
                        if str(dst).startswith(str(idir.resolve())):
                            dst.parent.mkdir(parents=True, exist_ok=True)
                            with zf.open(m) as s, open(dst, "wb") as d:
                                shutil.copyfileobj(s, d)
            self.logger.log("catalog", "KERNEL", f"Modpack '{name}' ready")
            return inst

    def list_local(self, instance_name: str, category: str = "mods") -> List[LocalContentFile]:
        folder = self.config.get_instance_dir(instance_name) / category
        if not folder.is_dir():
            return []
        return [
            LocalContentFile(p.name, p, p.stat().st_size, not p.name.endswith(".disabled"), category)
            for p in sorted(folder.iterdir(), key=lambda x: x.name.lower()) if p.is_file()
        ]

    def toggle_local(self, p: Path) -> Path:
        np = p.with_name(p.name[:-9] if p.name.endswith(".disabled") else p.name + ".disabled")
        p.rename(np)
        return np
