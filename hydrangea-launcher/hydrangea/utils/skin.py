from __future__ import annotations
import struct
import zlib
from pathlib import Path
from typing import List, Optional, Tuple


def _paeth(a: int, b: int, c: int) -> int:
    p = a + b - c
    pa, pb, pc = abs(p - a), abs(p - b), abs(p - c)
    if pa <= pb and pa <= pc:
        return a
    return b if pb <= pc else c


def decode_png_rgba(raw: bytes) -> Optional[Tuple[int, int, List[List[Tuple[int, int, int, int]]]]]:
    if len(raw) < 24 or raw[:8] != b"\x89PNG\r\n\x1a\n":
        return None
    pos, width, height, bdepth, ctype, interlace = 8, 0, 0, 0, 0, 0
    idat, palette, trns = [], [], b""
    while pos + 8 <= len(raw):
        ln, ctype_b = struct.unpack(">I4s", raw[pos : pos + 8])
        pos += 8
        chunk = raw[pos : pos + ln]
        pos += ln + 4
        if ctype_b == b"IHDR":
            width, height, bdepth, ctype, _c, _f, interlace = struct.unpack(">IIBBBBB", chunk)
            if bdepth != 8 or interlace != 0 or width > 2048 or height > 2048:
                return None
        elif ctype_b == b"PLTE":
            palette = [(chunk[i], chunk[i + 1], chunk[i + 2]) for i in range(0, len(chunk) - 2, 3)]
        elif ctype_b == b"tRNS":
            trns = chunk
        elif ctype_b == b"IDAT":
            idat.append(chunk)
        elif ctype_b == b"IEND":
            break
    bpp = {0: 1, 2: 3, 3: 1, 4: 2, 6: 4}.get(ctype)
    if not width or not height or not idat or not bpp:
        return None
    try:
        dec = zlib.decompress(b"".join(idat))
    except zlib.error:
        return None
    stride = width * bpp
    if len(dec) < (stride + 1) * height:
        return None
    prev, pixels, idx = bytearray(stride), [], 0
    for _ in range(height):
        flt = dec[idx]
        idx += 1
        scan = bytearray(dec[idx : idx + stride])
        idx += stride
        if flt == 1:
            for i in range(bpp, stride):
                scan[i] = (scan[i] + scan[i - bpp]) & 0xFF
        elif flt == 2:
            for i in range(stride):
                scan[i] = (scan[i] + prev[i]) & 0xFF
        elif flt == 3:
            for i in range(stride):
                a = scan[i - bpp] if i >= bpp else 0
                scan[i] = (scan[i] + ((a + prev[i]) >> 1)) & 0xFF
        elif flt == 4:
            for i in range(stride):
                a = scan[i - bpp] if i >= bpp else 0
                c = prev[i - bpp] if i >= bpp else 0
                scan[i] = (scan[i] + _paeth(a, prev[i], c)) & 0xFF
        prev = scan
        row: List[Tuple[int, int, int, int]] = []
        if ctype == 6:
            row = [(scan[i], scan[i + 1], scan[i + 2], scan[i + 3]) for i in range(0, stride, 4)]
        elif ctype == 2:
            row = [(scan[i], scan[i + 1], scan[i + 2], 255) for i in range(0, stride, 3)]
        elif ctype == 3:
            for i in range(stride):
                pi = scan[i]
                r, g, b = palette[pi] if pi < len(palette) else (0, 0, 0)
                a = trns[pi] if pi < len(trns) else 255
                row.append((r, g, b, a))
        elif ctype == 0:
            row = [(scan[i], scan[i], scan[i], 255) for i in range(stride)]
        elif ctype == 4:
            row = [(scan[i], scan[i], scan[i], scan[i + 1]) for i in range(0, stride, 2)]
        pixels.append(row)
    return width, height, pixels


def render_skin_front_rows(skin_path: Optional[Path], bg_hex: str = "#0B0B0C", scale: int = 4) -> List[str]:
    cw, ch = 16, 32
    h_clean = bg_hex.lstrip("#")
    bg_rgb = (int(h_clean[0:2], 16), int(h_clean[2:4], 16), int(h_clean[4:6], 16))
    canvas: List[List[Tuple[int, int, int]]] = [[bg_rgb for _ in range(cw)] for _ in range(ch)]

    decoded = None
    if skin_path and skin_path.is_file():
        try:
            decoded = decode_png_rgba(skin_path.read_bytes())
        except Exception:
            decoded = None

    if decoded and decoded[0] == 64 and decoded[1] in (32, 64):
        _w, h, px = decoded

        def blend(fg: Tuple[int, int, int, int], bg: Tuple[int, int, int]) -> Tuple[int, int, int]:
            r, g, b, a = fg
            if a == 255:
                return r, g, b
            if a == 0:
                return bg
            inv = 255 - a
            return ((r * a + bg[0] * inv) // 255, (g * a + bg[1] * inv) // 255, (b * a + bg[2] * inv) // 255)

        def blit(sx: int, sy: int, sw: int, sh: int, dx: int, dy: int, mx: bool = False) -> None:
            if sy + sh > h:
                return
            for yy in range(sh):
                for xx in range(sw):
                    rgba = px[sy + yy][sx + (sw - 1 - xx if mx else xx)]
                    if rgba[3] > 0:
                        canvas[dy + yy][dx + xx] = blend(rgba, canvas[dy + yy][dx + xx])

        blit(8, 8, 8, 8, 4, 0)
        blit(40, 8, 8, 8, 4, 0)
        blit(20, 20, 8, 12, 4, 8)
        blit(44, 20, 4, 12, 0, 8)
        blit(4, 20, 4, 12, 4, 20)
        if h == 64:
            blit(20, 36, 8, 12, 4, 8)
            blit(44, 36, 4, 12, 0, 8)
            blit(36, 52, 4, 12, 12, 8)
            blit(52, 52, 4, 12, 12, 8)
            blit(4, 36, 4, 12, 4, 20)
            blit(20, 52, 4, 12, 8, 20)
            blit(4, 52, 4, 12, 8, 20)
        else:
            blit(44, 20, 4, 12, 12, 8, mx=True)
            blit(4, 20, 4, 12, 8, 20, mx=True)
    else:
        def fill(dx: int, dy: int, w: int, h: int, c: Tuple[int, int, int]) -> None:
            for yy in range(dy, dy + h):
                for xx in range(dx, dx + w):
                    canvas[yy][xx] = c

        fill(4, 0, 8, 8, (198, 150, 114))
        fill(4, 0, 8, 2, (54, 39, 27))
        fill(5, 3, 2, 1, (242, 242, 242))
        fill(9, 3, 2, 1, (242, 242, 242))
        fill(6, 3, 1, 1, (56, 112, 190))
        fill(9, 3, 1, 1, (56, 112, 190))
        fill(6, 6, 4, 1, (140, 92, 68))
        fill(4, 8, 8, 12, (200, 255, 0))
        fill(0, 8, 4, 4, (200, 255, 0))
        fill(12, 8, 4, 4, (200, 255, 0))
        fill(0, 12, 4, 8, (198, 150, 114))
        fill(12, 12, 4, 8, (198, 150, 114))
        fill(4, 20, 4, 12, (48, 56, 72))
        fill(8, 20, 4, 12, (40, 48, 62))

    rows: List[str] = []
    for y in range(ch):
        line = "{" + " ".join(f"#{r:02x}{g:02x}{b:02x}" for (r, g, b) in canvas[y] for _ in range(scale)) + "}"
        for _ in range(scale):
            rows.append(line)
    return rows
