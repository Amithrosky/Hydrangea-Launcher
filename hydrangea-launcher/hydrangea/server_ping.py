from __future__ import annotations
import json
import re
import socket
import struct
import time
from dataclasses import dataclass
from typing import Any, Tuple


def parse_host_port(addr: str) -> Tuple[str, int]:
    a = addr.strip()
    if ":" in a and not a.startswith("["):
        h, p = a.rsplit(":", 1)
        try:
            return h.strip(), int(p)
        except ValueError:
            pass
    return a, 25565


@dataclass
class ServerPingResult:
    online: bool
    latency_ms: int = -1
    players_online: int = 0
    players_max: int = 0
    version_name: str = ""
    motd: str = ""
    error: str = ""


def ping_minecraft_server(address: str, timeout: float = 4.0) -> ServerPingResult:
    def pack_vi(v: int) -> bytes:
        b, v = bytearray(), v & 0xFFFFFFFF
        while True:
            byte = v & 0x7F
            v >>= 7
            b.append(byte | 0x80 if v else byte)
            if not v:
                return bytes(b)

    def read_vi(sock: socket.socket) -> int:
        num = 0
        for i in range(5):
            b = sock.recv(1)
            if not b:
                raise ConnectionError("EOF")
            num |= (b[0] & 0x7F) << (7 * i)
            if not (b[0] & 0x80):
                return num
        raise ValueError("VarInt overflow")

    def read_n(sock: socket.socket, n: int) -> bytes:
        buf = bytearray()
        while len(buf) < n:
            ch = sock.recv(n - len(buf))
            if not ch:
                raise ConnectionError("EOF")
            buf.extend(ch)
        return bytes(buf)

    def flat_motd(d: Any) -> str:
        if isinstance(d, str):
            return re.sub(r"§.", "", d).strip()
        if isinstance(d, dict):
            return (str(d.get("text", "")) + "".join(flat_motd(x) for x in d.get("extra", []))).strip()
        if isinstance(d, list):
            return "".join(flat_motd(x) for x in d).strip()
        return str(d)

    host, port = parse_host_port(address)
    try:
        with socket.create_connection((host, port), timeout=timeout) as sock:
            sock.settimeout(timeout)
            hb = host.encode("utf-8")
            hs = b"\x00" + pack_vi(767) + pack_vi(len(hb)) + hb + struct.pack(">H", port) + pack_vi(1)
            sock.sendall(pack_vi(len(hs)) + hs)
            sock.sendall(b"\x01\x00")
            _ = read_vi(sock)
            if read_vi(sock) != 0:
                return ServerPingResult(online=False, error="Bad SLP response")
            info = json.loads(read_n(sock, read_vi(sock)).decode("utf-8", errors="replace"))
            t0 = time.monotonic()
            sock.sendall(b"\x09\x01" + struct.pack(">q", int(time.time() * 1000)))
            try:
                _ = read_vi(sock)
                _ = read_vi(sock)
                read_n(sock, 8)
            except Exception:
                pass
            rtt = max(1, int((time.monotonic() - t0) * 1000))
            pl = info.get("players", {})
            return ServerPingResult(
                online=True, latency_ms=rtt,
                players_online=int(pl.get("online", 0)), players_max=int(pl.get("max", 0)),
                version_name=str(info.get("version", {}).get("name", "")),
                motd=" ".join(flat_motd(info.get("description", "")).splitlines())[:80],
            )
    except Exception as exc:
        return ServerPingResult(online=False, error=str(exc))
