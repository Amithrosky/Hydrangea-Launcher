from __future__ import annotations
import gzip
import struct
from pathlib import Path
from typing import Any, Dict, List


# ===========================================================================
# 4. MADE BY MY FRIEND
# ===========================================================================

TAG_END, TAG_BYTE, TAG_SHORT, TAG_INT, TAG_LONG = 0, 1, 2, 3, 4
TAG_FLOAT, TAG_DOUBLE, TAG_BARR, TAG_STR, TAG_LIST, TAG_COMP, TAG_IARR, TAG_LARR = 5, 6, 7, 8, 9, 10, 11, 12


class _NBTReader:
    def __init__(self, data: bytes) -> None:
        self.buf, self.pos = data, 0

    def rf(self, fmt: str) -> Any:
        sz = struct.calcsize(fmt)
        val = struct.unpack(fmt, self.buf[self.pos : self.pos + sz])[0]
        self.pos += sz
        return val

    def rstr(self) -> str:
        ln = self.rf(">H")
        raw = self.buf[self.pos : self.pos + ln]
        self.pos += ln
        return raw.decode("utf-8", errors="replace")

    def rpay(self, tt: int) -> Any:
        if tt == TAG_BYTE:
            return self.rf(">b")
        if tt == TAG_SHORT:
            return self.rf(">h")
        if tt == TAG_INT:
            return self.rf(">i")
        if tt == TAG_LONG:
            return self.rf(">q")
        if tt == TAG_FLOAT:
            return self.rf(">f")
        if tt == TAG_DOUBLE:
            return self.rf(">d")
        if tt == TAG_BARR:
            n = self.rf(">i")
            arr = list(struct.unpack(f">{n}b", self.buf[self.pos : self.pos + n]))
            self.pos += n
            return arr
        if tt == TAG_STR:
            return self.rstr()
        if tt == TAG_LIST:
            et = self.rf(">B")
            cnt = self.rf(">i")
            return [self.rpay(et) for _ in range(max(0, cnt))]
        if tt == TAG_COMP:
            out: Dict[str, Any] = {}
            while self.pos < len(self.buf):
                t = self.rf(">B")
                if t == TAG_END:
                    break
                out[self.rstr()] = self.rpay(t)
            return out
        if tt == TAG_IARR:
            n = self.rf(">i")
            arr = list(struct.unpack(f">{n}i", self.buf[self.pos : self.pos + 4 * n]))
            self.pos += 4 * n
            return arr
        if tt == TAG_LARR:
            n = self.rf(">i")
            arr = list(struct.unpack(f">{n}q", self.buf[self.pos : self.pos + 8 * n]))
            self.pos += 8 * n
            return arr
        raise ValueError(f"Unsupported NBT tag {tt}")


def read_servers_dat(path: Path) -> List[Dict[str, Any]]:
    if not path.is_file():
        return []
    try:
        raw = path.read_bytes()
        if raw[:2] == b"\x1f\x8b":
            raw = gzip.decompress(raw)
        r = _NBTReader(raw)
        if r.rf(">B") != TAG_COMP:
            return []
        r.rstr()
        data = r.rpay(TAG_COMP)
        return [s for s in data.get("servers", []) if isinstance(s, dict)]
    except Exception:
        return []


def write_servers_dat(path: Path, servers: List[Dict[str, Any]]) -> None:
    def wstr(buf: bytearray, s: str) -> None:
        b = s.encode("utf-8")
        buf.extend(struct.pack(">H", len(b)))
        buf.extend(b)

    out = bytearray([TAG_COMP])
    wstr(out, "")
    out.append(TAG_LIST)
    wstr(out, "servers")
    out.append(TAG_COMP)
    out.extend(struct.pack(">i", len(servers)))
    for srv in servers:
        for k, v in (("name", str(srv.get("name", "Server"))), ("ip", str(srv.get("ip", "localhost")))):
            out.append(TAG_STR)
            wstr(out, k)
            wstr(out, v)
        if "acceptTextures" in srv:
            out.append(TAG_BYTE)
            wstr(out, "acceptTextures")
            out.extend(struct.pack(">b", 1 if srv["acceptTextures"] else 0))
        if srv.get("icon"):
            out.append(TAG_STR)
            wstr(out, "icon")
            wstr(out, str(srv["icon"]))
        out.append(TAG_END)
    out.append(TAG_END)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(bytes(out))
