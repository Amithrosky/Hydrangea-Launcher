from __future__ import annotations
import os
import re
import shutil
import subprocess
import tarfile
import zipfile
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, List, Optional

from hydrangea.logger import HydrangeaLogger
from hydrangea.utils.net import download_file, http_get_json
from hydrangea.utils.system import get_arch_name, get_os_name, get_win_flags


# ===========================================================================
# 5. JAVA RUNTIME...
# ===========================================================================

@dataclass
class JavaRuntime:
    path: str
    major: int
    version_str: str
    vendor: str = "OpenJDK"


def _probe_java(java_bin: str) -> Optional[JavaRuntime]:
    try:
        proc = subprocess.run([java_bin, "-version"], capture_output=True, text=True, timeout=5, creationflags=get_win_flags())
        out = (proc.stderr or "") + "\n" + (proc.stdout or "")
        m = re.search(r'version\s+"([^"]+)"', out)
        if not m:
            return None
        ver = m.group(1)
        major = int(ver.split(".")[1]) if ver.startswith("1.") else int(re.split(r"[._+-]", ver)[0])
        low = out.lower()
        vendor = "Temurin" if ("temurin" in low or "adoptium" in low) else "Zulu" if "zulu" in low else "GraalVM" if "graal" in low else "OpenJDK"
        return JavaRuntime(path=str(Path(java_bin).resolve()), major=major, version_str=ver, vendor=vendor)
    except Exception:
        return None


def discover_java_runtimes(runtime_dir: Path) -> List[JavaRuntime]:
    os_name = get_os_name()
    exe = "java.exe" if os_name == "windows" else "java"
    candidates: List[Path] = []

    if runtime_dir.is_dir():
        candidates.extend(p for p in runtime_dir.rglob(exe) if p.is_file() and p.parent.name == "bin")
    if os.environ.get("JAVA_HOME"):
        candidates.append(Path(os.environ["JAVA_HOME"]) / "bin" / exe)
    if w := shutil.which("java"):
        candidates.append(Path(w))

    if os_name == "windows":
        for base in [
            Path(os.environ.get("ProgramFiles", r"C:\Program Files")) / "Java",
            Path(os.environ.get("ProgramFiles", r"C:\Program Files")) / "Eclipse Adoptium",
            Path(os.environ.get("ProgramFiles", r"C:\Program Files")) / "Zulu",
            Path(os.environ.get("ProgramFiles", r"C:\Program Files")) / "Microsoft",
        ]:
            if base.is_dir():
                for sub in base.iterdir():
                    candidates.append(sub / "bin" / exe)
    elif os_name == "osx":
        jvm_root = Path("/Library/Java/JavaVirtualMachines")
        if jvm_root.is_dir():
            for b in jvm_root.iterdir():
                candidates.append(b / "Contents" / "Home" / "bin" / exe)
    else:
        for base in [Path("/usr/lib/jvm"), Path("/usr/java")]:
            if base.is_dir():
                for sub in base.iterdir():
                    candidates.append(sub / "bin" / exe)

    seen, runtimes = set(), []
    for c in candidates:
        try:
            if c.is_file():
                res = str(c.resolve())
                if res not in seen:
                    seen.add(res)
                    if rt := _probe_java(res):
                        runtimes.append(rt)
        except Exception:
            pass
    runtimes.sort(key=lambda r: (r.major, r.version_str), reverse=True)
    return runtimes


def required_java_major(mc_ver: str, json_major: Optional[int] = None) -> int:
    if json_major and json_major > 0:
        return json_major
    m = re.match(r"^1\.(\d+)(?:\.(\d+))?", mc_ver)
    if m:
        minor, patch = int(m.group(1)), int(m.group(2) or 0)
        if minor <= 16:
            return 8
        if minor < 20 or (minor == 20 and patch <= 4):
            return 17
    return 21


def select_best_java(runtimes: List[JavaRuntime], req_major: int, configured: str = "auto") -> Optional[JavaRuntime]:
    if configured and configured != "auto" and Path(configured).is_file():
        if rt := _probe_java(configured):
            return rt
    for rt in runtimes:
        if rt.major == req_major:
            return rt
    if req_major >= 17:
        comp = [rt for rt in runtimes if rt.major >= req_major]
        if comp:
            return comp[-1]
    else:
        comp = [rt for rt in runtimes if 8 <= rt.major <= 11]
        if comp:
            return comp[0]
    return runtimes[0] if runtimes else None


def install_adoptium_jdk(
    major: int, runtime_dir: Path, logger: HydrangeaLogger,
    progress_cb: Optional[Callable[[str, int, int], None]] = None,
) -> JavaRuntime:
    adopt_os = {"windows": "windows", "osx": "mac", "linux": "linux"}[get_os_name()]
    adopt_arch = {"x86_64": "x64", "arm64": "aarch64", "x86": "x32"}.get(get_arch_name(), "x64")
    url = f"https://api.adoptium.net/v3/assets/latest/{major}/hotspot?architecture={adopt_arch}&image_type=jre&os={adopt_os}&vendor=eclipse"
    assets = http_get_json(url)
    if not assets:
        assets = http_get_json(url.replace("image_type=jre", "image_type=jdk"))
    if not assets:
        raise RuntimeError(f"No Adoptium Java {major} build found for {adopt_os}/{adopt_arch}")

    pkg = assets[0]["binary"]["package"]
    arch_file = runtime_dir / pkg["name"]
    logger.log("java", "INFO", f"Downloading {pkg['name']}...")
    download_file(
        pkg["link"], arch_file, expected_size=int(pkg.get("size", 0)),
        progress_cb=(lambda d, t: progress_cb(f"java {major}", d, t)) if progress_cb else None, timeout=120,
    )
    target = runtime_dir / f"temurin-{major}"
    if target.exists():
        shutil.rmtree(target, ignore_errors=True)
    target.mkdir(parents=True, exist_ok=True)
    if pkg["name"].endswith(".zip"):
        with zipfile.ZipFile(arch_file, "r") as zf:
            zf.extractall(target)
    else:
        with tarfile.open(arch_file, "r:gz") as tf:
            tf.extractall(target)
    try:
        arch_file.unlink()
    except OSError:
        pass
    exe = "java.exe" if get_os_name() == "windows" else "java"
    for p in target.rglob(exe):
        if p.is_file() and p.parent.name == "bin":
            if get_os_name() != "windows":
                p.chmod(0o755)
            if rt := _probe_java(str(p)):
                logger.log("java", "KERNEL", f"Installed Java {rt.version_str} -> {rt.path}")
                return rt
    raise RuntimeError(f"Java {major} extracted, binary not found")
