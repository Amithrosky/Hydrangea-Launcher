from __future__ import annotations
import concurrent.futures
import json
import re
import shutil
import subprocess
import time
import xml.etree.ElementTree as ET
import zipfile
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Tuple

from hydrangea.config import ConfigManager
from hydrangea.constants import (
    FABRIC_META_URL,
    FORGE_MAVEN_META,
    MOJANG_MANIFEST_URL,
    NEOFORGE_MAVEN_META,
    QUILT_META_URL,
)
from hydrangea.java_runtime import discover_java_runtimes, required_java_major, select_best_java
from hydrangea.logger import HydrangeaLogger
from hydrangea.utils.net import download_file, http_get_json, http_request, verify_sha1
from hydrangea.utils.system import check_rules, get_arch_name, get_os_name, get_win_flags


# ===========================================================================
# 7. MOD LOADER (VANILLA/FABRIC/QUILT/FORGE/NEOFORGE/OPTIFINE), NOT TESTED
# ===========================================================================

@dataclass
class VersionEntry:
    id: str
    type: str
    release_time: str
    url: str = ""
    installed: bool = False
    loader: str = "vanilla"


def maven_name_to_path(name: str) -> str:
    ext = "jar"
    if "@" in name:
        name, ext = name.split("@", 1)
    p = name.split(":")
    cls = f"-{p[3]}" if len(p) > 3 and p[3] else ""
    return f"{p[0].replace('.', '/')}/{p[1]}/{p[2]}/{p[1]}-{p[2]}{cls}.{ext}"


