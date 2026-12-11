from __future__ import annotations
import hashlib
import json
import ssl
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any, Callable, Dict, Optional

from hydrangea.constants import USER_AGENT


def http_request(
    url: str, method: str = "GET", data: Optional[bytes] = None,
    headers: Optional[Dict[str, str]] = None, timeout: int = 25, retries: int = 2,
) -> bytes:
    hdrs = {"User-Agent": USER_AGENT}
    if headers:
        hdrs.update(headers)
    ctx = ssl.create_default_context()
    last_err: Optional[Exception] = None
    for attempt in range(retries + 1):
        try:
            req = urllib.request.Request(url, data=data, headers=hdrs, method=method)
            with urllib.request.urlopen(req, timeout=timeout, context=ctx) as resp:
                return resp.read()
        except urllib.error.HTTPError as err:
            last_err = err
            if 400 <= err.code < 500 and err.code not in (408, 429):
                body = ""
                try:
                    body = err.read().decode("utf-8", errors="ignore")
                except Exception:
                    pass
                raise RuntimeError(f"HTTP {err.code} for {url}: {body[:220]}") from err
        except Exception as err:
            last_err = err
        if attempt < retries:
            time.sleep(0.45 * (attempt + 1))
    raise RuntimeError(f"Request failed ({url}): {last_err}")


def http_get_json(url: str, headers: Optional[Dict[str, str]] = None, timeout: int = 20) -> Any:
    return json.loads(http_request(url, "GET", headers=headers, timeout=timeout).decode("utf-8"))


def http_post_json(url: str, payload: Any, headers: Optional[Dict[str, str]] = None, timeout: int = 20) -> Any:
    h = {"Content-Type": "application/json", "Accept": "application/json"}
    if headers:
        h.update(headers)
    raw = http_request(url, "POST", data=json.dumps(payload).encode("utf-8"), headers=h, timeout=timeout)
    return json.loads(raw.decode("utf-8"))


def sha1_file(path: Path) -> str:
    h = hashlib.sha1()
    with open(path, "rb") as f:
        while chunk := f.read(65536):
            h.update(chunk)
    return h.hexdigest()


def verify_sha1(path: Path, expected: Optional[str]) -> bool:
    if not path.is_file():
        return False
    if not expected:
        return path.stat().st_size > 0
    return sha1_file(path).lower() == expected.lower()


def download_file(
    url: str, dest: Path, expected_sha1: Optional[str] = None, expected_size: Optional[int] = None,
    progress_cb: Optional[Callable[[int, int], None]] = None, timeout: int = 45, retries: int = 2,
) -> Path:
    dest.parent.mkdir(parents=True, exist_ok=True)
    if expected_sha1 and verify_sha1(dest, expected_sha1):
        return dest
    if not expected_sha1 and expected_size and dest.is_file() and dest.stat().st_size == expected_size:
        return dest
    tmp = dest.with_suffix(dest.suffix + ".part")
    ctx = ssl.create_default_context()
    last_err: Optional[Exception] = None
    for attempt in range(retries + 1):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
            with urllib.request.urlopen(req, timeout=timeout, context=ctx) as resp:
                total = int(resp.headers.get("Content-Length") or expected_size or 0)
                done = 0
                with open(tmp, "wb") as out:
                    while buf := resp.read(65536):
                        out.write(buf)
                        done += len(buf)
                        if progress_cb:
                            progress_cb(done, total)
            if expected_sha1:
                got = sha1_file(tmp)
                if got.lower() != expected_sha1.lower():
                    raise RuntimeError(f"SHA-1 mismatch for {dest.name}")
            tmp.replace(dest)
            return dest
        except Exception as err:
            last_err = err
            if tmp.exists():
                try:
                    tmp.unlink()
                except OSError:
                    pass
            if attempt < retries:
                time.sleep(0.45 * (attempt + 1))
    raise RuntimeError(f"Download failed ({url}): {last_err}")