class VersionManager:
    def __init__(self, config: ConfigManager, logger: HydrangeaLogger) -> None:
        self.config = config
        self.logger = logger
        self._cache_file = config.cache_dir / "version_manifest_v2.json"
        self._manifest: Optional[Dict[str, Any]] = None

    def fetch_vanilla_manifest(self, force: bool = False) -> Dict[str, Any]:
        if not force and self._manifest is not None:
            return self._manifest
        if not force and self._cache_file.is_file() and time.time() - self._cache_file.stat().st_mtime < 900:
            try:
                self._manifest = json.loads(self._cache_file.read_text(encoding="utf-8"))
                return self._manifest
            except Exception:
                pass
        try:
            data = http_get_json(MOJANG_MANIFEST_URL)
            self._cache_file.write_text(json.dumps(data), encoding="utf-8")
            self._manifest = data
            return data
        except Exception as exc:
            if self._cache_file.is_file():
                self._manifest = json.loads(self._cache_file.read_text(encoding="utf-8"))
                return self._manifest
            raise RuntimeError(f"Failed loading Mojang version manifest: {exc}") from exc

    def list_installed_ids(self) -> set:
        if not self.config.versions_dir.is_dir():
            return set()
        return {d.name for d in self.config.versions_dir.iterdir() if d.is_dir() and (d / f"{d.name}.json").is_file()}

    def list_versions(self, include_snapshots: bool = False, include_historical: bool = False) -> List[VersionEntry]:
        installed = self.list_installed_ids()
        entries, seen = [], set()
        for vid in sorted(installed):
            low = vid.lower()
            if any(t in low for t in ("fabric", "quilt", "forge", "neoforge", "optifine")):
                ldr = "neoforge" if "neoforge" in low else "forge" if "forge" in low else "fabric" if "fabric" in low else "quilt" if "quilt" in low else "optifine"
                entries.append(VersionEntry(vid, "custom", "installed", installed=True, loader=ldr))
                seen.add(vid)
        try:
            for v in self.fetch_vanilla_manifest().get("versions", []):
                vid, vt = v["id"], v.get("type", "release")
                if vid in seen:
                    continue
                if vt == "snapshot" and not include_snapshots and vid not in installed:
                    continue
                if vt in ("old_beta", "old_alpha") and not include_historical and vid not in installed:
                    continue
                entries.append(VersionEntry(vid, vt, v.get("releaseTime", "")[:10], v.get("url", ""), vid in installed))
                seen.add(vid)
        except Exception:
            pass
        for vid in sorted(installed - seen):
            entries.append(VersionEntry(vid, "release", "installed", installed=True))
        return entries

    def _ensure_json(self, vid: str) -> Dict[str, Any]:
        vp = self.config.versions_dir / vid / f"{vid}.json"
        if vp.is_file():
            return json.loads(vp.read_text(encoding="utf-8"))
        match = next((v for v in self.fetch_vanilla_manifest().get("versions", []) if v["id"] == vid), None)
        if not match:
            raise RuntimeError(f"Version '{vid}' not found")
        vp.parent.mkdir(parents=True, exist_ok=True)
        data = http_get_json(match["url"])
        vp.write_text(json.dumps(data, indent=2), encoding="utf-8")
        return data

    def resolve_merged_json(self, version_id: str) -> Dict[str, Any]:
        chain, cur, seen = [], version_id, set()
        while cur:
            if cur in seen:
                raise RuntimeError(f"Circular inheritsFrom at {cur}")
            seen.add(cur)
            node = self._ensure_json(cur)
            chain.insert(0, node)
            cur = node.get("inheritsFrom")

        lib_map, ordered_keys, unnamed = {}, [], []
        for node in reversed(chain):
            for lib in node.get("libraries", []):
                if "name" in lib:
                    p = lib["name"].split("@")[0].split(":")
                    k = (p[0], p[1] if len(p) > 1 else "", p[3] if len(p) > 3 else "")
                    if k not in lib_map:
                        lib_map[k] = lib
                        ordered_keys.append(k)
                else:
                    unnamed.append(lib)

        merged: Dict[str, Any] = {}
        jvm_args, game_args = [], []
        for node in chain:
            for k in ("id", "type", "mainClass", "assets", "assetIndex", "downloads", "javaVersion", "jar", "minecraftArguments"):
                if k in node:
                    merged[k] = node[k]
            jvm_args.extend(node.get("arguments", {}).get("jvm", []))
            game_args.extend(node.get("arguments", {}).get("game", []))

        merged["id"] = version_id
        merged["_jar_id"] = merged.get("jar") or chain[0]["id"]
        merged["libraries"] = [lib_map[k] for k in ordered_keys] + unnamed
        merged["arguments"] = {"jvm": jvm_args, "game": game_args}
        return merged

    def ensure_version_installed(
        self, version_id: str, verify_hashes: bool = False,
        progress_cb: Optional[Callable[[str, int, int], None]] = None,
    ) -> Dict[str, Any]:
        self.logger.log("versions", "INFO", f"Resolving '{version_id}'...")
        merged = self.resolve_merged_json(version_id)
        tasks: List[Tuple[str, Path, Optional[str], Optional[int], str]] = []
        native_jars: List[Tuple[Path, List[str]]] = []
        os_name = get_os_name()
        arch_bits = "64" if get_arch_name() in ("x86_64", "arm64") else "32"

        jar_id = merged["_jar_id"]
        cdl = merged.get("downloads", {}).get("client")
        cjar = self.config.versions_dir / jar_id / f"{jar_id}.jar"
        if cdl and (verify_hashes or not verify_sha1(cjar, cdl.get("sha1"))):
            tasks.append((cdl["url"], cjar, cdl.get("sha1"), cdl.get("size"), f"{jar_id}.jar"))

        for lib in merged.get("libraries", []):
            if not check_rules(lib.get("rules")):
                continue
            dl = lib.get("downloads", {})
            art = dl.get("artifact")
            if art:
                rel = art.get("path") or maven_name_to_path(lib["name"])
                url = art.get("url") or (lib.get("url", "https://libraries.minecraft.net/").rstrip("/") + "/" + rel)
                dest = self.config.libraries_dir / rel
                if verify_hashes or not verify_sha1(dest, art.get("sha1")):
                    tasks.append((url, dest, art.get("sha1"), art.get("size"), Path(rel).name))
            elif "name" in lib:
                rel = maven_name_to_path(lib["name"])
                dest = self.config.libraries_dir / rel
                if not dest.is_file() or dest.stat().st_size == 0:
                    url = lib.get("url", "https://libraries.minecraft.net/").rstrip("/") + "/" + rel
                    tasks.append((url, dest, None, None, Path(rel).name))

            nmap = lib.get("natives")
            if nmap and os_name in nmap:
                ck = nmap[os_name].replace("${arch}", arch_bits)
                ci = dl.get("classifiers", {}).get(ck)
                if ci:
                    rel = ci.get("path") or maven_name_to_path(f"{lib['name']}:{ck}")
                    dest = self.config.libraries_dir / rel
                    if verify_hashes or not verify_sha1(dest, ci.get("sha1")):
                        tasks.append((ci.get("url") or f"https://libraries.minecraft.net/{rel}", dest, ci.get("sha1"), ci.get("size"), Path(rel).name))
                    native_jars.append((dest, lib.get("extract", {}).get("exclude", ["META-INF/"])))

        aidx = merged.get("assetIndex")
        asset_objs, adata = {}, {}
        if aidx:
            ip = self.config.assets_dir / "indexes" / f"{aidx['id']}.json"
            if verify_hashes or not verify_sha1(ip, aidx.get("sha1")):
                download_file(aidx["url"], ip, expected_sha1=aidx.get("sha1"), expected_size=aidx.get("size"))
            adata = json.loads(ip.read_text(encoding="utf-8"))
            asset_objs = adata.get("objects", {})
            for oname, meta in asset_objs.items():
                h = meta["hash"]
                op = self.config.assets_dir / "objects" / h[:2] / h
                if verify_hashes or not verify_sha1(op, h):
                    tasks.append((f"https://resources.download.minecraft.net/{h[:2]}/{h}", op, h, meta.get("size"), oname.split("/")[-1]))

        total = len(tasks)
        if total > 0:
            workers = max(2, min(16, int(self.config.settings.get("concurrent_downloads", 8))))
            self.logger.log("versions", "INFO", f"Downloading {total} files ({workers} workers)...")
            done, errs = 0, []
            with concurrent.futures.ThreadPoolExecutor(max_workers=workers) as pool:
                fmap = {pool.submit(download_file, u, d, s1, sz): lbl for (u, d, s1, sz, lbl) in tasks}
                for fut in concurrent.futures.as_completed(fmap):
                    done += 1
                    try:
                        fut.result()
                    except Exception as exc:
                        errs.append(f"{fmap[fut]}: {exc}")
                    if progress_cb:
                        progress_cb(fmap[fut], done, total)
            if errs:
                self.logger.log("versions", "WARN", f"{len(errs)} download warnings; first: {errs[0]}")
                if cdl and not cjar.is_file():
                    raise RuntimeError(f"Client JAR download failed: {errs[0]}")
        elif progress_cb:
            progress_cb("up to date", 1, 1)

        ndir = self.config.versions_dir / version_id / "natives"
        if native_jars:
            ndir.mkdir(parents=True, exist_ok=True)
            for jp, excl in native_jars:
                if jp.is_file():
                    try:
                        with zipfile.ZipFile(jp, "r") as zf:
                            for m in zf.namelist():
                                if not m.endswith("/") and not any(m.startswith(ex) for ex in excl):
                                    out = ndir / m
                                    out.parent.mkdir(parents=True, exist_ok=True)
                                    with zf.open(m) as src, open(out, "wb") as dst:
                                        shutil.copyfileobj(src, dst)
                    except Exception:
                        pass

        if asset_objs and (adata.get("virtual") or adata.get("map_to_resources")):
            vroot = self.config.assets_dir / "virtual" / "legacy"
            for rname, meta in asset_objs.items():
                h = meta["hash"]
                so, do = self.config.assets_dir / "objects" / h[:2] / h, vroot / rname
                if so.is_file() and not do.is_file():
                    do.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copy2(so, do)

        self.logger.log("versions", "KERNEL", f"Version '{version_id}' ready")
        return merged

    def install_fabric(self, mc_ver: str, loader_ver: Optional[str] = None, progress_cb=None) -> str:
        if not loader_ver:
            loaders = http_get_json(f"{FABRIC_META_URL}/versions/loader/{mc_ver}")
            if not loaders:
                raise RuntimeError(f"No Fabric loader found for {mc_ver}")
            loader_ver = loaders[0]["loader"]["version"]
        prof = http_get_json(f"{FABRIC_META_URL}/versions/loader/{mc_ver}/{loader_ver}/profile/json")
        vid = prof["id"]
        vd = self.config.versions_dir / vid
        vd.mkdir(parents=True, exist_ok=True)
        (vd / f"{vid}.json").write_text(json.dumps(prof, indent=2), encoding="utf-8")
        self.ensure_version_installed(vid, progress_cb=progress_cb)
        return vid

    def install_quilt(self, mc_ver: str, loader_ver: Optional[str] = None, progress_cb=None) -> str:
        if not loader_ver:
            loaders = http_get_json(f"{QUILT_META_URL}/versions/loader/{mc_ver}")
            if not loaders:
                raise RuntimeError(f"No Quilt loader found for {mc_ver}")
            loader_ver = loaders[0]["loader"]["version"]
        prof = http_get_json(f"{QUILT_META_URL}/versions/loader/{mc_ver}/{loader_ver}/profile/json")
        vid = prof["id"]
        vd = self.config.versions_dir / vid
        vd.mkdir(parents=True, exist_ok=True)
        (vd / f"{vid}.json").write_text(json.dumps(prof, indent=2), encoding="utf-8")
        self.ensure_version_installed(vid, progress_cb=progress_cb)
        return vid

    def install_forge(self, mc_ver: str, forge_ver: Optional[str] = None, progress_cb=None) -> str:
        if not forge_ver:
            root = ET.fromstring(http_request(FORGE_MAVEN_META))
            vers = [el.text for el in root.findall(".//version") if el.text and el.text.startswith(f"{mc_ver}-")]
            if not vers:
                raise RuntimeError(f"No Forge builds found for {mc_ver}")
            forge_ver = vers[-1]
        self.ensure_version_installed(mc_ver, progress_cb=progress_cb)
        self.config.ensure_launcher_profiles_json()
        jar = self.config.cache_dir / f"forge-{forge_ver}-installer.jar"
        download_file(
            f"https://maven.minecraftforge.net/net/minecraftforge/forge/{forge_ver}/forge-{forge_ver}-installer.jar",
            jar, progress_cb=(lambda d, t: progress_cb("forge installer", d, t)) if progress_cb else None, timeout=90,
        )
        rt = select_best_java(discover_java_runtimes(self.config.runtime_dir), required_java_major(mc_ver), str(self.config.settings.get("java_path", "auto")))
        if not rt:
            raise RuntimeError("No Java runtime found for Forge installer")
        before = self.list_installed_ids()
        proc = subprocess.run([rt.path, "-jar", str(jar), "--installClient", str(self.config.root_dir)], capture_output=True, text=True, timeout=300, creationflags=get_win_flags())
        if proc.returncode != 0:
            with zipfile.ZipFile(jar, "r") as zf:
                if "install_profile.json" in zf.namelist():
                    prof = json.loads(zf.read("install_profile.json").decode("utf-8"))
                    if "versionInfo" in prof and "install" in prof:
                        vi, im = prof["versionInfo"], prof["install"]
                        vid = vi["id"]
                        if im.get("filePath") in zf.namelist():
                            dst = self.config.libraries_dir / maven_name_to_path(im["path"])
                            dst.parent.mkdir(parents=True, exist_ok=True)
                            dst.write_bytes(zf.read(im["filePath"]))
                        vd = self.config.versions_dir / vid
                        vd.mkdir(parents=True, exist_ok=True)
                        (vd / f"{vid}.json").write_text(json.dumps(vi, indent=2), encoding="utf-8")
                        self.ensure_version_installed(vid, progress_cb=progress_cb)
                        return vid
            raise RuntimeError(f"Forge installer failed:\n{(proc.stderr or proc.stdout)[-300:]}")
        vid = next(iter(self.list_installed_ids() - before), f"{mc_ver}-forge-{forge_ver.split('-', 1)[-1]}")
        self.ensure_version_installed(vid, progress_cb=progress_cb)
        return vid

    def install_neoforge(self, mc_ver: str, nf_ver: Optional[str] = None, progress_cb=None) -> str:
        if not nf_ver:
            root = ET.fromstring(http_request(NEOFORGE_MAVEN_META))
            all_v = [el.text for el in root.findall(".//version") if el.text]
            pts = mc_ver.split(".")
            pref = f"{pts[1]}.{pts[2] if len(pts) > 2 else '0'}." if len(pts) >= 2 and pts[0] == "1" else f"{mc_ver}."
            matched = [v for v in all_v if v.startswith(pref)]
            if not matched:
                raise RuntimeError(f"No NeoForge builds found for {mc_ver}")
            nf_ver = matched[-1]
        self.ensure_version_installed(mc_ver, progress_cb=progress_cb)
        self.config.ensure_launcher_profiles_json()
        jar = self.config.cache_dir / f"neoforge-{nf_ver}-installer.jar"
        download_file(
            f"https://maven.neoforged.net/releases/net/neoforged/neoforge/{nf_ver}/neoforge-{nf_ver}-installer.jar",
            jar, progress_cb=(lambda d, t: progress_cb("neoforge installer", d, t)) if progress_cb else None, timeout=90,
        )
        rt = select_best_java(discover_java_runtimes(self.config.runtime_dir), 21, str(self.config.settings.get("java_path", "auto")))
        if not rt:
            raise RuntimeError("No Java runtime found for NeoForge installer")
        before = self.list_installed_ids()
        proc = subprocess.run([rt.path, "-jar", str(jar), "--installClient", str(self.config.root_dir)], capture_output=True, text=True, timeout=300, creationflags=get_win_flags())
        if proc.returncode != 0:
            raise RuntimeError(f"NeoForge installer failed:\n{(proc.stderr or proc.stdout)[-300:]}")
        vid = next(iter(self.list_installed_ids() - before), f"neoforge-{nf_ver}")
        self.ensure_version_installed(vid, progress_cb=progress_cb)
        return vid

    def install_optifine_jar(self, jar_path: Path, as_mod_for_instance: Optional[str] = None) -> str:
        if as_mod_for_instance:
            dst = self.config.get_instance_dir(as_mod_for_instance) / "mods" / jar_path.name
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(jar_path, dst)
            return dst.name
        m = re.search(r"(\d+\.\d+(?:\.\d+)?)", jar_path.name)
        mc_ver = m.group(1) if m else self.config.get_active_instance().version
        self.ensure_version_installed(mc_ver)
        self.config.ensure_launcher_profiles_json()
        rt = select_best_java(discover_java_runtimes(self.config.runtime_dir), required_java_major(mc_ver))
        if not rt:
            raise RuntimeError("No Java runtime found")
        before = self.list_installed_ids()
        subprocess.run([rt.path, "-jar", str(jar_path)], timeout=300)
        return next(iter(self.list_installed_ids() - before), jar_path.stem)

    def delete_version(self, vid: str) -> None:
        vd = self.config.versions_dir / vid
        if vd.is_dir():
            shutil.rmtree(vd)
            self.logger.log("versions", "WARN", f"Deleted version '{vid}'")
